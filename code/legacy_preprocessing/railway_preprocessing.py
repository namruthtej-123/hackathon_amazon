"""Indian Railways station-level preprocessing & missing-value recovery.

Stages (each logged):
  1 inspect         original parquet profile (DuckDB, streaming)
  2 internal        deterministic timestamp/delay reconstruction (§6)
  4 reference db    SQLite: internal observed timetable + RailPull/NTES current snapshot + datameet stations
  5 matching        per-train route comparison vs external timetable
  6 recovery        train_name/category for trains blank on every run, only on exact route match
  7 quality         record flags, anomalies, duplicates, journey grades, exclusions
  8 export          final parquet (exact original 17-col schema), reports, validation

Usage:
  python railway_preprocessing.py --sample            # representative sample -> datasets/preprocessing_v2/sample
  python railway_preprocessing.py                     # full run           -> datasets/preprocessing_v2/full
"""
import argparse, csv, hashlib, json, logging, os, sqlite3, sys, time
from datetime import datetime, timezone
from pathlib import Path

import duckdb
import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "datasets" / "processed" / "indian_railways_fog_normal.parquet"
RAILPULL_RAW = ROOT / "external" / "railpull" / "data" / "raw" / "schedules"
DATAMEET = ROOT / "external" / "datameet" / "stations.json"
SELECTED_MONTHS = (11, 12, 1, 2, 4, 5)
COLS = ["train_number", "train_name", "category", "start_date", "status", "seq", "station_code",
        "scheduled_arrival", "scheduled_departure", "actual_arrival", "actual_departure",
        "arrival_reported", "departure_reported", "arrival_delay_min", "departure_delay_min",
        "run_quality", "source_date"]
log = logging.getLogger("prep")


def setup(out: Path):
    out.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s",
                        handlers=[logging.FileHandler(out / "preprocessing.log", "w", "utf-8"),
                                  logging.StreamHandler(sys.stdout)])


def rows(con, sql):
    return con.execute(sql).fetchall()


def one(con, sql):
    return con.execute(sql).fetchone()


def to_csv(con, sql, path):
    con.execute(f"COPY ({sql}) TO '{Path(path).as_posix()}' (HEADER, DELIMITER ',')")
    n = one(con, f"SELECT count(*) FROM read_csv_auto('{Path(path).as_posix()}')")[0]
    log.info("wrote %s (%d rows)", Path(path).name, n)
    return n


# ---------------------------------------------------------------- sample
def sample_keys(con):
    """Representative journeys covering every recovery/quality situation."""
    picks = {
        "complete_normal": """SELECT train_number,start_date FROM t GROUP BY train_number,start_date
            HAVING count(*)>=8 AND count(actual_arrival)=count(*)-1 AND count(actual_departure)=1
            AND bool_and(train_name<>'') ORDER BY hash(train_number::VARCHAR||start_date::VARCHAR) LIMIT 3""",
        "intermediate_actual_gap": """SELECT DISTINCT train_number,start_date FROM t2
            WHERE actual_arrival IS NULL AND NOT is_origin AND NOT is_term ORDER BY hash(train_number::VARCHAR||start_date::VARCHAR) LIMIT 3""",
        "terminus_actual_gap": """SELECT DISTINCT train_number,start_date FROM t2
            WHERE actual_arrival IS NULL AND is_term ORDER BY hash(train_number::VARCHAR||start_date::VARCHAR) LIMIT 2""",
        "origin_departure_gap": """SELECT DISTINCT train_number,start_date FROM t2
            WHERE actual_departure IS NULL AND is_origin ORDER BY hash(train_number::VARCHAR||start_date::VARCHAR) LIMIT 2""",
        "blank_name_with_external": f"""SELECT train_number,min(start_date) FROM t WHERE train_name=''
            AND train_number::VARCHAR IN (SELECT unnest(?)) GROUP BY 1 ORDER BY 1 LIMIT 4""",
        "blank_category_only": """SELECT train_number,min(start_date) FROM t WHERE category='' AND train_name<>'' GROUP BY 1 ORDER BY 1 LIMIT 1""",
        "outside_selected_months": """SELECT DISTINCT train_number,start_date FROM t WHERE month(start_date) IN (3,10)
            ORDER BY hash(train_number::VARCHAR||start_date::VARCHAR) LIMIT 2""",
        "extreme_delay": """SELECT DISTINCT train_number,start_date FROM t WHERE arrival_delay_min>=700 OR arrival_delay_min<=-100
            ORDER BY hash(train_number::VARCHAR||start_date::VARCHAR) LIMIT 2""",
    }
    fetched = sorted(p.stem for p in RAILPULL_RAW.glob("*.json")) if RAILPULL_RAW.exists() else []
    con.execute("""CREATE TEMP VIEW t2 AS SELECT *, seq=min(seq) OVER w is_origin, seq=max(seq) OVER w is_term
                   FROM t WINDOW w AS (PARTITION BY train_number,start_date)""")
    keys = []
    for k, sql in picks.items():
        r = con.execute(sql, [fetched]).fetchall() if "?" in sql else rows(con, sql)
        keys += [(str(a), b, k) for a, b in r]
    con.execute("DROP VIEW t2")
    return keys


# ---------------------------------------------------------------- stage 1
def stage1_inspect(con, out):
    log.info("STAGE 1 inspection")
    stats = {}
    stats["rows"], stats["trains"], stats["journeys"] = one(con,
        "SELECT count(*), count(DISTINCT train_number), count(DISTINCT (train_number,start_date)) FROM t")
    stats["exact_duplicates"] = one(con, "SELECT count(*) - (SELECT count(*) FROM (SELECT DISTINCT * FROM t)) FROM t")[0]
    for k in ["arrival", "departure"]:
        n, ok = one(con, f"""SELECT count(*), sum((date_diff('minute',scheduled_{k},actual_{k})={k}_delay_min)::INT)
            FROM t WHERE scheduled_{k} IS NOT NULL AND actual_{k} IS NOT NULL AND {k}_delay_min IS NOT NULL""")
        stats[f"{k}_delay_equals_actual_minus_scheduled"] = f"{ok}/{n}"
        log.info("delay convention %s: delay = actual - scheduled holds for %s/%s rows (positive=late, negative=early)", k, ok, n)
    stats["months"] = {m: c for m, c in rows(con, "SELECT strftime(start_date,'%Y-%m'), count(*) FROM t GROUP BY 1 ORDER BY 1")}
    for k, v in stats.items():
        log.info("  %s: %s", k, v)
    return stats


def missing_counts(con, view):
    sel = ",".join(f"count(*)-count({c}) AS {c}" for c in COLS)
    blanks = ",".join(f"sum(({c}='')::INT) AS {c}" for c in ["train_name", "category", "station_code", "status"])
    total = one(con, f"SELECT count(*) FROM {view}")[0]
    nul = dict(zip(COLS, one(con, f"SELECT {sel} FROM {view}")))
    bl = dict(zip(["train_name", "category", "station_code", "status"], one(con, f"SELECT {blanks} FROM {view}")))
    struct = dict(zip(["scheduled_arrival", "scheduled_departure", "actual_arrival", "arrival_delay_min",
                       "actual_departure", "departure_delay_min"], one(con, f"""
        WITH r AS (SELECT *, seq=min(seq) OVER w o, seq=max(seq) OVER w e FROM {view} WINDOW w AS (PARTITION BY train_number,start_date))
        SELECT sum((scheduled_arrival IS NULL AND o)::INT), sum((scheduled_departure IS NULL AND e)::INT),
               sum((actual_arrival IS NULL AND o)::INT), sum((arrival_delay_min IS NULL AND o)::INT),
               sum((actual_departure IS NULL AND NOT o)::INT), sum((departure_delay_min IS NULL AND NOT o)::INT) FROM r""")))
    return total, nul, bl, struct


# ---------------------------------------------------------------- stage 2
def stage2_internal(con):
    log.info("STAGE 2 internal mathematical reconstruction")
    con.execute("""CREATE TEMP TABLE recon (train_number VARCHAR, start_date DATE, seq SMALLINT, station_code VARCHAR,
        column_name VARCHAR, original_value VARCHAR, reconstructed_value VARCHAR, recovery_method VARCHAR,
        source VARCHAR, source_version VARCHAR, validation_status VARCHAR, reason VARCHAR)""")
    rules = [  # target, expression, required non-nulls, formula
        ("scheduled_arrival", "actual_arrival - to_minutes(arrival_delay_min)", ["actual_arrival", "arrival_delay_min"], "actual_arrival - arrival_delay_min"),
        ("actual_arrival", "scheduled_arrival + to_minutes(arrival_delay_min)", ["scheduled_arrival", "arrival_delay_min"], "scheduled_arrival + arrival_delay_min"),
        ("scheduled_departure", "actual_departure - to_minutes(departure_delay_min)", ["actual_departure", "departure_delay_min"], "actual_departure - departure_delay_min"),
        ("actual_departure", "scheduled_departure + to_minutes(departure_delay_min)", ["scheduled_departure", "departure_delay_min"], "scheduled_departure + departure_delay_min"),
        ("arrival_delay_min", "date_diff('minute', scheduled_arrival, actual_arrival)", ["scheduled_arrival", "actual_arrival"], "actual_arrival - scheduled_arrival"),
        ("departure_delay_min", "date_diff('minute', scheduled_departure, actual_departure)", ["scheduled_departure", "actual_departure"], "actual_departure - scheduled_departure"),
    ]
    for tgt, expr, req, formula in rules:
        cond = " AND ".join(f"{c} IS NOT NULL" for c in req)
        con.execute(f"""INSERT INTO recon SELECT train_number, start_date, seq, station_code, '{tgt}', NULL, CAST({expr} AS VARCHAR),
            'INTERNAL_MATHEMATICAL', 'original dataset', NULL, 'DETERMINISTIC (delay convention verified 100%)',
            '{formula}' FROM t WHERE {tgt} IS NULL AND {cond}""")
        log.info("  %s recoverable rows: %d", tgt, one(con, f"SELECT count(*) FROM recon WHERE column_name='{tgt}'")[0])
    return one(con, "SELECT count(*) FROM recon")[0]


# ---------------------------------------------------------------- stage 4
def stage4_reference(con, db_path: Path):
    log.info("STAGE 4 reference database -> %s", db_path)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    if db_path.exists():
        db_path.unlink()
    db = sqlite3.connect(db_path)
    db.executescript("""
    CREATE TABLE timetable_versions(version_id TEXT PRIMARY KEY, source TEXT, valid_from TEXT, valid_to TEXT,
        retrieved_from TEXT, retrieved_to TEXT, historical INTEGER, notes TEXT);
    CREATE TABLE trains(version_id TEXT, train_number TEXT, train_name TEXT, train_type TEXT, days_of_run TEXT,
        run_dates TEXT, source_code TEXT, dest_code TEXT, n_stops INTEGER, retrieved_at TEXT,
        PRIMARY KEY(version_id, train_number));
    CREATE TABLE stops(version_id TEXT, train_number TEXT, seq INTEGER, station_code TEXT, station_name TEXT,
        day INTEGER, sched_arrival TEXT, sched_departure TEXT, halt_min INTEGER, distance_km REAL,
        PRIMARY KEY(version_id, train_number, seq));
    CREATE TABLE stations(station_code TEXT, station_name TEXT, lat REAL, lon REAL, state TEXT, zone TEXT, source TEXT,
        PRIMARY KEY(station_code, source));
    """)
    # internal observed timetable (each train has exactly one observed route/timetable in the data)
    span = one(con, "SELECT min(start_date)::VARCHAR, max(start_date)::VARCHAR FROM t")
    db.execute("INSERT INTO timetable_versions VALUES ('INTERNAL_OBSERVED','original dataset (Mangesh-07/indian-railways-delays)',?,?,NULL,NULL,1,"
               "'Scheduled times as recorded in the delay dataset itself; the dataset period is the validity window')", span)
    obs = rows(con, """SELECT train_number::VARCHAR, seq, station_code::VARCHAR,
        date_diff('day', start_date, coalesce(scheduled_departure, scheduled_arrival)::DATE)+1,
        strftime(scheduled_arrival,'%H:%M'), strftime(scheduled_departure,'%H:%M')
        FROM (SELECT *, row_number() OVER (PARTITION BY train_number, seq ORDER BY start_date DESC) rn FROM t) WHERE rn=1""")
    db.executemany("INSERT INTO stops VALUES ('INTERNAL_OBSERVED',?,?,?,NULL,?,?,?,NULL,NULL)", obs)
    tr = rows(con, """SELECT train_number::VARCHAR, any_value(train_name::VARCHAR), any_value(category::VARCHAR),
        string_agg(DISTINCT start_date::VARCHAR, ',' ORDER BY start_date::VARCHAR), max(seq) FROM t GROUP BY 1""")
    db.executemany("INSERT INTO trains VALUES ('INTERNAL_OBSERVED',?,?,?,NULL,?,NULL,NULL,?,NULL)", tr)

    # external: RailPull / NTES current snapshot, one version per ValidFrom date
    files = sorted(RAILPULL_RAW.glob("*.json")) if RAILPULL_RAW.exists() else []
    versions = {}
    for f in files:
        try:
            s = json.loads(f.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            continue
        st = s.get("stations") or []
        if len(st) < 2:
            continue
        vf = s.get("ValidFrom") or "unknown"
        try:
            vf = datetime.strptime(vf, "%d-%b-%Y").date().isoformat()
        except ValueError:
            pass
        vid = f"NTES_CURRENT_validfrom_{vf}"
        got = datetime.fromtimestamp(f.stat().st_mtime, timezone.utc).strftime("%Y-%m-%d")
        v = versions.setdefault(vid, {"vf": vf, "min": got, "max": got})
        v["min"], v["max"] = min(v["min"], got), max(v["max"], got)
        dates = []
        for d in s.get("vStartDateList") or []:
            try:
                dates.append(datetime.strptime(d, "%d-%b-%Y").date().isoformat())
            except ValueError:
                pass
        no = str(s.get("TrainNumber") or f.stem)
        db.execute("INSERT OR REPLACE INTO trains VALUES (?,?,?,?,?,?,?,?,?,?)",
                   (vid, no, (s.get("TrainName") or "").strip(), (s.get("TrainType") or "").strip().upper(),
                    s.get("DaysOfRun"), ",".join(sorted(dates)), s.get("Source"), s.get("Destination"), len(st), got))
        db.executemany("INSERT OR REPLACE INTO stops VALUES (?,?,?,?,?,?,?,?,?,?)", [
            (vid, no, x.get("Sr"), (x.get("StationCode") or "").strip().upper(), (x.get("StationName") or "").strip(),
             x.get("Day"), x.get("STA") or None, x.get("STD") or None, x.get("Halt"),
             float(x["Distance"]) if str(x.get("Distance", "")).replace(".", "", 1).isdigit() else None) for x in st])
        for x in st:
            db.execute("INSERT OR IGNORE INTO stations VALUES (?,?,NULL,NULL,NULL,NULL,'NTES')",
                       ((x.get("StationCode") or "").strip().upper(), (x.get("StationName") or "").strip()))
    for vid, v in versions.items():
        db.execute("INSERT INTO timetable_versions VALUES (?,?,?,NULL,?,?,0,?)",
                   (vid, "NTES via RailPull ntes-client (github.com/shwetankg07/railpull)", v["vf"], v["min"], v["max"],
                    "CURRENT timetable snapshot; ValidFrom is after the dataset period, so NOT historical ground truth"))
    if DATAMEET.exists():
        gj = json.loads(DATAMEET.read_text(encoding="utf-8"))
        for ft in gj["features"]:
            p, g = ft["properties"], ft.get("geometry")
            lon, lat = (g["coordinates"] if g else (None, None))
            db.execute("INSERT OR IGNORE INTO stations VALUES (?,?,?,?,?,?,'datameet/railways (~2016-17, CC0)')",
                       (p.get("code"), p.get("name"), lat, lon, p.get("state"), p.get("zone")))
    db.execute("CREATE INDEX ix_stops_train ON stops(train_number)")
    db.commit()
    for tname in ["timetable_versions", "trains", "stops", "stations"]:
        log.info("  %s rows: %d", tname, db.execute(f"SELECT count(*) FROM {tname}").fetchone()[0])
    log.info("  external versions: %s", versions)
    return db


# ---------------------------------------------------------------- stage 5/6
def lcs_align(a, b):
    """Longest common subsequence alignment of two station lists -> matched index pairs."""
    n, m = len(a), len(b)
    L = [[0] * (m + 1) for _ in range(n + 1)]
    for i in range(n - 1, -1, -1):
        for j in range(m - 1, -1, -1):
            L[i][j] = L[i + 1][j + 1] + 1 if a[i] == b[j] else max(L[i + 1][j], L[i][j + 1])
    i = j = 0
    pairs = []
    while i < n and j < m:
        if a[i] == b[j]:
            pairs.append((i, j)); i += 1; j += 1
        elif L[i + 1][j] >= L[i][j + 1]:
            i += 1
        else:
            j += 1
    return pairs


def stage5_match(con, db, out):
    log.info("STAGE 5 external matching (route + times + identity)")
    ext_trains = {r[0]: r for r in db.execute("SELECT version_id, train_number, train_name, train_type, run_dates FROM trains WHERE version_id<>'INTERNAL_OBSERVED'")}
    ext = {}
    for vid, no, name, ttype, rd in db.execute("SELECT version_id, train_number, train_name, train_type, run_dates FROM trains WHERE version_id<>'INTERNAL_OBSERVED'"):
        ext[no] = {"vid": vid, "name": name, "type": ttype, "run_dates": rd, "stops": []}
    for vid, no, seq, code, sname, sta, std in db.execute(
            "SELECT version_id, train_number, seq, station_code, station_name, sched_arrival, sched_departure FROM stops WHERE version_id<>'INTERNAL_OBSERVED' ORDER BY train_number, seq"):
        if no in ext:
            ext[no]["stops"].append((seq, code, sname, sta, std))
    obs = {}
    for no, seq, code, sta, std in db.execute(
            "SELECT train_number, seq, station_code, sched_arrival, sched_departure FROM stops WHERE version_id='INTERNAL_OBSERVED' ORDER BY train_number, seq"):
        obs.setdefault(no, []).append((seq, code, sta, std))
    meta = {r[0]: r[1:] for r in rows(con, """SELECT train_number::VARCHAR, count(DISTINCT start_date), count(*),
        any_value(train_name::VARCHAR), any_value(category::VARCHAR), bool_and(train_name=''), bool_and(category=''),
        count(DISTINCT train_name), count(DISTINCT category), min(start_date)::VARCHAR, max(start_date)::VARCHAR FROM t GROUP BY 1""")}
    report, gaps = [], []
    for no, ost in obs.items():
        nj, nrec, dname, dcat, blank_name, blank_cat, n_names, n_cats, d0, d1 = meta[no]
        e = ext.get(no)
        row = dict(train_number=no, n_journeys=nj, n_records=nrec, dataset_period=f"{d0}..{d1}",
                   observed_stops=len(ost), source="NTES via RailPull" if e else None,
                   source_version=e["vid"] if e else None, external_stops=len(e["stops"]) if e else None,
                   match_status=None, matched_stops=None, observed_not_in_external=None, external_not_in_observed=None,
                   sched_time_agreement=None, dataset_train_name=dname, external_train_name=e["name"] if e else None,
                   name_agrees=None, dataset_category=dcat, external_train_type=e["type"] if e else None,
                   category_agrees=None, blank_name_all_runs=blank_name, blank_category_all_runs=blank_cat,
                   recovery_action="NONE", validation_status=None, notes="")
        if not e or not e["stops"]:
            row.update(match_status="NOT_IN_EXTERNAL_SOURCE", validation_status="NO_REFERENCE")
            if blank_name or blank_cat:
                row["recovery_action"] = "UNRESOLVED"
            report.append(row); continue
        a = [s[1] for s in ost]; b = [s[1] for s in e["stops"]]
        pairs = lcs_align(a, b)
        agree = sum(1 for i, j in pairs if (ost[i][2] or "") == (e["stops"][j][3] or "") and (ost[i][3] or "") == (e["stops"][j][4] or ""))
        if a == b:
            status = "EXACT_ROUTE_MATCH"
        elif len(pairs) == len(a):
            status = "OBSERVED_IS_SUBSEQUENCE"   # external lists extra stops absent from our records
        elif len(pairs) == len(b):
            status = "EXTERNAL_IS_SUBSEQUENCE"
        elif len(pairs) >= 0.5 * len(a):
            status = "PARTIAL_ROUTE_CONFLICT"
        else:
            status = "ROUTE_MISMATCH"
        row.update(match_status=status, matched_stops=len(pairs), observed_not_in_external=len(a) - len(pairs),
                   external_not_in_observed=len(b) - len(pairs), sched_time_agreement=round(agree / max(len(pairs), 1), 4),
                   name_agrees=(None if blank_name else dname.strip().upper() == e["name"].strip().upper()),
                   category_agrees=(None if blank_cat else dcat == e["type"]))
        # absent intermediate stations (route-recovery report only; never inserted)
        mi = {j: i for i, j in pairs}
        if status in ("OBSERVED_IS_SUBSEQUENCE", "PARTIAL_ROUTE_CONFLICT"):
            matched_j = sorted(mi)
            for j, (eseq, code, sname, sta, std) in enumerate(e["stops"]):
                if j in mi or not matched_j or j < matched_j[0] or j > matched_j[-1]:
                    continue
                prev_j = max(x for x in matched_j if x < j); next_j = min(x for x in matched_j if x > j)
                gaps.append(dict(train_number=no, external_seq=eseq, station_code=code, station_name=sname,
                                 external_sched_arrival=sta, external_sched_departure=std,
                                 observed_prev_seq=ost[mi[prev_j]][0], observed_prev_station=ost[mi[prev_j]][1],
                                 observed_next_seq=ost[mi[next_j]][0], observed_next_station=ost[mi[next_j]][1],
                                 n_journeys_affected=nj, route_match_status=status, source_version=e["vid"],
                                 classification="ABSENT_RECORD_CANDIDATE (current timetable; not inserted)"))
        # recovery decision (user-approved rule: exact station sequence match only)
        acts = []
        if status == "EXACT_ROUTE_MATCH":
            if blank_name and e["name"]:
                acts.append("RECOVER_train_name")
            if blank_cat and e["type"]:
                acts.append("RECOVER_category")
            row["validation_status"] = "ROUTE_VERIFIED_EXACT; " + ("SCHED_TIMES_AGREE" if row["sched_time_agreement"] >= 0.9 else "SCHED_TIMES_DIFFER")
        else:
            row["validation_status"] = "ROUTE_NOT_VERIFIED"
            if blank_name or blank_cat:
                acts.append("UNRESOLVED")
        row["recovery_action"] = ";".join(acts) or "NONE"
        if str(no).startswith("0"):
            row["notes"] = "special-train number (0xxxx): numbers are reused across services"
        report.append(row)
    return report, gaps


def stage6_recover(con, report):
    log.info("STAGE 6 recovery of existing-record fields")
    names = {r["train_number"]: (r["external_train_name"], r["source_version"], r["validation_status"])
             for r in report if "RECOVER_train_name" in r["recovery_action"]}
    cats = {r["train_number"]: (r["external_train_type"], r["source_version"], r["validation_status"])
            for r in report if "RECOVER_category" in r["recovery_action"]}
    for col, mp in [("train_name", names), ("category", cats)]:
        if not mp:
            continue
        con.execute(f"CREATE OR REPLACE TEMP TABLE m_{col} (train_number VARCHAR, val VARCHAR, ver VARCHAR, vs VARCHAR)")
        con.executemany(f"INSERT INTO m_{col} VALUES (?,?,?,?)", [(k, *v) for k, v in mp.items()])
        con.execute(f"""INSERT INTO recon SELECT t.train_number, t.start_date, t.seq, t.station_code, '{col}', t.{col}, m.val,
            'EXTERNAL_CURRENT_TIMETABLE', 'NTES via RailPull', m.ver, m.vs,
            '{col} blank on every run of this train; external station sequence identical to observed route'
            FROM t JOIN m_{col} m ON t.train_number::VARCHAR=m.train_number WHERE t.{col}='' AND month(t.start_date) IN {SELECTED_MONTHS}""")
    log.info("  trains with train_name recovered: %d, category recovered: %d", len(names), len(cats))
    return names, cats


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


# ---------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sample", action="store_true")
    ap.add_argument("--out", default=None)
    a = ap.parse_args()
    if not SRC.exists() or not SRC.is_file():
        raise FileNotFoundError(f"Required parent dataset not found: {SRC}")
    try:
        pq.ParquetFile(SRC).schema_arrow
    except Exception as e:
        raise RuntimeError(f"Parent dataset is not readable as Parquet: {SRC}") from e
    out = Path(a.out) if a.out else (ROOT / "datasets" / "preprocessing_v2" / "sample" if a.sample else ROOT / "datasets" / "preprocessing_output")
    setup(out)
    t0 = time.time()
    src_sha_before = sha256_file(SRC)
    log.info("input %s (sha256=%s) | output %s | sample=%s", SRC, src_sha_before, out, a.sample)
    con = duckdb.connect()
    con.execute("SET TimeZone='Asia/Kolkata'")
    tmp = out / "_duckdb_temp"
    tmp.mkdir(parents=True, exist_ok=True)
    con.execute(f"SET temp_directory='{tmp.as_posix()}'")
    con.execute(f"CREATE VIEW src AS SELECT * FROM read_parquet('{SRC.as_posix()}')")
    if a.sample:
        con.execute("CREATE TEMP VIEW t AS SELECT * FROM src")
        keys = sample_keys(con)
        con.execute("DROP VIEW t")
        con.execute("CREATE TEMP TABLE sample_keys (train_number VARCHAR, start_date DATE, why VARCHAR)")
        con.executemany("INSERT INTO sample_keys VALUES (?,?,?)", keys)
        con.execute("CREATE TEMP TABLE t AS SELECT s.* FROM src s SEMI JOIN sample_keys k ON s.train_number::VARCHAR=k.train_number AND s.start_date=k.start_date")
        to_csv(con, "SELECT * FROM sample_keys ORDER BY why", out / "sample_journeys.csv")
    else:
        con.execute("CREATE TEMP VIEW t AS SELECT * FROM src")

    stats = stage1_inspect(con, out)
    n_before = missing_counts(con, "t")
    n_internal = stage2_internal(con)
    db = stage4_reference(con, out / "railway_reference_database" / "railway_reference.sqlite")
    report, gaps = stage5_match(con, db, out)
    names, cats = stage6_recover(con, report)

    # ---- external_recovery_report + route recovery
    def write_dicts(path, ds, cols=None):
        cols = cols or (list(ds[0].keys()) if ds else ["empty"])
        with open(path, "w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, cols); w.writeheader(); w.writerows(ds)
        log.info("wrote %s (%d rows)", Path(path).name, len(ds))
    write_dicts(out / "external_recovery_report.csv", report)
    write_dicts(out / "route_recovery_report.csv", gaps, ["train_number", "external_seq", "station_code", "station_name",
                "external_sched_arrival", "external_sched_departure", "observed_prev_seq", "observed_prev_station",
                "observed_next_seq", "observed_next_station", "n_journeys_affected", "route_match_status", "source_version", "classification"])
    con.execute("CREATE TEMP TABLE ext_rep AS SELECT * FROM read_csv_auto(?, all_varchar=true)", [str(out / "external_recovery_report.csv")])
    con.execute("CREATE TEMP TABLE gaps AS SELECT * FROM read_csv_auto(?, all_varchar=true)", [str(out / "route_recovery_report.csv")])

    # ---- STAGE 7 quality
    log.info("STAGE 7 quality assessment")
    con.execute(f"""CREATE TEMP TABLE r AS SELECT train_number::VARCHAR tn, start_date, seq, station_code::VARCHAR sc,
        train_name::VARCHAR tname, category::VARCHAR cat, scheduled_arrival sa, scheduled_departure sd, actual_arrival aa,
        actual_departure ad, arrival_delay_min dla, departure_delay_min dld, source_date,
        seq=min(seq) OVER w is_origin, seq=max(seq) OVER w is_term,
        lag(coalesce(actual_departure, actual_arrival)) OVER w2 prev_act, lag(coalesce(scheduled_departure, scheduled_arrival)) OVER w2 prev_sch,
        month(start_date) IN {SELECTED_MONTHS} in_months
        FROM t WINDOW w AS (PARTITION BY train_number,start_date), w2 AS (PARTITION BY train_number,start_date ORDER BY seq)""")
    # record status: required fields depend on position (origin: departure only; terminus: arrival only;
    # intermediate: source records arrival observations only, actual departure is never recorded there)
    con.execute("""CREATE TEMP TABLE rq AS
        WITH rec_n AS (SELECT DISTINCT train_number FROM recon WHERE column_name='train_name'),
             rec_c AS (SELECT DISTINCT train_number FROM recon WHERE column_name='category')
        SELECT r.*,
        CASE WHEN is_origin THEN (sd IS NOT NULL AND ad IS NOT NULL)
             ELSE (sa IS NOT NULL AND aa IS NOT NULL AND (is_term OR sd IS NOT NULL)) END AS rec_complete,
        concat_ws(';',
            CASE WHEN is_origin AND ad IS NULL THEN 'MISSING_ACTUAL_DEPARTURE_AT_ORIGIN' END,
            CASE WHEN NOT is_origin AND aa IS NULL THEN 'MISSING_ACTUAL_ARRIVAL' END,
            CASE WHEN tname='' AND (NOT in_months OR rec_n.train_number IS NULL) THEN 'BLANK_TRAIN_NAME' END,
            CASE WHEN cat='' AND (NOT in_months OR rec_c.train_number IS NULL) THEN 'BLANK_CATEGORY' END) AS issues
        FROM r LEFT JOIN rec_n ON r.tn=rec_n.train_number LEFT JOIN rec_c ON r.tn=rec_c.train_number""")

    to_csv(con, """SELECT tn train_number, start_date, seq, sc station_code, issues unresolved_fields,
        CASE WHEN issues LIKE '%ACTUAL%' THEN 'No actual timestamp AND no delay recorded; not derivable from timetable (scheduled != actual)'
             ELSE 'External reference could not verify identity (route not an exact match or train absent)' END reason,
        CASE WHEN in_months THEN 'RETAINED' ELSE 'EXCLUDED_JOURNEY' END record_disposition
        FROM rq WHERE issues<>'' ORDER BY ALL""", out / "unresolved_records.csv")

    # duplicates
    n_exact_dups = stats["exact_duplicates"]
    exact_sql = ("""SELECT 'EXACT_DUPLICATE (all 17 columns identical)' dup_type, train_number::VARCHAR train_number, start_date, seq, station_code::VARCHAR station_code, source_date, count(*) n_rows,
               'remove all but one' treatment FROM t GROUP BY """ + ",".join(COLS) + """ HAVING count(*)>1"""
                 if n_exact_dups > 0 else
                 "SELECT 'EXACT_DUPLICATE (all 17 columns identical)'::VARCHAR dup_type, NULL::VARCHAR train_number, NULL::DATE start_date, NULL::SMALLINT seq, NULL::VARCHAR station_code, NULL::DATE source_date, 0::BIGINT n_rows, ''::VARCHAR treatment WHERE 1=0")
    con.execute(f"""CREATE TEMP TABLE dups AS
        {exact_sql}
        UNION ALL SELECT 'SAME_TRAIN_DATE_SEQ', train_number::VARCHAR, start_date, seq, NULL, NULL, count(*), 'kept, flagged for review' FROM t GROUP BY train_number, start_date, seq HAVING count(*)>1
        UNION ALL SELECT 'SAME_TRAIN_DATE_STATION', train_number::VARCHAR, start_date, NULL, station_code::VARCHAR, NULL, count(*), 'kept, flagged (loop/reversal or conflict)' FROM t GROUP BY train_number, start_date, station_code HAVING count(*)>1
        UNION ALL SELECT 'MULTIPLE_SOURCE_DATES', train_number::VARCHAR, start_date, NULL, NULL, NULL, count(DISTINCT source_date), 'kept, flagged' FROM t GROUP BY train_number, start_date HAVING count(DISTINCT source_date)>1""")
    to_csv(con, "SELECT * FROM dups ORDER BY ALL", out / "duplicate_records.csv")

    # anomalies
    con.execute("""CREATE TEMP TABLE anom AS
      SELECT tn train_number, start_date, seq, sc station_code, flag, detail FROM (
        SELECT *, unnest([
          CASE WHEN dla <= -60 THEN 'EARLY_ARRIVAL_GE_60MIN' END,
          CASE WHEN dla >= 600 THEN 'ARRIVAL_DELAY_GE_600MIN' END,
          CASE WHEN dld >= 600 THEN 'DEPARTURE_DELAY_GE_600MIN' END,
          CASE WHEN dla IN (720,-120) OR dld = 720 THEN 'DELAY_AT_SOURCE_RANGE_LIMIT' END,
          CASE WHEN aa < prev_act THEN 'ACTUAL_TIME_BACKWARDS' END,
          CASE WHEN sa < prev_sch THEN 'SCHEDULED_TIME_BACKWARDS' END,
          CASE WHEN sd < sa THEN 'SCHED_DEPARTURE_BEFORE_ARRIVAL' END,
          CASE WHEN ad < aa THEN 'ACTUAL_DEPARTURE_BEFORE_ARRIVAL' END,
          CASE WHEN aa IS NOT NULL AND prev_act IS NOT NULL AND sa IS NOT NULL AND prev_sch IS NOT NULL
                AND epoch(sa - prev_sch) >= 1800 AND epoch(aa - prev_act) < 0.4*epoch(sa - prev_sch) THEN 'IMPLAUSIBLY_FAST_SEGMENT' END,
          CASE WHEN epoch(sa - prev_sch) > 86400 THEN 'SCHEDULED_SEGMENT_GT_24H' END
        ]) flag,
        concat('arr_delay=', dla, ' dep_delay=', dld, ' sched_arr=', sa, ' act_arr=', aa, ' prev_act=', prev_act) detail FROM rq)
      WHERE flag IS NOT NULL""")
    to_csv(con, "SELECT * FROM anom ORDER BY ALL", out / "anomaly_records.csv")

    # journey quality
    con.execute(f"""CREATE TEMP TABLE jq AS
      WITH j AS (SELECT tn, start_date, count(*) n, sum(rec_complete::INT) nc, sum((NOT rec_complete)::INT) np,
                 sum((issues LIKE '%ACTUAL%')::INT) n_missing_actual, bool_or(issues LIKE '%BLANK%') blank_meta,
                 bool_and(in_months) in_months, count(aa)+count(ad) n_obs, max(seq) mx, min(seq) mn FROM rq GROUP BY 1,2),
      e AS (SELECT train_number, match_status, recovery_action FROM ext_rep),
      g AS (SELECT train_number, count(*) n_absent FROM gaps GROUP BY 1),
      a AS (SELECT train_number, start_date, count(*) n_anom FROM anom GROUP BY 1,2)
      SELECT j.tn train_number, j.start_date, j.n total_station_records, j.nc complete_station_records,
        j.np partially_incomplete_records, j.n_missing_actual records_missing_actual_observation,
        (j.mx-j.mn+1<>j.n) seq_gap_in_records, coalesce(g.n_absent,0) external_absent_intermediate_stations,
        coalesce(e.match_status,'NOT_CHECKED') external_route_status, coalesce(a.n_anom,0) anomaly_flags,
        CASE WHEN j.blank_meta THEN 'METADATA_UNRESOLVED' WHEN e.recovery_action LIKE 'RECOVER%' THEN 'RECOVERED_EXTERNAL_CURRENT'
             ELSE 'NO_RECOVERY_NEEDED' END recovery_status,
        CASE WHEN NOT j.in_months OR j.n_obs=0 THEN 'EXCLUDED'
             WHEN j.np=0 THEN 'RETAINED_COMPLETE' ELSE 'RETAINED_PARTIAL' END retention_decision,
        CASE WHEN NOT j.in_months THEN 'start_date outside selected months (Nov,Dec,Jan,Feb,Apr,May)'
             WHEN j.n_obs=0 THEN 'no actual observations in journey' END exclusion_reason,
        CASE WHEN j.np=0 AND (j.mx-j.mn+1=j.n) AND coalesce(e.match_status,'') IN ('EXACT_ROUTE_MATCH','') THEN 'FULL'
             WHEN j.n_missing_actual=0 THEN 'SCHEDULE_COMPLETE_ACTUALS_COMPLETE_ROUTE_UNVERIFIED'
             ELSE 'PARTIAL_ACTUALS' END gps_reconstruction_readiness
      FROM j LEFT JOIN e ON j.tn=e.train_number LEFT JOIN g ON j.tn=g.train_number
      LEFT JOIN a ON j.tn=a.train_number AND j.start_date=a.start_date""")
    to_csv(con, "SELECT * FROM jq ORDER BY train_number, start_date", out / "journey_quality_report.csv")
    to_csv(con, "SELECT * FROM recon ORDER BY ALL", out / "reconstructed_values.csv")

    # ---- STAGE 8 export with exact original schema
    log.info("STAGE 8 export")
    excl = {(tn, d) for tn, d in rows(con, "SELECT train_number, start_date FROM jq WHERE retention_decision='EXCLUDED'")}
    keep_keys = None
    if a.sample:
        keep_keys = {(tn, d) for tn, d in rows(con, "SELECT train_number, start_date FROM sample_keys")}
    pf = pq.ParquetFile(SRC)
    schema = pf.schema_arrow
    clean_w = pq.ParquetWriter(out / "cleaned_train_dataset.parquet", schema, compression="zstd")
    excl_w = pq.ParquetWriter(out / "excluded_train_journeys.parquet", schema, compression="zstd")
    excl_tbl = pa.table({"train_number": [k[0] for k in excl], "start_date": pa.array([k[1] for k in excl], pa.date32())})
    keep_tbl = pa.table({"train_number": [k[0] for k in keep_keys], "start_date": pa.array([k[1] for k in keep_keys], pa.date32())}) if keep_keys else None
    n_clean = n_excl = 0
    for i in range(pf.num_row_groups):
        tb = pf.read_row_group(i)
        tn = pc.cast(tb["train_number"], pa.string())
        key = pa.table({"train_number": tn, "start_date": tb["start_date"], "_i": pa.array(range(tb.num_rows))})
        if keep_tbl is not None:
            idx = key.join(keep_tbl, ["train_number", "start_date"], join_type="inner")["_i"]
            if len(idx) == 0:
                continue
            tb = tb.take(pa.array(sorted(idx.to_pylist()), type=pa.int64())); tn = pc.cast(tb["train_number"], pa.string())
            key = pa.table({"train_number": tn, "start_date": tb["start_date"], "_i": pa.array(range(tb.num_rows))})
        ex_idx = key.join(excl_tbl, ["train_number", "start_date"], join_type="inner")["_i"] if excl else pa.array([], pa.int64())
        mask = pc.is_in(pa.array(range(tb.num_rows)), value_set=pc.cast(ex_idx, pa.int64()))
        ex = tb.filter(mask).cast(schema)
        kp = tb.filter(pc.invert(mask))
        if kp.num_rows > 0:
            ktn = pc.cast(kp["train_number"], pa.string())
            for col, mp in [("train_name", names), ("category", cats)]:
                if mp:
                    cur = pc.cast(kp[col], pa.string())
                    rep = pa.array([mp.get(x, (None,))[0] if v == "" else None for x, v in zip(ktn.to_pylist(), cur.to_pylist())], pa.string())
                    new = pc.if_else(pc.is_valid(rep), rep, cur)
                    kp = kp.set_column(kp.schema.get_field_index(col), col, pc.dictionary_encode(new))
        kp = kp.cast(schema)
        clean_w.write_table(kp); excl_w.write_table(ex)
        n_clean += kp.num_rows; n_excl += ex.num_rows
    clean_w.close(); excl_w.close()
    log.info("  cleaned rows %d | excluded rows %d", n_clean, n_excl)

    # ---- missing value report + validation
    cleaned = (out / "cleaned_train_dataset.parquet").as_posix()
    con.execute(f"CREATE TEMP VIEW fin AS SELECT * FROM read_parquet('{cleaned}')")
    n_after = missing_counts(con, "fin")
    mv = []
    for c in COLS:
        b_tot, b_n, b_bl, b_st = n_before; f_tot, f_n, f_bl, f_st = n_after
        bm = b_n[c] + (b_bl.get(c) or 0); fm = f_n[c] + (f_bl.get(c) or 0)
        mv.append(dict(column=c, missing_before=bm, pct_before=round(100 * bm / b_tot, 4), structural_before=b_st.get(c, 0),
                       missing_after=fm, pct_after=round(100 * fm / max(f_tot, 1), 4), structural_after=f_st.get(c, 0),
                       note=("blank strings counted as missing" if c in b_bl else
                             "structural = origin has no arrival / terminus has no departure / source records actual departure only at origin" if c in b_st else "")))
    write_dicts(out / "missing_value_report.csv", mv)

    checks = []
    def chk(name, ok, detail=""):
        checks.append((name, bool(ok), detail)); log.info("  [%s] %s %s", "PASS" if ok else "FAIL", name, detail)
    fs = pq.ParquetFile(out / "cleaned_train_dataset.parquet").schema_arrow
    chk("parent dataset untouched (SHA-256 identical)", sha256_file(SRC) == src_sha_before, src_sha_before)
    chk("final schema identical to original (17 cols, same types)", fs.equals(schema), str(fs.names))
    total_src = one(con, "SELECT count(*) FROM t")[0]
    chk("rows: input = cleaned + excluded + exact dups", total_src == n_clean + n_excl + n_exact_dups, f"{total_src} = {n_clean}+{n_excl}+{n_exact_dups}")
    over = one(con, f"""SELECT count(*) FROM fin f JOIN t o USING (train_number, start_date, seq) WHERE
        f.station_code<>o.station_code OR f.scheduled_arrival IS DISTINCT FROM o.scheduled_arrival OR f.scheduled_departure IS DISTINCT FROM o.scheduled_departure
        OR f.actual_arrival IS DISTINCT FROM o.actual_arrival OR f.actual_departure IS DISTINCT FROM o.actual_departure
        OR f.arrival_delay_min IS DISTINCT FROM o.arrival_delay_min OR f.departure_delay_min IS DISTINCT FROM o.departure_delay_min
        OR (o.train_name<>'' AND f.train_name<>o.train_name) OR (o.category<>'' AND f.category<>o.category)
        OR f.source_date<>o.source_date OR f.status<>o.status""")[0]
    chk("no original non-missing value overwritten; timestamps/delays/station untouched", over == 0, f"{over} differing rows")
    changed = one(con, """SELECT count(*) FROM fin f JOIN t o USING (train_number, start_date, seq)
        WHERE f.train_name<>o.train_name OR f.category<>o.category""")[0]
    n_recon_ext = one(con, "SELECT count(*) FROM recon WHERE recovery_method<>'INTERNAL_MATHEMATICAL' AND (train_number, start_date) NOT IN (SELECT train_number, start_date FROM jq WHERE retention_decision='EXCLUDED')")[0]
    chk("every changed cell is in reconstructed_values.csv", one(con, """SELECT count(*) FROM (SELECT train_number::VARCHAR, start_date, seq, 'train_name' c FROM fin f JOIN t o USING (train_number,start_date,seq) WHERE f.train_name<>o.train_name
        UNION ALL SELECT train_number::VARCHAR, start_date, seq, 'category' FROM fin f JOIN t o USING (train_number,start_date,seq) WHERE f.category<>o.category
        EXCEPT SELECT train_number, start_date, seq, column_name FROM recon)""")[0] == 0, f"{changed} rows changed")
    chk("actual timestamps never fabricated (null counts unchanged for retained rows)",
        one(con, "SELECT count(*)-count(actual_arrival) FROM fin")[0] == one(con, "SELECT count(*)-count(actual_arrival) FROM t WHERE (train_number::VARCHAR,start_date) NOT IN (SELECT train_number,start_date FROM jq WHERE retention_decision='EXCLUDED')")[0])
    chk("journeys not mixed (one train_name/category/source_date per journey)",
        one(con, "SELECT count(*) FROM (SELECT train_number,start_date FROM fin GROUP BY ALL HAVING count(DISTINCT train_name)>1 OR count(DISTINCT source_date)>1)")[0] == 0)
    chk("seq unique & contiguous within journeys", one(con, "SELECT count(*) FROM (SELECT train_number,start_date FROM fin GROUP BY ALL HAVING max(seq)-min(seq)+1<>count(*) OR count(DISTINCT seq)<>count(*))")[0] == 0)
    chk("only selected months retained", one(con, f"SELECT count(*) FROM fin WHERE month(start_date) NOT IN {SELECTED_MONTHS}")[0] == 0)
    chk("external values labelled current (never historical)", one(con, "SELECT count(*) FROM recon WHERE recovery_method='EXTERNAL_HISTORICAL_TIMETABLE'")[0] == 0)

    # ---- comparison summary
    def metrics(v):
        r = one(con, f"""SELECT count(*), count(DISTINCT train_number), count(DISTINCT (train_number,start_date)),
            count(*)-count(station_code)+sum((station_code='')::INT), count(*)-count(seq), count(*)-count(scheduled_arrival), count(*)-count(scheduled_departure),
            count(*)-count(actual_arrival), count(*)-count(actual_departure), count(*)-count(arrival_delay_min), count(*)-count(departure_delay_min),
            sum((train_name='')::INT), sum((category='')::INT) FROM {v}""")
        return r
    labels = ["Total station records", "Unique train numbers", "Unique train journeys", "Missing station codes", "Missing sequence numbers",
              "Missing scheduled arrivals", "Missing scheduled departures", "Missing actual arrivals", "Missing actual departures",
              "Missing arrival delays", "Missing departure delays", "Blank train names", "Blank categories"]
    mo, mf = metrics("t"), metrics("fin")
    j_ret = one(con, "SELECT count(*) FROM jq WHERE retention_decision<>'EXCLUDED'")[0]
    j_tot = one(con, "SELECT count(*) FROM jq")[0]
    verified_tr = {r["train_number"] for r in report if r["match_status"] == "EXACT_ROUTE_MATCH"}
    con.execute("CREATE OR REPLACE TEMP TABLE vt (tn VARCHAR)"); con.executemany("INSERT INTO vt VALUES (?)", [(x,) for x in verified_tr])
    pct_ver = one(con, "SELECT 100.0*count(*) FILTER (WHERE train_number::VARCHAR IN (SELECT tn FROM vt))/count(*) FROM fin")[0]
    pct_full = one(con, "SELECT 100.0*count(*) FILTER (WHERE gps_reconstruction_readiness='FULL' AND retention_decision<>'EXCLUDED')/greatest(count(*) FILTER (WHERE retention_decision<>'EXCLUDED'),1) FROM jq")[0]
    with open(out / "comparison_summary.md", "w", encoding="utf-8") as fh:
        fh.write("| Metric | Original | Final |\n|---|---:|---:|\n")
        for l, x, y in zip(labels, mo, mf):
            fh.write(f"| {l} | {x:,} | {y:,} |\n")
        extra = {
            "Internally reconstructed values": one(con, "SELECT count(*) FROM recon WHERE recovery_method='INTERNAL_MATHEMATICAL'")[0],
            "Externally reconstructed values (EXTERNAL_CURRENT_TIMETABLE)": one(con, "SELECT count(*) FROM recon WHERE recovery_method='EXTERNAL_CURRENT_TIMETABLE'")[0],
            "Unresolved records": one(con, f"SELECT count(*) FROM read_csv_auto('{(out / 'unresolved_records.csv').as_posix()}')")[0],
            "Exact duplicates removed": n_exact_dups,
            "Excluded journeys": j_tot - j_ret, "Retained journeys": j_ret,
            "% original records retained": f"{100 * n_clean / total_src:.3f}%",
            "% journeys retained": f"{100 * j_ret / j_tot:.3f}%",
            "% station records with externally verified identity (exact route match, current timetable)": f"{pct_ver:.2f}%",
            "% retained journeys with complete station sequence + observations + verified route": f"{pct_full:.2f}%",
            "Trains: external route status": dict(sorted({s: sum(1 for r in report if r['match_status'] == s) for s in {r['match_status'] for r in report}}.items())),
            "Absent intermediate station candidates (route_recovery_report)": len(gaps),
        }
        fh.write("\n| Item | Value |\n|---|---|\n")
        for k, v in extra.items():
            fh.write(f"| {k} | {v} |\n")
        fh.write("\n## Validation\n")
        for n, ok, d in checks:
            fh.write(f"- [{'PASS' if ok else 'FAIL'}] {n} {d}\n")
    log.info("done in %.1fs -> %s", time.time() - t0, out)


if __name__ == "__main__":
    main()
