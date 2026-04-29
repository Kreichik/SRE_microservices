import os
import time
import secrets
import hashlib
import psycopg2
from fastapi import FastAPI, HTTPException, Header
from pydantic import BaseModel
from prometheus_fastapi_instrumentator import Instrumentator

app = FastAPI(title="auth_service")
HOST = os.getenv("HOST", "0.0.0.0")
PORT = int(os.getenv("PORT", "8000"))
DATABASE_URL = os.getenv("DATABASE_URL", "")
SEED_USERNAME = os.getenv("SEED_USERNAME", "demo")
SEED_PASSWORD = os.getenv("SEED_PASSWORD", "demo")


def _connect():
    last = None
    for _ in range(15):
        try:
            conn = psycopg2.connect(DATABASE_URL)
            conn.autocommit = True
            return conn
        except Exception as exc:  # pragma: no cover (best-effort retry)
            last = exc
            time.sleep(2)
    raise RuntimeError(f"PostgreSQL connection failed: {last}") from last


conn = _connect() if DATABASE_URL else None

if conn:
    with conn.cursor() as cur:
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS users(
              id SERIAL PRIMARY KEY,
              username TEXT UNIQUE NOT NULL,
              password_salt TEXT NOT NULL,
              password_hash TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS sessions(
              token TEXT PRIMARY KEY,
              user_id INT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
              created_at TIMESTAMPTZ DEFAULT NOW()
            );
            """
        )
        # Seed one demo user so the frontend can login immediately.
        cur.execute("SELECT id FROM users WHERE username=%s", (SEED_USERNAME,))
        if cur.fetchone() is None:
            salt = secrets.token_hex(8)
            pwd_hash = hashlib.sha256((salt + SEED_PASSWORD).encode()).hexdigest()
            cur.execute(
                "INSERT INTO users (username, password_salt, password_hash) VALUES (%s,%s,%s)",
                (SEED_USERNAME, salt, pwd_hash),
            )

Instrumentator().instrument(app).expose(app)


@app.get("/health")
def health():
    return {"status": "ok", "host": HOST, "port": PORT, "db_url_set": bool(DATABASE_URL)}


class LoginIn(BaseModel):
    username: str
    password: str


@app.post("/register")
def register(payload: LoginIn):
    if not conn:
        raise HTTPException(status_code=500, detail="DATABASE_URL not set")
    with conn.cursor() as cur:
        cur.execute("SELECT id FROM users WHERE username=%s", (payload.username,))
        if cur.fetchone() is not None:
            raise HTTPException(status_code=409, detail="Username already exists")
        salt = secrets.token_hex(8)
        pwd_hash = hashlib.sha256((salt + payload.password).encode()).hexdigest()
        cur.execute(
            "INSERT INTO users (username, password_salt, password_hash) VALUES (%s,%s,%s) RETURNING id",
            (payload.username, salt, pwd_hash),
        )
        return {"status": "registered"}


@app.post("/login")
def login(payload: LoginIn):
    if not conn:
        raise HTTPException(status_code=500, detail="DATABASE_URL not set")
    with conn.cursor() as cur:
        cur.execute(
            "SELECT id, password_salt, password_hash FROM users WHERE username=%s",
            (payload.username,),
        )
        row = cur.fetchone()
        if row is None:
            raise HTTPException(status_code=401, detail="Invalid credentials")
        user_id, salt, stored = row
        check = hashlib.sha256((salt + payload.password).encode()).hexdigest()
        if check != stored:
            raise HTTPException(status_code=401, detail="Invalid credentials")
        token = secrets.token_urlsafe(32)
        cur.execute(
            "INSERT INTO sessions (token, user_id) VALUES (%s,%s)",
            (token, user_id),
        )
        return {"token": token}


@app.get("/me")
def me(authorization: str | None = Header(default=None)):
    if not conn:
        raise HTTPException(status_code=500, detail="DATABASE_URL not set")
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(status_code=401, detail="Missing bearer token")
    token = authorization.split(" ", 1)[1]
    with conn.cursor() as cur:
        cur.execute(
            "SELECT u.id, u.username FROM sessions s JOIN users u ON u.id=s.user_id WHERE s.token=%s",
            (token,),
        )
        row = cur.fetchone()
        if row is None:
            raise HTTPException(status_code=401, detail="Invalid token")
        return {"id": row[0], "username": row[1]}
