"""Targeted, polite NTES schedule fetch using RailPull's own crawler code.

Skips RailPull's ~12k-number discovery sweep and fetches only the train numbers
present in our dataset (blank-name trains first). Same 1.2 s pause, backoff,
resume-on-disk and hard-stop behaviour as ntes/crawl.py.
Output: external/railpull/data/raw/schedules/<train>.json
"""
import functools, json, sys
from pathlib import Path
import duckdb

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "external" / "railpull" / "ntes"))
import crawl  # RailPull ntes/crawl.py
from ntes import NTESClient

SRC = ROOT / "datasets" / "processed" / "indian_railways_fog_normal.parquet"
nums = duckdb.sql(f"""SELECT train_number::VARCHAR n, bool_or(train_name='') blank
    FROM read_parquet('{SRC.as_posix()}') GROUP BY 1 ORDER BY blank DESC, n""").fetchall()
order = [n for n, _ in nums]
crawl.SCHED.mkdir(parents=True, exist_ok=True)
client = NTESClient()
client.session.request = functools.partial(client.session.request, timeout=(10, 30))
# fetch_schedules sorts numbers; feed blank-name trains as a first batch
blank = [n for n, b in nums if b]
crawl.fetch_schedules(client, blank)
crawl.fetch_schedules(client, order)
