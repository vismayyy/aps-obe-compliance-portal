import sqlite3
import random
import re
from datetime import datetime
from typing import List, Optional
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel

app = FastAPI(title="APS College of Engineering - OBE & Compliance Portal")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

DB_FILE = "aps_obe_bcs302.db"


def get_db():
    conn = sqlite3.connect(DB_FILE)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_db()
    cur = conn.cursor()

    cur.execute("""
        CREATE TABLE IF NOT EXISTS students (
            usn TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            semester TEXT DEFAULT '3rd Sem ISE',
            co1 REAL DEFAULT 0,
            co2 REAL DEFAULT 0,
            co3 REAL DEFAULT 0,
            co4 REAL DEFAULT 0,
            co5 REAL DEFAULT 0,
            updated_at TEXT
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS submissions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            usn TEXT NOT NULL,
            student_name TEXT NOT NULL,
            experiment_title TEXT NOT NULL,
            content TEXT NOT NULL,
            plagiarism_score REAL,
            ai_score REAL,
            matched_usn TEXT,
            submitted_at TEXT
        )
    """)

    cur.execute("SELECT COUNT(*) as cnt FROM students")
    if cur.fetchone()["cnt"] == 0:
        sample_students = [
            ("1AP25IS001", "Abhishek", "3rd Sem ISE", 84, 78, 90, 72, 88),
            ("1AP25IS016", "Preetham M P", "3rd Sem ISE", 76, 82, 85, 79, 81),
            ("1AP25IS017", "Preetham P", "3rd Sem ISE", 88, 84, 79, 86, 90),
            ("1AP25IS027", "Vismay", "3rd Sem ISE", 91, 89, 94, 86, 92),
            ("1AP25IS042", "Sneha Hegde", "3rd Sem ISE", 55, 62, 59, 71, 64),
        ]
        now = datetime.now().strftime("%Y-%m-%d %H:%M")
        cur.executemany(
            """INSERT INTO students (usn, name, semester, co1, co2, co3, co4, co5, updated_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            [(*s, now) for s in sample_students],
        )

    cur.execute("SELECT COUNT(*) as cnt FROM submissions")
    if cur.fetchone()["cnt"] == 0:
        sample_subs = [
            (
                "1AP25IS001",
                "Aarav Sharma",
                "Exp 3: 4-Bit Ripple Carry Adder & ALU Design",
                "A full adder adds three single-bit binary numbers A, B, and Cin to produce Sum and Carry out. Cascading four full adders creates a 4-bit ripple carry adder where the carry output of each stage propagates to the next stage.",
                0.0,
                14.0,
                "None",
                datetime.now().strftime("%Y-%m-%d %H:%M"),
            ),
            (
                "1AP25IS027",
                "Rohan Kulkarni",
                "Exp 4: Cache Memory Mapping Techniques",
                "Direct mapping maps each block of main memory into only one possible cache line using modulo arithmetic. Set associative mapping compromises between direct and fully associative mapping by dividing cache into sets.",
                0.0,
                18.5,
                "None",
                datetime.now().strftime("%Y-%m-%d %H:%M"),
            ),
        ]
        cur.executemany(
            """INSERT INTO submissions (usn, student_name, experiment_title, content, plagiarism_score, ai_score, matched_usn, submitted_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            sample_subs,
        )

    conn.commit()
    conn.close()


init_db()


class StudentIn(BaseModel):
    usn: str
    name: str
    semester: str = "3rd Sem ISE"
    co1: float
    co2: float
    co3: float
    co4: float
    co5: float


class QuestionRequest(BaseModel):
    cos: List[str]
    bloom_levels: List[str]
    num_questions: int = 5
    marks_per_question: int = 10
    syllabus_notes: Optional[str] = ""


class SubmissionIn(BaseModel):
    usn: str
    student_name: str
    experiment_title: str
    content: str


@app.get("/")
def serve_frontend():
    return FileResponse("aps_obe_portal.html")


@app.get("/api/students")
def list_students(threshold: float = 60.0):
    conn = get_db()
    rows = conn.execute("SELECT * FROM students ORDER BY usn ASC").fetchall()
    conn.close()

    result = []
    co_pass_counts = {"co1": 0, "co2": 0, "co3": 0, "co4": 0, "co5": 0}
    full_pass_count = 0

    for r in rows:
        s = dict(r)
        pending = []
        for co in ["co1", "co2", "co3", "co4", "co5"]:
            if s[co] >= threshold:
                co_pass_counts[co] += 1
            else:
                pending.append(co.upper())

        all_completed = len(pending) == 0
        if all_completed:
            full_pass_count += 1

        s["all_co_completed"] = all_completed
        s["pending_cos"] = pending
        s["average"] = round((s["co1"] + s["co2"] + s["co3"] + s["co4"] + s["co5"]) / 5, 2)
        result.append(s)

    total = len(result)
    co_attainment_pct = {
        k.upper(): round((v / total) * 100, 1) if total > 0 else 0
        for k, v in co_pass_counts.items()
    }

    return {
        "college": "APS College of Engineering",
        "course": "1BCS303 - Digital Design and Computer Organization",
        "threshold": threshold,
        "total_students": total,
        "full_co_completed_count": full_pass_count,
        "co_attainment_pct": co_attainment_pct,
        "students": result,
    }


@app.post("/api/students")
def upsert_student(student: StudentIn):
    usn_clean = student.usn.strip().upper()
    if not usn_clean or not student.name.strip():
        raise HTTPException(status_code=400, detail="USN and Student Name are required.")

    for val in [student.co1, student.co2, student.co3, student.co4, student.co5]:
        if val < 0 or val > 100:
            raise HTTPException(status_code=400, detail="CO marks must be between 0 and 100.")

    conn = get_db()
    now = datetime.now().strftime("%Y-%m-%d %H:%M")
    conn.execute(
        """INSERT INTO students (usn, name, semester, co1, co2, co3, co4, co5, updated_at)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
           ON CONFLICT(usn) DO UPDATE SET
               name=excluded.name,
               semester=excluded.semester,
               co1=excluded.co1,
               co2=excluded.co2,
               co3=excluded.co3,
               co4=excluded.co4,
               co5=excluded.co5,
               updated_at=excluded.updated_at""",
        (
            usn_clean,
            student.name.strip(),
            student.semester.strip(),
            student.co1,
            student.co2,
            student.co3,
            student.co4,
            student.co5,
            now,
        ),
    )
    conn.commit()
    conn.close()
    return {"message": f"Saved CO records for USN {usn_clean}"}


@app.delete("/api/students/{usn}")
def delete_student(usn: str):
    conn = get_db()
    conn.execute("DELETE FROM students WHERE usn = ?", (usn.upper(),))
    conn.commit()
    conn.close()
    return {"message": f"Deleted {usn.upper()}"}


DDCO_QUESTION_BANK = [
    {"co": "CO1", "bloom": "L2", "q": "Simplify the Boolean function F(A,B,C,D) = Σm(0,1,2,5,8,9,10) using a 4-variable Karnaugh Map and realize using NAND gates only.", "ans": "F = B'D' + B'C' + A'C'D; implemented with two-level NAND-NAND logic."},
    {"co": "CO1", "bloom": "L3", "q": "Apply Quine-McCluskey tabulation method to minimize F(w,x,y,z) = Σm(1,3,4,5,9,11,12,13,15).", "ans": "Prime implicants grouped by 1s count yield minimized SOP: x'z + xy' + wz."},
    {"co": "CO2", "bloom": "L3", "q": "Design a 4-to-16 decoder using two 3-to-8 decoders with active-low enable inputs and explain its truth table.", "ans": "MSB input A3 drives Enable of Decoder 1 directly and Decoder 2 via NOT gate."},
    {"co": "CO2", "bloom": "L4", "q": "Analyze the race-around condition in a JK Flip-Flop and explain how a Master-Slave JK Flip-Flop eliminates it.", "ans": "Occurs when J=K=1 and tp < tw; Master-Slave isolates input sampling (CLK=1) from output transition (CLK=0)."},
    {"co": "CO3", "bloom": "L2", "q": "Explain the single-bus organization of a processor and write the control sequence for execution of instruction ADD (R3), R1.", "ans": "Steps: PCout, MARin, Read, Select4, Add, Zin -> Zout, PCin, WMFC -> MDRout, IRin -> R3out, MARin, Read -> R1out, Yin, WMFC -> MDRout, SelectY, Add, Zin -> Zout, R1in, End."},
    {"co": "CO3", "bloom": "L3", "q": "Demonstrate Booth's Multiplication Algorithm for signed 2's complement numbers (-7) × (+3) using 5-bit registers.", "ans": "M = 11001 (-7), Q = 00011 (+3); iterative arithmetic right shifts yield 1111101011 = -21."},
    {"co": "CO4", "bloom": "L4", "q": "Compare Direct, Fully Associative, and 4-Way Set Associative cache mapping for a 64KB cache with 16-byte blocks and 32-bit addresses.", "ans": "Direct: 12-bit index, 16-bit tag; 4-Way: 10-bit set index, 18-bit tag; Fully Associative: 0 index, 28-bit tag."},
    {"co": "CO4", "bloom": "L5", "q": "Evaluate Average Memory Access Time (AMAT) if L1 hit time is 1 ns, L1 miss rate is 5%, L2 hit time is 10 ns, L2 miss rate is 20%, and main memory penalty is 100 ns.", "ans": "AMAT = 1 + 0.05 × (10 + 0.20 × 100) = 1 + 0.05 × 30 = 2.5 ns."},
    {"co": "CO5", "bloom": "L4", "q": "Examine structural, data, and control hazards in a 5-stage RISC pipeline (IF, ID, EX, MEM, WB) and show how operand forwarding resolves RAW hazards.", "ans": "EX/MEM and MEM/WB pipeline registers forward ALU results directly to ALU inputs, avoiding stall cycles."},
    {"co": "CO5", "bloom": "L6", "q": "Design a microprogrammed control unit layout showing micro-PC, control store, and branching logic for conditional machine instructions.", "ans": "Uses µPC, incrementer, branch address multiplexer controlled by status flags (N, Z, V, C), and Control Word ROM."},
]


@app.post("/api/generate-paper")
def generate_paper(req: QuestionRequest):
    filtered = [
        item for item in DDCO_QUESTION_BANK
        if item["co"] in req.cos and item["bloom"] in req.bloom_levels
    ]
    if not filtered:
        filtered = [item for item in DDCO_QUESTION_BANK if item["co"] in req.cos] or DDCO_QUESTION_BANK

    selected = []
    pool = filtered.copy()
    while len(selected) < req.num_questions:
        if not pool:
            pool = filtered.copy()
        pick = random.choice(pool)
        pool.remove(pick)
        selected.append(pick)

    custom_note = req.syllabus_notes.strip()
    if custom_note:
        keywords = [w for w in re.findall(r"[A-Za-z0-9\-]{4,}", custom_note)][:4]
        if keywords:
            selected[0] = {
                "co": req.cos[0] if req.cos else "CO1",
                "bloom": req.bloom_levels[0] if req.bloom_levels else "L3",
                "q": f"[Syllabus Focus: {', '.join(keywords)}] Design and analyze a digital/architectural block incorporating {keywords[0]} with timing and truth-table verification.",
                "ans": f"Expected answer covers block diagram, state/truth table, and propagation delay analysis for {', '.join(keywords)}.",
            }

    return {
        "college": "APS COLLEGE OF ENGINEERING, BENGALURU",
        "department": "Department of Information Science & Engineering",
        "course": "1BCS303 - Digital Design and Computer Organization",
        "total_marks": req.num_questions * req.marks_per_question,
        "marks_per_question": req.marks_per_question,
        "questions": selected,
    }


def get_ngrams(text: str, n: int = 3):
    tokens = re.findall(r"\w+", text.lower())
    if len(tokens) < n:
        return set(tokens)
    return {" ".join(tokens[i:i+n]) for i in range(len(tokens) - n + 1)}


def estimate_ai_probability(text: str) -> float:
    ai_markers = [
        "furthermore", "moreover", "in conclusion", "it is crucial to note",
        "delve into", "plays a pivotal role", "comprehensive overview",
        "seamless", "in summary", "significantly enhances"
    ]
    lower = text.lower()
    hits = sum(1 for m in ai_markers if m in lower)
    sentences = [s.strip() for s in re.split(r"[.!?]+", text) if s.strip()]
    avg_len = sum(len(s.split()) for s in sentences) / max(len(sentences), 1)
    uniformity_bonus = 18.0 if 16 <= avg_len <= 26 else 5.0
    score = min(96.0, round(hits * 22.5 + uniformity_bonus, 1))
    return score


@app.get("/api/submissions")
def get_submissions():
    conn = get_db()
    rows = conn.execute("SELECT * FROM submissions ORDER BY id DESC").fetchall()
    conn.close()
    return [dict(r) for r in rows]


@app.post("/api/check-submission")
def check_and_save_submission(sub: SubmissionIn):
    conn = get_db()
    existing = conn.execute("SELECT usn, student_name, content FROM submissions").fetchall()

    new_grams = get_ngrams(sub.content)
    max_sim = 0.0
    matched_usn = "None"

    for row in existing:
        if row["usn"].upper() == sub.usn.strip().upper():
            continue
        old_grams = get_ngrams(row["content"])
        if new_grams and old_grams:
            jaccard = len(new_grams & old_grams) / len(new_grams | old_grams)
            pct = round(jaccard * 100, 1)
            if pct > max_sim:
                max_sim = pct
                matched_usn = f"{row['usn']} ({row['student_name']})"

    ai_score = estimate_ai_probability(sub.content)
    now = datetime.now().strftime("%Y-%m-%d %H:%M")

    conn.execute(
        """INSERT INTO submissions (usn, student_name, experiment_title, content, plagiarism_score, ai_score, matched_usn, submitted_at)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
        (
            sub.usn.strip().upper(),
            sub.student_name.strip(),
            sub.experiment_title.strip(),
            sub.content.strip(),
            max_sim,
            ai_score,
            matched_usn,
            now,
        ),
    )
    conn.commit()
    conn.close()

    return {
        "usn": sub.usn.strip().upper(),
        "student_name": sub.student_name.strip(),
        "plagiarism_score": max_sim,
        "matched_usn": matched_usn,
        "ai_score": ai_score,
        "verdict": "Flagged for Review" if (max_sim >= 35 or ai_score >= 65) else "Original Submission",
    }


@app.get("/aps_crest.jpeg")
def get_crest():
    return FileResponse("aps_crest.jpeg") if os.path.exists("aps_crest.jpeg") else {"error": "not found"}

@app.get("/aps_founder.jpeg")
def get_founder():
    return FileResponse("aps_founder.jpeg") if os.path.exists("aps_founder.jpeg") else {"error": "not found"}
