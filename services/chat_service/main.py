import os
import time
import psycopg2
from typing import Optional
from pydantic import BaseModel
from fastapi import FastAPI, HTTPException, Header
from prometheus_fastapi_instrumentator import Instrumentator

app = FastAPI(title="chat_service")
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
            CREATE TABLE IF NOT EXISTS chat_messages(
              id SERIAL PRIMARY KEY,
              user_id INT NOT NULL,
              message TEXT NOT NULL,
              created_at TIMESTAMPTZ DEFAULT NOW()
            );
            """
        )


def _require_user(authorization: Optional[str]) -> tuple[int, str]:
    if not conn:
        raise HTTPException(status_code=500, detail="DATABASE_URL not set")
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(status_code=401, detail="Missing bearer token")
    token = authorization.split(" ", 1)[1]
    with conn.cursor() as cur:
        cur.execute(
            "SELECT u.id, u.username FROM sessions s JOIN users u ON u.id=s.user_id WHERE s.token=%s;",
            (token,),
        )
        row = cur.fetchone()
        if row is None:
            raise HTTPException(status_code=401, detail="Invalid token")
        return int(row[0]), str(row[1])


Instrumentator().instrument(app).expose(app)


class ChatMessage(BaseModel):
    message: str


@app.get("/health")
def health():
    return {"status": "ok", "host": HOST, "port": PORT, "db_url_set": bool(DATABASE_URL)}


@app.post("/chat")
def chat(payload: ChatMessage, authorization: Optional[str] = Header(default=None)):
    user_id, username = _require_user(authorization)
    with conn.cursor() as cur:
        cur.execute(
            "INSERT INTO chat_messages (user_id, message) VALUES (%s,%s) RETURNING id",
            (user_id, payload.message),
        )
        msg_id = cur.fetchone()[0]
    return {"status": "message sent", "id": msg_id, "username": username}


@app.get("/messages")
def messages(authorization: Optional[str] = Header(default=None)):
    _user_id, _username = _require_user(authorization)
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT m.id, u.username, m.message, m.created_at
            FROM chat_messages m
            JOIN users u ON u.id=m.user_id
            ORDER BY m.id DESC
            LIMIT 10
            """
        )
        rows = cur.fetchall()
    rows.reverse()
    return [
        {"id": r[0], "username": r[1], "message": r[2], "created_at": r[3].isoformat()}
        for r in rows
    ]
