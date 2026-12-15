from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel
import sqlite3
import json
from typing import Optional

app = FastAPI(title="APSCE NBA/NAAC OBE & CIA Portal")
DB_PATH = "obe_portal.db"

def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db()
    cur = conn.cursor()

    # Existing Tab 01 table (kept intact for backward compatibility)
    cur.execute("""
        CREATE TABLE IF NOT EXISTS obe_records (
            usn TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            ia1_q1 REAL DEFAULT 0,
            ia1_q3 REAL DEFAULT 0,
            ia1_q5 REAL DEFAULT 0,
            ia2_q5 REAL DEFAULT 0,
            ia2_q1 REAL DEFAULT 0,
            ia2_q3 REAL DEFAULT 0,
            assign_m REAL DEFAULT 0,
            see_m REAL DEFAULT 0
        )
    """)

    # New Table: Department Subjects & Handling Faculty (Year & Semester-wise)
    cur.execute("""
        CREATE TABLE IF NOT EXISTS subjects_master (
            subject_code TEXT PRIMARY KEY,
            subject_name TEXT NOT NULL,
            semester TEXT NOT NULL,
            academic_year TEXT NOT NULL,
            faculty_name TEXT NOT NULL
        )
    """)

    # New Table: Student Master Directory (Year & Semester-wise)
    cur.execute("""
        CREATE TABLE IF NOT EXISTS students_master (
            usn TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            semester TEXT NOT NULL,
            academic_year TEXT NOT NULL,
            section TEXT DEFAULT 'A'
        )
    """)

    # New Table: Subject-wise Sub-Question (a, b, c) Marks Store
    cur.execute("""
        CREATE TABLE IF NOT EXISTS subject_submarks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            subject_code TEXT NOT NULL,
            usn TEXT NOT NULL,
            sub_json TEXT NOT NULL,
            ia1_co1 REAL DEFAULT 0,
            ia1_co2 REAL DEFAULT 0,
            ia1_co3 REAL DEFAULT 0,
            ia2_co3 REAL DEFAULT 0,
            ia2_co4 REAL DEFAULT 0,
            ia2_co5 REAL DEFAULT 0,
            assign_m REAL DEFAULT 0,
            see_m REAL DEFAULT 0,
            UNIQUE(subject_code, usn)
        )
    """)

    # Seed default VTU 2025 3rd Sem ISE subjects if empty
    cur.execute("SELECT COUNT(*) FROM subjects_master")
    if cur.fetchone()[0] == 0:
        default_subjects = [
            ("1BCS303", "Digital Design and Computer Organization", "III", "2026-27", "Prof. Faculty Mentor (Dept. of ISE)"),
            ("1BCS301", "Mathematics for Computer Science", "III", "2026-27", "Dr. K. Ramesh (Dept. of Mathematics)"),
            ("1BCS302", "Operating Systems", "III", "2026-27", "Prof. S. Kavitha (Dept. of ISE)"),
            ("1BCS304", "Data Structures and Applications", "III", "2026-27", "Prof. M. Anand (Dept. of ISE)"),
            ("1BCS306A", "Object Oriented Programming with Java", "III", "2026-27", "Prof. R. Naveen (Dept. of ISE)")
        ]
        cur.executemany("INSERT INTO subjects_master VALUES (?, ?, ?, ?, ?)", default_subjects)

    # Seed default 3rd Sem ISE students if empty
    cur.execute("SELECT COUNT(*) FROM students_master")
    if cur.fetchone()[0] == 0:
        default_students = [
            ("1AP25IS001", "Abhishek", "III", "2026-27", "A"),
            ("1AP25IS016", "Preetham M P", "III", "2026-27", "A"),
            ("1AP25IS017", "Preetham P", "III", "2026-27", "A"),
            ("1AP25IS027", "Vismay", "III", "2026-27", "A"),
            ("1AP25IS042", "Sneha Hegde", "III", "2026-27", "A")
        ]
        cur.executemany("INSERT INTO students_master VALUES (?, ?, ?, ?, ?)", default_students)

    # Seed sample obe_records if empty
    cur.execute("SELECT COUNT(*) FROM obe_records")
    if cur.fetchone()[0] == 0:
        sample_obe = [
            ("1AP25IS001", "Abhishek", 16, 15, 8, 8, 16, 17, 22, 38),
            ("1AP25IS016", "Preetham M P", 14, 14, 7, 8, 15, 16, 21, 35),
            ("1AP25IS017", "Preetham P", 17, 16, 8, 9, 17, 18, 23, 41),
            ("1AP25IS027", "Vismay", 18, 17, 9, 9, 18, 18, 24, 43),
            ("1AP25IS042", "Sneha Hegde", 10, 11, 4, 5, 11, 10, 14, 22)
        ]
        cur.executemany("INSERT INTO obe_records VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", sample_obe)

    # Ensure default submarks exist for 1BCS303 so Tab 01 and Tab 04 match out of the box
    cur.execute("SELECT COUNT(*) FROM subject_submarks WHERE subject_code='1BCS303'")
    if cur.fetchone()[0] == 0:
        cur.execute("SELECT * FROM obe_records")
        for r in cur.fetchall():
            # Split CO totals cleanly into a, b, c sub-questions
            q1a = round(r["ia1_q1"] * 0.35, 1)
            q1b = round(r["ia1_q1"] * 0.30, 1)
            q1c = round(r["ia1_q1"] - q1a - q1b, 1)
            q3a = round(r["ia1_q3"] * 0.35, 1)
            q3b = round(r["ia1_q3"] * 0.30, 1)
            q3c = round(r["ia1_q3"] - q3a - q3b, 1)
            q5a = round(r["ia1_q5"] * 0.5, 1)
            q5b = round(r["ia1_q5"] - q5a, 1)

            i2_q5a = round(r["ia2_q5"] * 0.5, 1)
            i2_q5b = round(r["ia2_q5"] - i2_q5a, 1)
            i2_q1a = round(r["ia2_q1"] * 0.35, 1)
            i2_q1b = round(r["ia2_q1"] * 0.30, 1)
            i2_q1c = round(r["ia2_q1"] - i2_q1a - i2_q1b, 1)
            i2_q3a = round(r["ia2_q3"] * 0.35, 1)
            i2_q3b = round(r["ia2_q3"] * 0.30, 1)
            i2_q3c = round(r["ia2_q3"] - i2_q3a - i2_q3b, 1)

            sub_dict = {
                "ia1_1a": q1a, "ia1_1b": q1b, "ia1_1c": q1c,
                "ia1_3a": q3a, "ia1_3b": q3b, "ia1_3c": q3c,
                "ia1_5a": q5a, "ia1_5b": q5b,
                "ia2_5a": i2_q5a, "ia2_5b": i2_q5b,
                "ia2_1a": i2_q1a, "ia2_1b": i2_q1b, "ia2_1c": i2_q1c,
                "ia2_3a": i2_q3a, "ia2_3b": i2_q3b, "ia2_3c": i2_q3c
            }
            cur.execute("""
                INSERT OR REPLACE INTO subject_submarks
                (subject_code, usn, sub_json, ia1_co1, ia1_co2, ia1_co3, ia2_co3, ia2_co4, ia2_co5, assign_m, see_m)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                "1BCS303", r["usn"], json.dumps(sub_dict),
                r["ia1_q1"], r["ia1_q3"], r["ia1_q5"],
                r["ia2_q5"], r["ia2_q1"], r["ia2_q3"],
                r["assign_m"], r["see_m"]
            ))

    conn.commit()
    conn.close()

init_db()

class OBERecord(BaseModel):
    usn: str
    name: str
    ia1_q1: float
    ia1_q3: float
    ia1_q5: float
    ia2_q5: float
    ia2_q1: float
    ia2_q3: float
    assign_m: float
    see_m: float

class SubjectItem(BaseModel):
    subject_code: str
    subject_name: str
    semester: str
    academic_year: str
    faculty_name: str

class StudentItem(BaseModel):
    usn: str
    name: str
    semester: str
    academic_year: str
    section: str = "A"

class SubMarksPayload(BaseModel):
    subject_code: str
    usn: str
    sub_json: dict
    ia1_co1: float
    ia1_co2: float
    ia1_co3: float
    ia2_co3: float
    ia2_co4: float
    ia2_co5: float
    assign_m: float
    see_m: float

@app.get("/")
def serve_home():
    return FileResponse("aps_obe_portal.html")

# --- Legacy / Subject-filtered OBE Records Endpoint ---
@app.get("/api/obe-records")
def get_obe_records(subject_code: Optional[str] = None):
    conn = get_db()
    cur = conn.cursor()
    if subject_code:
        cur.execute("""
            SELECT s.usn, st.name, s.ia1_co1 AS ia1_q1, s.ia1_co2 AS ia1_q3, s.ia1_co3 AS ia1_q5,
                   s.ia2_co3 AS ia2_q5, s.ia2_co4 AS ia2_q1, s.ia2_co5 AS ia2_q3,
                   s.assign_m, s.see_m, s.sub_json
            FROM subject_submarks s
            JOIN students_master st ON s.usn = st.usn
            WHERE s.subject_code = ?
            ORDER BY s.usn
        """, (subject_code,))
        rows = [dict(r) for r in cur.fetchall()]
        conn.close()
        return {"records": rows}
    cur.execute("SELECT * FROM obe_records ORDER BY usn")
    rows = [dict(r) for r in cur.fetchall()]
    conn.close()
    return {"records": rows}

@app.post("/api/obe-records")
def upsert_obe_record(item: OBERecord):
    conn = get_db()
    cur = conn.cursor()
    cur.execute("""
        INSERT INTO obe_records (usn, name, ia1_q1, ia1_q3, ia1_q5, ia2_q5, ia2_q1, ia2_q3, assign_m, see_m)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(usn) DO UPDATE SET
            name=excluded.name, ia1_q1=excluded.ia1_q1, ia1_q3=excluded.ia1_q3, ia1_q5=excluded.ia1_q5,
            ia2_q5=excluded.ia2_q5, ia2_q1=excluded.ia2_q1, ia2_q3=excluded.ia2_q3,
            assign_m=excluded.assign_m, see_m=excluded.see_m
    """, (item.usn, item.name, item.ia1_q1, item.ia1_q3, item.ia1_q5, item.ia2_q5, item.ia2_q1, item.ia2_q3, item.assign_m, item.see_m))
    conn.commit()
    conn.close()
    return {"status": "ok"}

@app.delete("/api/obe-records/{usn}")
def delete_obe_record(usn: str):
    conn = get_db()
    cur = conn.cursor()
    cur.execute("DELETE FROM obe_records WHERE usn = ?", (usn,))
    conn.commit()
    conn.close()
    return {"status": "deleted"}

# --- Subjects & Faculty Endpoints ---
@app.get("/api/subjects")
def list_subjects():
    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT * FROM subjects_master ORDER BY semester, subject_code")
    rows = [dict(r) for r in cur.fetchall()]
    conn.close()
    return {"subjects": rows}

@app.post("/api/subjects")
def save_subject(item: SubjectItem):
    conn = get_db()
    cur = conn.cursor()
    cur.execute("""
        INSERT INTO subjects_master (subject_code, subject_name, semester, academic_year, faculty_name)
        VALUES (?, ?, ?, ?, ?)
        ON CONFLICT(subject_code) DO UPDATE SET
            subject_name=excluded.subject_name, semester=excluded.semester,
            academic_year=excluded.academic_year, faculty_name=excluded.faculty_name
    """, (item.subject_code.strip().upper(), item.subject_name.strip(), item.semester, item.academic_year, item.faculty_name.strip()))
    conn.commit()
    conn.close()
    return {"status": "ok"}

@app.delete("/api/subjects/{code}")
def delete_subject(code: str):
    conn = get_db()
    cur = conn.cursor()
    cur.execute("DELETE FROM subjects_master WHERE subject_code = ?", (code,))
    conn.commit()
    conn.close()
    return {"status": "deleted"}

# --- Students Master Endpoints ---
@app.get("/api/students")
def list_students():
    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT * FROM students_master ORDER BY academic_year DESC, semester, usn")
    rows = [dict(r) for r in cur.fetchall()]
    conn.close()
    return {"students": rows}

@app.post("/api/students")
def save_student(item: StudentItem):
    conn = get_db()
    cur = conn.cursor()
    cur.execute("""
        INSERT INTO students_master (usn, name, semester, academic_year, section)
        VALUES (?, ?, ?, ?, ?)
        ON CONFLICT(usn) DO UPDATE SET
            name=excluded.name, semester=excluded.semester,
            academic_year=excluded.academic_year, section=excluded.section
    """, (item.usn.strip().upper(), item.name.strip(), item.semester, item.academic_year, item.section.strip().upper()))
    conn.commit()
    conn.close()
    return {"status": "ok"}

@app.delete("/api/students/{usn}")
def delete_student(usn: str):
    conn = get_db()
    cur = conn.cursor()
    cur.execute("DELETE FROM students_master WHERE usn = ?", (usn,))
    conn.commit()
    conn.close()
    return {"status": "deleted"}

# --- Subject Sub-Question (a, b, c) Marks Endpoints ---
@app.get("/api/submarks/{subject_code}")
def get_subject_submarks(subject_code: str):
    conn = get_db()
    cur = conn.cursor()
    cur.execute("""
        SELECT st.usn, st.name, st.semester, st.academic_year,
               sm.sub_json, sm.ia1_co1, sm.ia1_co2, sm.ia1_co3,
               sm.ia2_co3, sm.ia2_co4, sm.ia2_co5, sm.assign_m, sm.see_m
        FROM students_master st
        LEFT JOIN subject_submarks sm
          ON st.usn = sm.usn AND sm.subject_code = ?
        ORDER BY st.usn
    """, (subject_code,))
    rows = []
    for r in cur.fetchall():
        d = dict(r)
        d["sub_json"] = json.loads(d["sub_json"]) if d["sub_json"] else {}
        rows.append(d)
    conn.close()
    return {"rows": rows}

@app.post("/api/submarks")
def save_subject_submarks(item: SubMarksPayload):
    conn = get_db()
    cur = conn.cursor()
    cur.execute("""
        INSERT INTO subject_submarks
        (subject_code, usn, sub_json, ia1_co1, ia1_co2, ia1_co3, ia2_co3, ia2_co4, ia2_co5, assign_m, see_m)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(subject_code, usn) DO UPDATE SET
            sub_json=excluded.sub_json,
            ia1_co1=excluded.ia1_co1, ia1_co2=excluded.ia1_co2, ia1_co3=excluded.ia1_co3,
            ia2_co3=excluded.ia2_co3, ia2_co4=excluded.ia2_co4, ia2_co5=excluded.ia2_co5,
            assign_m=excluded.assign_m, see_m=excluded.see_m
    """, (
        item.subject_code, item.usn, json.dumps(item.sub_json),
        item.ia1_co1, item.ia1_co2, item.ia1_co3,
        item.ia2_co3, item.ia2_co4, item.ia2_co5,
        item.assign_m, item.see_m
    ))
    conn.commit()
    conn.close()
    return {"status": "ok"}
