import os
import time
import psycopg2
from pydantic import BaseModel
from typing import Optional
from fastapi import FastAPI, HTTPException, Header
from prometheus_fastapi_instrumentator import Instrumentator

app = FastAPI(title="order_service")
HOST = os.getenv("HOST", "0.0.0.0")
PORT = int(os.getenv("PORT", "8000"))
DATABASE_URL = os.getenv("DATABASE_URL", "")

Instrumentator().instrument(app).expose(app)

if not DATABASE_URL:
    raise RuntimeError("DATABASE_URL is required")

conn = None
last_error = None
for _ in range(15):
    try:
        conn = psycopg2.connect(DATABASE_URL)
        conn.autocommit = True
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
                CREATE TABLE IF NOT EXISTS orders (
                  id SERIAL PRIMARY KEY,
                  item TEXT,
                  quantity INT
                );
                """
            )
        break
    except Exception as exc:
        last_error = exc
        time.sleep(2)

def _require_user(authorization: Optional[str]) -> None:
    if conn is None:
        raise HTTPException(status_code=500, detail=f"PostgreSQL unavailable: {last_error}")
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(status_code=401, detail="Missing bearer token")
    token = authorization.split(" ", 1)[1]
    with conn.cursor() as cur:
        cur.execute("SELECT 1 FROM sessions WHERE token=%s", (token,))
        if cur.fetchone() is None:
            raise HTTPException(status_code=401, detail="Invalid token")


class OrderIn(BaseModel):
    item: str
    quantity: int


@app.get("/orders")
def list_orders(authorization: Optional[str] = Header(default=None)):
    _require_user(authorization)
    with conn.cursor() as cur:
        cur.execute("SELECT id, item, quantity FROM orders ORDER BY id")
        rows = cur.fetchall()
    return [{"id": r[0], "item": r[1], "quantity": r[2]} for r in rows]


@app.post("/orders")
def create_order(order: OrderIn, authorization: Optional[str] = Header(default=None)):
    _require_user(authorization)
    try:
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO orders (item, quantity) VALUES (%s, %s) RETURNING id",
                (order.item, order.quantity),
            )
            order_id = cur.fetchone()[0]
        return {"id": order_id, "item": order.item, "quantity": order.quantity}
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"DB operation failed: {exc}")
