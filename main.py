import os, sqlite3, csv, io
from fastapi import FastAPI
from fastapi.responses import HTMLResponse, FileResponse, StreamingResponse
from pydantic import BaseModel

app = FastAPI(title="APS College of Engineering — OBE & CIA Assessment Suite")
DB_PATH = "aps_obe_1bcs303.db"

def init_db():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("""
        CREATE TABLE IF NOT EXISTS obe_records (
            usn TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            ia1_q1 REAL DEFAULT 0,   -- CO1 (20M)
            ia1_q3 REAL DEFAULT 0,   -- CO2 (20M)
            ia1_q5 REAL DEFAULT 0,   -- CO3 (10M)
            ia2_q5 REAL DEFAULT 0,   -- CO3 (10M)
            ia2_q1 REAL DEFAULT 0,   -- CO4 (20M)
            ia2_q3 REAL DEFAULT 0,   -- CO5 (20M)
            assign_m REAL DEFAULT 0, -- CO1-CO5 (25M)
            see_m REAL DEFAULT 0     -- SEE (50M)
        )
    """)
    c.execute("SELECT COUNT(*) FROM obe_records")
    if c.fetchone()[0] == 0:
        sample = [
            ("1AP25IS001", "Abhishek",     16, 15, 8, 8, 16, 17, 22, 38),
            ("1AP25IS016", "Preetham M P", 14, 14, 7, 8, 15, 16, 21, 34),
            ("1AP25IS017", "Preetham P",   17, 16, 8, 9, 16, 18, 23, 40),
            ("1AP25IS027", "Vismay",       18, 17, 9, 9, 18, 18, 24, 42),
            ("1AP25IS042", "Sneha Hegde",  10, 11, 4, 6, 11, 13, 18, 23),
        ]
        c.executemany("INSERT INTO obe_records VALUES (?,?,?,?,?,?,?,?,?,?)", sample)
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

@app.get("/", response_class=HTMLResponse)
def serve_home():
    with open("aps_obe_portal.html", "r", encoding="utf-8") as f:
        return f.read()

@app.get("/aps_crest.jpeg")
def get_crest():
    return FileResponse("aps_crest.jpeg") if os.path.exists("aps_crest.jpeg") else {"error": "missing"}

@app.get("/aps_founder.jpeg")
def get_founder():
    return FileResponse("aps_founder.jpeg") if os.path.exists("aps_founder.jpeg") else {"error": "missing"}

@app.get("/api/obe-records")
def list_records():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    rows = conn.execute("SELECT * FROM obe_records ORDER BY usn ASC").fetchall()
    conn.close()
    return {"records": [dict(r) for r in rows]}

@app.post("/api/obe-records")
def upsert_record(rec: OBERecord):
    conn = sqlite3.connect(DB_PATH)
    conn.execute("""
        INSERT INTO obe_records VALUES (?,?,?,?,?,?,?,?,?,?)
        ON CONFLICT(usn) DO UPDATE SET
            name=excluded.name, ia1_q1=excluded.ia1_q1, ia1_q3=excluded.ia1_q3,
            ia1_q5=excluded.ia1_q5, ia2_q5=excluded.ia2_q5, ia2_q1=excluded.ia2_q1,
            ia2_q3=excluded.ia2_q3, assign_m=excluded.assign_m, see_m=excluded.see_m
    """, (rec.usn.upper(), rec.name, rec.ia1_q1, rec.ia1_q3, rec.ia1_q5,
          rec.ia2_q5, rec.ia2_q1, rec.ia2_q3, rec.assign_m, rec.see_m))
    conn.commit()
    conn.close()
    return {"status": "saved"}

@app.delete("/api/obe-records/{usn}")
def delete_record(usn: str):
    conn = sqlite3.connect(DB_PATH)
    conn.execute("DELETE FROM obe_records WHERE usn=?", (usn.upper(),))
    conn.commit()
    conn.close()
    return {"status": "deleted"}
