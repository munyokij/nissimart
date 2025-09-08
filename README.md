# Nissmart School Analytics Dashboard

Timebox target: 6–8 hours

Builds a small analytics dashboard that ingests CSVs, computes KPIs, and visualizes insights for a head teacher.

## Tech Stack
- **Backend**: FastAPI (Python) + Uvicorn
- **Frontend**: Single-page React (via CDN) + Chart.js
- **Data**: CSVs loaded in-memory on startup

## Features
- Load & validate **students.csv**, **attendance.csv**, **assessments.csv** (basic schema validation)
- KPIs (overall and by class):
  - Attendance rate = present / total (late counted in denominator only)
  - Average score per subject + overall average (latest term only)
  - Top 5 students by overall average
  - At-risk flag: attendance < 75% OR average < 40%
- Visual dashboard:
  - KPI cards
  - Class selector (Form 1–4)
  - Attendance trend (last 30 days)
  - Average score by subject (bar)
  - Table of at-risk students with reasons
- API Endpoints:
  - `GET /kpi/overall`
  - `GET /kpi/class/{classId}`
  - `GET /at-risk?classId=...`
  - `GET /attendance/trend?classId=...&days=30`
  - `GET /export/at-risk.csv`
- Security & Hygiene:
  - `.env.example` for `DATA_DIR`, `PORT`
  - Basic query validation
  - Logs (server start, CSV load counts)

## Stretch implemented
- Export CSV of at-risk list.

> Note: A predictive heuristic can be added in `/backend/main.py` if desired.

## Getting Started

### 1) Backend
```bash
cd backend
python -m venv .venv && source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r requirements.txt
# Optional: edit .env.example and export DATA_DIR, PORT
./run.sh  # or: uvicorn main:app --host 0.0.0.0 --port 8000
```

### 2) Frontend
Open **frontend/index.html** in a browser. It expects the API at `http://localhost:8000`.

If opening directly from the file system blocks fetch due to CORS/file origin, start a tiny static server:

```bash
# From the frontend folder:
python -m http.server 5173
# Open http://localhost:5173/
```

### 3) Data
Sample CSVs are in `/data`. Replace with your own as needed.
- `students.csv`: student_id,name,class,gender
- `attendance.csv`: date,student_id,status (present|absent|late)
- `assessments.csv`: student_id,subject,score,term

### KPI Definitions & Assumptions
- **Attendance rate**: present / total, where `total` includes present + late + absent. “late” **does not** count in the numerator.
- **Latest term only** for averages; determined by max lexical order among `term` values (e.g., Term 2 > Term 1).
- **At-risk**: student with attendance < 75% OR average score < 40% (latest term).
- Trend covers the **last 30 days** based on data max date.

### Improvements with More Time
- Proper build React app (Vite/CRA), unit tests, and typed models.
- Persistent database; incremental CSV ingestion with validation UI.
- Authentication/authorization + role-based scope (Head vs Class Teacher).
- Add heuristic “predict risk next term” based on thresholds of attendance & scores.
- Better error toasts and empty state visuals.
- Dockerization for one-command run.

## Screenshots / Demo
Add screenshots here or record a 2–3 minute Loom showing the dashboard.

## API Quick Test
```bash
curl http://localhost:8000/health
curl http://localhost:8000/kpi/overall
curl http://localhost:8000/kpi/class/Form%201
curl "http://localhost:8000/at-risk?classId=Form%201"
curl "http://localhost:8000/attendance/trend?classId=Form%201&days=30"
```

## License
MIT
