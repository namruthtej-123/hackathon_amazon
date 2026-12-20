# WinterShield AI — Full-Stack Web Application

**Tagline:** Predict the Delay. Protect Your Connection. Travel Smarter.  
**Track:** AWS Winter Hacks 2026

WinterShield AI is a fog-aware railway connection protection platform. It combines verified Indian Railways NTES timetables, OSM track-routed GPS estimates, Open-Meteo hourly weather intelligence, and a leak-free Stacked Ensemble ML pipeline (LightGBM + LightGBM P90 + XGBoost + PyTorch Causal GRU) to answer one central question:

> **Will the passenger successfully catch their connecting train, and what should they do if the connection becomes risky?**

## Architecture & Separation
This folder (`wintershield_website/`) is completely self-contained and reads existing models (`trained_models/wintershield_fog_delay_v1/`), inference code (`code/ml_fog_delay/02_realtime_rolling_forecast.py`), and datasets (`datasets/`, `external/railpull/`) via thin adapters without modifying or duplicating them.

## Quick Start (Windows PowerShell)

### 1. Start the FastAPI Backend (Terminal 1)
```powershell
Set-Location "C:\Users\k.Namruth\Downloads\hackathon_amazon_organized\wintershield_website\backend"
.\.venv\Scripts\uvicorn.exe app.main:app --host 127.0.0.1 --port 8000 --reload
```
- Swagger API Docs: `http://127.0.0.1:8000/docs`
- Health Check: `http://127.0.0.1:8000/api/health`

### 2. Start the React Frontend (Terminal 2)
```powershell
Set-Location "C:\Users\k.Namruth\Downloads\hackathon_amazon_organized\wintershield_website\frontend"
npm run dev
```
- Open: `http://localhost:5173`

### 3. Run Automated Tests
```powershell
# Backend tests
Set-Location "C:\Users\k.Namruth\Downloads\hackathon_amazon_organized\wintershield_website\backend"
.\.venv\Scripts\pytest.exe tests -v

# Frontend tests
Set-Location "C:\Users\k.Namruth\Downloads\hackathon_amazon_organized\wintershield_website\frontend"
npx vitest run
```
