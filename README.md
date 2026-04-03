# Digital Image Tampering Detection (AI)

AI-style image forensics demo to **flag likely tampering** using **Error Level Analysis (ELA)** and simple features.

Includes:
- **Streamlit frontend** (upload + history)
- **SQLite database** for scan history
- **CLI** (batch/run from terminal)
- **FastAPI backend** (optional API)

## Run the “website” (Streamlit) in VS Code

### 1) Open folder in VS Code
Open: `C:\Users\DELL\digital-image-tampering-detection-ai`

### 2) Create and activate venv

```powershell
cd "C:\Users\DELL\digital-image-tampering-detection-ai"
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

### 3) Install dependencies + install the package

```powershell
pip install -r requirements.txt
pip install -e .
```

### 4) Start the website

```powershell
streamlit run streamlit_app.py
```

Streamlit will open a browser tab. If it doesn’t, it prints a local URL like `http://localhost:8501`.

## CLI (optional)

```powershell
python -m tamperdetect.cli --image "C:\Users\DELL\Downloads\PHOTO.jpg" --out_dir outputs --db data\tamperdetect.sqlite3
```

## API (optional)

```powershell
uvicorn tamperdetect.api:app --host 127.0.0.1 --port 8000
```

