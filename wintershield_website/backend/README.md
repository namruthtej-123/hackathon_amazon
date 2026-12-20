# WinterShield AI — Backend (FastAPI)

## Setup (Windows PowerShell)
```powershell
Set-Location "C:\Users\k.Namruth\Downloads\hackathon_amazon_organized\wintershield_website\backend"
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

## Build Derived Indexes (one-time, read-only over parent datasets)
```powershell
.\.venv\Scripts\python.exe ..\scripts\build_derived_data.py
```

## Run Backend Server
```powershell
.\.venv\Scripts\uvicorn.exe app.main:app --host 127.0.0.1 --port 8000 --reload
```
- Health: `http://127.0.0.1:8000/api/health`
- Swagger Docs: `http://127.0.0.1:8000/docs`

## Run Automated Tests
```powershell
.\.venv\Scripts\pytest.exe tests -v
```
