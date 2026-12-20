# WinterShield AI — Full-Stack Web Application

This directory contains the self-contained **WinterShield AI** web application (FastAPI backend + React/Vite frontend + Docker configuration + documentation), isolated from the offline ML training pipelines in [`../code/`](../code/README.md).

## Documentation Index

- **[Backend & REST API Guide](backend/README.md)** — FastAPI services, ML adapter, automatic journey discovery, OCR, SQLite, and complete endpoint reference.
- **[Frontend Architecture Guide](frontend/README.md)** — React 18 components, 4.5s intro animation, 22 Indian languages (`i18next`), Light/Dark themes, and UI tests.
- **[API Contract](docs/API_CONTRACT.md)** — Request/response JSON schemas and provenance enum definitions.
- **[Design System](docs/DESIGN.md)** — Passenger-first palette, typography, accessibility, and responsive guidelines.
- **[AWS Deployment Guide](docs/AWS_DEPLOYMENT.md)** — Economical AWS hosting architecture, CPU-only Dockerfiles, and runtime separation.

---

## Frontend-to-Backend Communication Flow

```mermaid
sequenceDiagram
    participant P as Passenger (React SPA)
    participant API as FastAPI Backend (:8000)
    participant DB as Derived Index & SQLite
    participant WX as Open-Meteo API
    participant ML as WinterShield v1 Bundle

    P->>API: POST /api/journeys/discover (From, To, Date)
    API->>DB: Resolve stations, filter operating days, search 1-transfer hubs
    API-->>P: Ranked direct & connecting itineraries + Transfer Buffers

    P->>API: POST /api/journeys/assess (Selected Train A + Train B)
    API->>DB: Load station sequence & OSM track geometry
    API->>WX: Batch-fetch 20-min corridor hourly forecast (cached in SQLite)
    API->>ML: Sequential delay forecast (Train A & Train B independently)
    API-->>P: Connection verdict (SAFE/TIGHT/HIGH_RISK/MISSED), timelines, weather, map data
```

## Ticket Upload to Connection Assessment Workflow

```mermaid
flowchart LR
    U["Passenger uploads<br/>IRCTC PDF or Photo"] --> VAL["Validate MIME, size (≤10 MB)<br/>Temp file only"]
    VAL --> OCR["PyMuPDF native text<br/>or Tesseract OCR"]
    OCR --> PARSE["Extract train #, stations, date<br/>Mask PNR · Strip PII · Delete file"]
    PARSE --> REV["Editable Verification Screen<br/>(Passenger reviews & confirms)"]
    REV --> CONF["POST /api/tickets/confirm<br/>Validate against timetable"]
    CONF --> ASSESS["POST /api/journeys/assess<br/>Full ML + Fog Connection Verdict"]
```

---

## Quick Start

### Local Development (PowerShell)

**Terminal 1 — Backend (`http://localhost:8000`):**
```powershell
cd wintershield_website\backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

**Terminal 2 — Frontend (`http://localhost:4173`):**
```powershell
cd wintershield_website\frontend
npm run build
npm run preview -- --host 127.0.0.1 --port 4173
```

### Containerized Execution (Docker Compose)

```bash
cd wintershield_website
docker compose up --build
```
- Backend Swagger UI: `http://localhost:8000/docs`
- Frontend SPA: `http://localhost:8080`
