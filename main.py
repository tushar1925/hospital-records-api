"""Independent, AI-assisted educational API for Tushar Majhi's portfolio."""
from contextlib import asynccontextmanager, contextmanager
from datetime import date, datetime, time, timedelta, timezone
import hashlib
import hmac
import os
from pathlib import Path
import secrets
import sqlite3
from typing import Literal

import jwt
from fastapi import Depends, FastAPI, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field

DB = Path(os.getenv("HOSPITAL_DEMO_DB", "hospital_demo.sqlite3"))
SIGNING_KEY = os.getenv("HOSPITAL_DEMO_JWT_SECRET") or secrets.token_urlsafe(48)
bearer = HTTPBearer(auto_error=False)


@contextmanager
def database():
    connection = sqlite3.connect(DB)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys=ON")
    try:
        with connection:
            yield connection
    finally:
        connection.close()


def password_digest(password: str, salt: bytes) -> bytes:
    return hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 600_000)


def initialize() -> None:
    with database() as db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS users (
            username TEXT PRIMARY KEY,
            salt BLOB NOT NULL,
            digest BLOB NOT NULL
        );
        CREATE TABLE IF NOT EXISTS patients (
            id INTEGER PRIMARY KEY, label TEXT NOT NULL, reference TEXT UNIQUE NOT NULL
        );
        CREATE TABLE IF NOT EXISTS clinicians (
            id INTEGER PRIMARY KEY, label TEXT NOT NULL, specialty TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS appointments (
            id INTEGER PRIMARY KEY,
            patient_id INTEGER NOT NULL REFERENCES patients(id),
            clinician_id INTEGER NOT NULL REFERENCES clinicians(id),
            visit_date TEXT NOT NULL,
            visit_time TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'scheduled'
                CHECK(status IN ('scheduled','completed','cancelled')),
            notes TEXT NOT NULL DEFAULT '',
            UNIQUE(clinician_id, visit_date, visit_time)
        );
        """)
        if not db.execute("SELECT 1 FROM users WHERE username='demo'").fetchone():
            salt = secrets.token_bytes(16)
            pwd = os.getenv("HOSPITAL_DEMO_PASSWORD", "portfolio-demo")
            db.execute("INSERT INTO users VALUES (?, ?, ?)", ("demo", salt, password_digest(pwd, salt)))
        db.executemany("INSERT OR IGNORE INTO patients VALUES (?, ?, ?)",
                       [(1, "Sample Patient A", "DEMO-001"), (2, "Sample Patient B", "DEMO-002")])
        db.executemany("INSERT OR IGNORE INTO clinicians VALUES (?, ?, ?)",
                       [(1, "Demo Clinician A", "General medicine"), (2, "Demo Clinician B", "Cardiology")])
        db.commit()


@asynccontextmanager
async def lifespan(_: FastAPI):
    initialize()
    yield


app = FastAPI(
    title="Hospital Records API — Tushar Majhi",
    description="AI-assisted educational project using synthetic records only. Not for clinical use.",
    version="1.0.0",
    lifespan=lifespan,
)


class Login(BaseModel):
    username: str = Field(min_length=1, max_length=80)
    password: str = Field(min_length=1, max_length=200)


class AppointmentRequest(BaseModel):
    patient_id: int = Field(gt=0)
    clinician_id: int = Field(gt=0)
    visit_date: date
    visit_time: time


class AppointmentUpdate(BaseModel):
    status: Literal["scheduled", "completed", "cancelled"]
    notes: str = Field(default="", max_length=500)


def signed_in(credentials: HTTPAuthorizationCredentials | None = Depends(bearer)) -> str:
    error = HTTPException(401, "Valid bearer token required", headers={"WWW-Authenticate": "Bearer"})
    if not credentials:
        raise error
    try:
        payload = jwt.decode(credentials.credentials, SIGNING_KEY, algorithms=["HS256"],
                             options={"require": ["exp", "sub"]})
        username = payload["sub"]
        with database() as db:
            if not db.execute("SELECT 1 FROM users WHERE username=?", (username,)).fetchone():
                raise error
        return username
    except jwt.InvalidTokenError:
        raise error


@app.get("/health")
def health():
    return {"status": "ok", "mode": "educational-demo"}


@app.post("/auth/token")
def login(body: Login):
    with database() as db:
        user = db.execute("SELECT * FROM users WHERE username=?", (body.username,)).fetchone()
    if not user or not hmac.compare_digest(user["digest"], password_digest(body.password, user["salt"])):
        raise HTTPException(401, "Invalid credentials")
    now = datetime.now(timezone.utc)
    token = jwt.encode({"sub": body.username, "iat": now, "exp": now + timedelta(minutes=30)},
                       SIGNING_KEY, algorithm="HS256")
    return {"access_token": token, "token_type": "bearer"}


@app.get("/patients", dependencies=[Depends(signed_in)])
def patients():
    with database() as db:
        return [dict(row) for row in db.execute("SELECT * FROM patients ORDER BY id")]


@app.get("/clinicians", dependencies=[Depends(signed_in)])
def clinicians():
    with database() as db:
        return [dict(row) for row in db.execute("SELECT * FROM clinicians ORDER BY id")]


@app.post("/appointments", status_code=status.HTTP_201_CREATED, dependencies=[Depends(signed_in)])
def create_appointment(body: AppointmentRequest):
    with database() as db:
        try:
            cursor = db.execute(
                "INSERT INTO appointments(patient_id, clinician_id, visit_date, visit_time) VALUES (?,?,?,?)",
                (body.patient_id, body.clinician_id, body.visit_date.isoformat(), body.visit_time.isoformat(timespec="minutes")),
            )
            db.commit()
        except sqlite3.IntegrityError as exc:
            raise HTTPException(409, "Unknown patient or clinician, or appointment slot unavailable") from exc
        row = db.execute("SELECT * FROM appointments WHERE id=?", (cursor.lastrowid,)).fetchone()
        return dict(row)


@app.patch("/appointments/{appointment_id}", dependencies=[Depends(signed_in)])
def update_appointment(appointment_id: int, body: AppointmentUpdate):
    with database() as db:
        cursor = db.execute("UPDATE appointments SET status=?, notes=? WHERE id=?",
                            (body.status, body.notes, appointment_id))
        if cursor.rowcount == 0:
            raise HTTPException(404, "Appointment not found")
        db.commit()
        return dict(db.execute("SELECT * FROM appointments WHERE id=?", (appointment_id,)).fetchone())


@app.get("/patients/{patient_id}/history", dependencies=[Depends(signed_in)])
def patient_history(patient_id: int):
    with database() as db:
        patient = db.execute("SELECT * FROM patients WHERE id=?", (patient_id,)).fetchone()
        if not patient:
            raise HTTPException(404, "Patient not found")
        rows = db.execute("""
            SELECT a.*, c.label AS clinician, c.specialty
            FROM appointments a JOIN clinicians c ON c.id=a.clinician_id
            WHERE a.patient_id=? ORDER BY a.visit_date DESC, a.visit_time DESC
        """, (patient_id,)).fetchall()
        return {"patient": dict(patient), "appointments": [dict(row) for row in rows]}
