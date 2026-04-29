import os
import time
import psycopg2
from typing import Optional
from fastapi import FastAPI, HTTPException, Header
from prometheus_fastapi_instrumentator import Instrumentator

app = FastAPI(title="user_service")
HOST = os.getenv("HOST", "0.0.0.0")
PORT = int(os.getenv("PORT", "8000"))
DATABASE_URL = os.getenv("DATABASE_URL", "")


def _connect():
    last = None
    for _ in range(15):
        try:
            conn = psycopg2.connect(DATABASE_URL)
            conn.autocommit = True
            return conn
        except Exception as exc:  # pragma: no cover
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


def _require_user(authorization: Optional[str]) -> None:
    if not conn:
        raise HTTPException(status_code=500, detail="DATABASE_URL not set")
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(status_code=401, detail="Missing bearer token")
    token = authorization.split(" ", 1)[1]
    with conn.cursor() as cur:
        cur.execute("SELECT 1 FROM sessions WHERE token=%s;", (token,))
        if cur.fetchone() is None:
            raise HTTPException(status_code=401, detail="Invalid token")


Instrumentator().instrument(app).expose(app)


@app.get("/health")
def health():
    return {"status": "ok", "host": HOST, "port": PORT, "db_url_set": bool(DATABASE_URL)}


@app.get("/users")
def users(authorization: Optional[str] = Header(default=None)):
    _require_user(authorization)
    with conn.cursor() as cur:
        cur.execute("SELECT id, username FROM users ORDER BY id;")
        rows = cur.fetchall()
    return [{"id": r[0], "name": r[1]} for r in rows]
