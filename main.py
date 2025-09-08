import os
import csv
import logging
from datetime import datetime, timedelta
from collections import defaultdict
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, PlainTextResponse
from pydantic import BaseModel
from typing import Dict, List, Optional

DATA_DIR = os.environ.get("DATA_DIR", os.path.join(os.path.dirname(__file__), "..", "data"))

REQUIRED_STUDENTS = ["student_id","name","class","gender"]
REQUIRED_ATTENDANCE = ["date","student_id","status"]
REQUIRED_ASSESS = ["student_id","subject","score","term"]

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("nissmart")

app = FastAPI(title="Nissmart School Analytics API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# In-memory stores
students: Dict[str, dict] = {}
attendance: List[dict] = []
assessments: List[dict] = []

def validate_schema(path: str, required: List[str]):
    with open(path, newline="") as f:
        reader = csv.DictReader(f)
        cols = reader.fieldnames or []
        missing = [c for c in required if c not in cols]
        if missing:
            raise ValueError(f"Missing columns in {os.path.basename(path)}: {missing}")
        return list(reader)

def load_data():
    global students, attendance, assessments
    try:
        students_rows = validate_schema(os.path.join(DATA_DIR, "students.csv"), REQUIRED_STUDENTS)
        attendance_rows = validate_schema(os.path.join(DATA_DIR, "attendance.csv"), REQUIRED_ATTENDANCE)
        assess_rows = validate_schema(os.path.join(DATA_DIR, "assessments.csv"), REQUIRED_ASSESS)
    except Exception as e:
        logger.exception("CSV schema validation failed")
        raise

    students = {r["student_id"]: {"student_id": r["student_id"], "name": r["name"], "class": r["class"], "gender": r["gender"]} for r in students_rows}
    attendance = []
    for r in attendance_rows:
        try:
            attendance.append({
                "date": datetime.fromisoformat(r["date"]).date(),
                "student_id": r["student_id"],
                "status": r["status"].lower()
            })
        except Exception:
            logger.warning(f"Skipping bad attendance row: {r}")
    assessments = []
    for r in assess_rows:
        try:
            assessments.append({
                "student_id": r["student_id"],
                "subject": r["subject"],
                "score": float(r["score"]),
                "term": r["term"]
            })
        except Exception:
            logger.warning(f"Skipping bad assessment row: {r}")

    logger.info(f"Loaded {len(students)} students, {len(attendance)} attendance rows, {len(assessments)} assessments.")

load_data()

def latest_term() -> Optional[str]:
    if not assessments:
        return None
    terms = sorted({a["term"] for a in assessments})
    return terms[-1] if terms else None

def class_list() -> List[str]:
    return sorted(list({s["class"] for s in students.values()}))

def attendance_rate(student_ids: List[str], start: Optional[datetime]=None, end: Optional[datetime]=None):
    filtered = [a for a in attendance if a["student_id"] in student_ids and (start is None or a["date"] >= start) and (end is None or a["date"] <= end)]
    total = len(filtered)
    present = sum(1 for a in filtered if a["status"] == "present")
    late = sum(1 for a in filtered if a["status"] == "late")
    absent = sum(1 for a in filtered if a["status"] == "absent")
    rate = (present / total * 100.0) if total > 0 else 0.0
    return {"present": present, "late": late, "absent": absent, "total": total, "attendance_rate": round(rate, 2)}

def averages_latest_term(student_ids: List[str]):
    term = latest_term()
    per_subject = defaultdict(list)
    per_student = defaultdict(list)
    for a in assessments:
        if a["term"] == term and a["student_id"] in student_ids:
            per_subject[a["subject"]].append(a["score"])
            per_student[a["student_id"]].append(a["score"])
    avg_subject = {sub: round(sum(v)/len(v), 2) for sub, v in per_subject.items() if v}
    overall = round(sum([s for arr in per_subject.values() for s in arr]) / (sum(len(arr) for arr in per_subject.values()) or 1), 2) if per_subject else 0.0
    avg_student = {sid: round(sum(v)/len(v), 2) for sid, v in per_student.items() if v}
    return term, avg_subject, overall, avg_student

def top5_students(student_ids: List[str]):
    _, _, _, avg_student = averages_latest_term(student_ids)
    ranked = sorted(avg_student.items(), key=lambda kv: kv[1], reverse=True)[:5]
    return [{"student_id": sid, "name": students.get(sid, {}).get("name", sid), "average": avg} for sid, avg in ranked]

def at_risk(student_ids: List[str]):
    # attendance over all available period
    att = attendance_rate(student_ids)
    # but we need per-student checks
    by_student_ids = student_ids
    results = []
    # build per-student attendance
    per_student_att = defaultdict(lambda: {"present":0,"late":0,"absent":0,"total":0})
    for a in attendance:
        if a["student_id"] in by_student_ids:
            per_student_att[a["student_id"]]["total"] += 1
            per_student_att[a["student_id"]][a["status"]] += 1
    # per-student averages (latest term)
    term, _, _, avg_student = averages_latest_term(by_student_ids)
    for sid in by_student_ids:
        att_total = per_student_att[sid]["total"]
        att_present = per_student_att[sid]["present"]
        rate = (att_present / att_total * 100.0) if att_total>0 else 0.0
        avg = avg_student.get(sid, 0.0)
        reasons = []
        if rate < 75.0:
            reasons.append(f"Low attendance ({rate:.1f}%)")
        if avg < 40.0:
            reasons.append(f"Low average score ({avg:.1f})")
        if reasons:
            results.append({
                "student_id": sid,
                "name": students[sid]["name"],
                "class": students[sid]["class"],
                "attendance_rate": round(rate,1),
                "average_score": round(avg,1),
                "reasons": reasons
            })
    return results

def attendance_trend(student_ids: List[str], days: int = 30):
    end_date = max(a["date"] for a in attendance) if attendance else datetime.utcnow().date()
    start_date = end_date - timedelta(days=days-1)
    # group by date
    by_date = defaultdict(list)
    for a in attendance:
        if a["student_id"] in student_ids and start_date <= a["date"] <= end_date:
            by_date[a["date"]].append(a["status"])
    trend = []
    d = start_date
    while d <= end_date:
        lst = by_date.get(d, [])
        total = len(lst)
        present = sum(1 for s in lst if s=="present")
        rate = (present/total*100.0) if total>0 else 0.0
        trend.append({"date": d.isoformat(), "attendance_rate": round(rate,2), "total": total})
        d += timedelta(days=1)
    return trend

@app.get("/classes")
def get_classes():
    return {"classes": class_list(), "latest_term": latest_term()}

@app.get("/kpi/overall")
def kpi_overall():
    ids = list(students.keys())
    att = attendance_rate(ids)
    term, avg_subject, overall_avg, _ = averages_latest_term(ids)
    return {"attendance": att, "average_subject": avg_subject, "overall_average": overall_avg, "latest_term": term, "top5": top5_students(ids)}

@app.get("/kpi/class/{class_id}")
def kpi_class(class_id: str):
    class_id = class_id.strip()
    ids = [sid for sid, s in students.items() if s["class"] == class_id]
    if not ids:
        raise HTTPException(status_code=404, detail="Class not found or has no students.")
    att = attendance_rate(ids)
    term, avg_subject, overall_avg, _ = averages_latest_term(ids)
    return {"attendance": att, "average_subject": avg_subject, "overall_average": overall_avg, "latest_term": term, "top5": top5_students(ids)}

@app.get("/at-risk")
def get_at_risk(classId: Optional[str] = Query(None, alias="classId")):
    if classId:
        ids = [sid for sid, s in students.items() if s["class"] == classId]
    else:
        ids = list(students.keys())
    return {"at_risk": at_risk(ids)}

@app.get("/attendance/trend")
def get_trend(classId: Optional[str] = Query(None, alias="classId"), days: int = 30):
    if days < 1 or days > 120:
        raise HTTPException(400, "days must be between 1 and 120")
    if classId:
        ids = [sid for sid, s in students.items() if s["class"] == classId]
    else:
        ids = list(students.keys())
    return {"trend": attendance_trend(ids, days)}

@app.get("/export/at-risk.csv")
def export_at_risk(classId: Optional[str] = Query(None, alias="classId")):
    if classId:
        ids = [sid for sid, s in students.items() if s["class"] == classId]
    else:
        ids = list(students.keys())
    rows = at_risk(ids)
    # build CSV
    header = ["student_id","name","class","attendance_rate","average_score","reasons"]
    lines = [",".join(header)]
    for r in rows:
        reasons_text = "; ".join(r["reasons"]).replace(",", ";")
        lines.append(",".join([r["student_id"], r["name"], r["class"], str(r["attendance_rate"]), str(r["average_score"]), reasons_text]))
    content = "\n".join(lines)
    return PlainTextResponse(content, media_type="text/csv")

@app.get("/health")
def health():
    return {"status":"ok","students": len(students)}

# Basic logging on startup
logger.info("Server starting...")
logger.info(f"DATA_DIR={DATA_DIR}")
