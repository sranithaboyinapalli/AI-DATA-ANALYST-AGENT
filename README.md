# AI Data Analyst Agent

An end-to-end full-stack Generative AI web application that lets users upload CSV or Excel datasets and ask business questions in plain English — without knowing Python, SQL, or Excel formulas.

Instead of letting an LLM guess or hallucinate numbers, **AI Data Analyst Agent** uses Google Gemini to translate natural-language questions into a **validated structured JSON analysis plan**, computes every calculation deterministically using **Python + Pandas**, and then asks Gemini to explain the verified results alongside interactive Recharts visualizations and downloadable PDF reports.

---

## Problem Statement

Non-technical users and analysts often spend hours writing repetitive Excel formulas, pivot tables, or SQL queries just to answer everyday questions such as:
- *"Which product generated the highest revenue?"*
- *"What is the monthly sales trend?"*
- *"Are there missing values or unusual spikes in this dataset?"*

Meanwhile, asking a standard AI chatbot directly about a spreadsheet risks hallucinated numbers or unsafe code execution. This project solves both problems by separating **AI intent planning** from **deterministic Pandas calculation**.

---

## Features

- **Dataset Upload & Inspection:** Supports `.csv`, `.xlsx`, and `.xls` up to 20 MB with automatic detection of `numeric`, `datetime`, and `categorical` columns, missing-value counts, duplicate-row counts, and a 10-row preview.
- **Natural-Language Q&A (Zero Hallucinated Numbers):** Gemini generates a structured `AnalysisPlan`, Python validates every column and type, Pandas computes the exact results, and Gemini writes a clear plain-English explanation and key findings.
- **Conversational Follow-Up Questions:** Remembers recent conversation turns per dataset (`dataset_id`) so follow-ups like *"What about its monthly performance?"* work without leaking context across datasets.
- **Automated Dataset Insights:** Immediately surfaces data-backed highlights (top performer, lowest segment, monthly peaks/shifts, and data quality status).
- **Dynamic Charts & KPIs:** Automatically picks Bar, Line, Pie, KPI cards, or tables based on result structure — and omits charts when a chart isn't useful.
- **Basic Trend Forecasting (Estimate Only):** Monthly linear-trend projection using NumPy `polyfit` with clear estimate disclaimers.
- **Analysis History (SQLite):** Saves past questions and results so users can filter, reopen, or delete records anytime.
- **PDF Report Export:** Generates a downloadable PDF summary containing dataset metadata, key insights, Q&A tables, and bar charts.

---

## Technology Stack

| Layer | Technology |
| :--- | :--- |
| **Frontend** | React 18, Vite, JavaScript (JSX), Plain CSS, Recharts, Axios, Lucide React |
| **Backend** | Python 3.14, FastAPI, Uvicorn, Pandas, NumPy, OpenPyXL, xlrd, Pydantic |
| **Generative AI** | Google Gemini API (`google-genai` SDK, `gemini-3.5-flash-lite` with structured JSON output) |
| **Database** | SQLite + SQLAlchemy ORM |
| **PDF Reports** | ReportLab |
| **Testing** | Pytest + FastAPI `TestClient` |

---

## Application Architecture

```text
React + Vite Frontend (Recharts, Axios)
        │  REST / JSON (Vite /api proxy in dev)
        ▼
FastAPI Backend (routes/ + services/)
   ├── 1. Upload & Inspect ──► file_service.py (Pandas + OpenPyXL/xlrd)
   ├── 2. AI Planning      ──► ai_service.py (Gemini structured JSON plan)
   ├── 3. Validation       ──► validate_plan_against_columns() (+ 1 repair retry)
   ├── 4. Execution        ──► data_analysis.py (Deterministic Pandas functions)
   ├── 5. Narrative        ──► ai_service.py (Gemini explanation of real numbers)
   └── 6. Persistence/PDF  ──► SQLite (models.py) & report_service.py (ReportLab)
```

---

## Folder Structure

```text
AI_DATA_ANALYST_AGENT/
├── backend/
│   ├── main.py                     # FastAPI app initialization, CORS, /api/health
│   ├── database.py                 # SQLAlchemy engine, SessionLocal, get_db()
│   ├── models.py                   # SQLite tables: Dataset, AnalysisHistory, ConversationMessage
│   ├── schemas.py                  # Pydantic request/response and AnalysisPlan schemas
│   ├── requirements.txt            # Python package dependencies
│   ├── .env.example                # Backend environment template
│   ├── routes/
│   │   ├── dataset_routes.py       # Upload, list, detail, delete, insights, PDF report
│   │   ├── analysis_routes.py      # /api/analysis/ask and /api/analysis/forecast
│   │   └── history_routes.py       # List and delete saved analysis history
│   ├── services/
│   │   ├── file_service.py         # Upload validation, safe UUID storage, column profiling
│   │   ├── data_analysis.py        # Pandas operations, insights, linear forecasting
│   │   ├── ai_service.py           # Official google-genai planning & explanation
│   │   ├── chart_service.py        # Recharts payload formatting
│   │   └── report_service.py       # ReportLab PDF generation
│   ├── tests/                      # Automated pytest suite
│   └── uploads/                    # Uploaded dataset storage
├── frontend/
│   ├── index.html
│   ├── package.json
│   ├── vite.config.js
│   ├── vercel.json                 # Vercel SPA routing config
│   ├── .env.example                # Frontend environment template
│   └── src/
│       ├── main.jsx
│       ├── App.jsx
│       ├── components/             # Sidebar, Header, FileUpload, DatasetPreview, Charts, Chat
│       ├── pages/                  # Dashboard, Analysis, History, Settings
│       ├── services/api.js         # Axios API client
│       └── styles/                 # global.css, dashboard.css, analysis.css
├── sample_data/
│   ├── ecommerce_sales.csv         # Clean 28-row e-commerce sample dataset
│   └── ecommerce_sales_dirty.xlsx  # 31-row Excel file with missing values, duplicate & outlier
├── render.yaml                     # Render backend deployment blueprint
├── PROJECT_EXPLANATION.md          # Beginner-friendly deep dive for interview prep
└── README.md
```

---

## Installation & Local Setup

### 1. Prerequisites
- Python 3.10+ (tested on Python 3.14)
- Node.js 18+ and npm
- A Google Gemini API key from [Google AI Studio](https://aistudio.google.com/)

### 2. Backend Setup

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
```

Edit `backend/.env` and set your Gemini API key:

```env
GEMINI_API_KEY=your_actual_gemini_api_key
GEMINI_MODEL=gemini-3.5-flash-lite
MAX_UPLOAD_MB=20
DATABASE_URL=sqlite:///./app.db
CORS_ORIGINS=http://localhost:5173,http://127.0.0.1:5173
```

Start the FastAPI backend:

```powershell
uvicorn main:app --reload
```

The API will run at `http://127.0.0.1:8000` (interactive Swagger docs at `http://127.0.0.1:8000/docs`).

### 3. Frontend Setup

Open a second terminal:

```powershell
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173` in your browser.

---

## Environment Variables

### Backend (`backend/.env`)
| Variable | Description | Default |
| :--- | :--- | :--- |
| `GEMINI_API_KEY` | Google Gemini API key (kept strictly server-side) | Required for Q&A |
| `GEMINI_MODEL` | Gemini model ID | `gemini-3.5-flash-lite` |
| `MAX_UPLOAD_MB` | Maximum upload size in MB | `20` |
| `DATABASE_URL` | SQLAlchemy connection string | `sqlite:///./app.db` |
| `CORS_ORIGINS` | Comma-separated allowed frontend origins | `http://localhost:5173,http://127.0.0.1:5173` |

### Frontend (`frontend/.env`)
| Variable | Description | Default |
| :--- | :--- | :--- |
| `VITE_API_BASE_URL` | Backend base URL in production (leave empty in dev to use Vite proxy) | `""` |

---

## API Endpoints

| Method | Endpoint | Purpose |
| :--- | :--- | :--- |
| `GET` | `/api/health` | Backend & Gemini configuration status |
| `POST` | `/api/datasets/upload` | Upload CSV/Excel file and return profile + 10-row preview |
| `GET` | `/api/datasets` | List all uploaded datasets |
| `GET` | `/api/datasets/{dataset_id}` | Get dataset summary, column types, and preview |
| `DELETE` | `/api/datasets/{dataset_id}` | Delete dataset, stored file, and associated history |
| `GET` | `/api/datasets/{dataset_id}/insights` | Get automated Pandas-calculated insights |
| `GET` | `/api/datasets/{dataset_id}/report` | Download PDF analysis report |
| `POST` | `/api/analysis/ask` | Ask a natural-language question (or follow-up) |
| `POST` | `/api/analysis/forecast` | Generate a monthly linear-trend estimate |
| `GET` | `/api/history` | List saved analysis records (optional `?dataset_id=`) |
| `DELETE` | `/api/history/{history_id}` | Delete a single analysis history record |

---

## Sample Questions to Test

Upload `sample_data/ecommerce_sales.csv` and try:
1. *"Which product generated the highest revenue?"*
2. *"What about its monthly performance?"* *(follow-up test)*
3. *"Show me the top five products by sales."*
4. *"Which region has the lowest sales?"*
5. *"What is the monthly sales trend?"*
6. *"What is the average order value?"*

Upload `sample_data/ecommerce_sales_dirty.xlsx` and try:
1. *"Find missing values in the dataset."*
2. *"Are there any duplicate rows?"*
3. *"Are there any unusual changes or spikes in sales?"*

---

## Running Automated Tests

```powershell
backend\.venv\Scripts\python.exe -m pytest backend\tests -v
```

---

## Screenshots

*(Add screenshots after launching locally with your Gemini API key configured:)*
- **Dashboard & Upload:** `docs/screenshots/dashboard.png`
- **AI Analysis Workspace & Charts:** `docs/screenshots/analysis.png`
- **Forecasting & History:** `docs/screenshots/forecast.png`

---

## Deployment Guide (Vercel + Render)

### 1. Deploy Backend on Render
1. Push this repository to GitHub.
2. In Render, create a new **Blueprint** or **Web Service** pointing to `backend/` (using `render.yaml`).
3. Set environment variables in Render Dashboard:
   - `GEMINI_API_KEY`: your real Gemini API key
   - `CORS_ORIGINS`: your Vercel frontend URL (e.g., `https://your-app.vercel.app`)

> **Important Note on Production Persistence (SQLite vs. Ephemeral Disk):**
> Free/ephemeral containers on platforms like Render wipe local files (`app.db` and `backend/uploads/`) whenever the service restarts or redeploys. For production persistence:
> - **Option A (SQLite + Persistent Disk):** Attach a Render Persistent Disk (e.g. mounted at `/var/data`) and set `DATABASE_URL=sqlite:////var/data/app.db` (and store uploads on that mounted disk), **OR**
> - **Option B (Recommended for scale):** Set `DATABASE_URL` to a managed PostgreSQL database and move uploaded files to cloud object storage (S3 / Cloudflare R2).

### 2. Deploy Frontend on Vercel
1. Import the repository in Vercel and set **Root Directory** to `frontend`.
2. Add environment variable `VITE_API_BASE_URL=https://your-render-backend.onrender.com`.
3. Deploy — `frontend/vercel.json` handles client-side routing rewrites cleanly.

---

## Known Limitations

- Forecasting uses simple ordinary least-squares monthly linear regression (`np.polyfit`), which captures overall linear direction only and does not model seasonality.
- Supported operations cover single-table aggregations, grouping, sorting, filtering, date trends, missing values, duplicates, and basic Z-score/IQR outlier detection (multi-table joins are not included).
- Very large datasets (> 20 MB) are rejected to keep single-node Pandas execution fast.

## Future Improvements

- Multi-file dataset joins and custom computed columns.
- Interactive chart export (PNG/SVG) embedded directly alongside PDF reports.
- Optional user authentication and cloud object storage (S3) for multi-user deployments.
