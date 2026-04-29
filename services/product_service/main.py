import os
import time
import psycopg2
from fastapi import FastAPI, HTTPException, Header
from prometheus_fastapi_instrumentator import Instrumentator
from typing import Optional

app = FastAPI(title="product_service")
HOST = os.getenv("HOST", "0.0.0.0")
PORT = int(os.getenv("PORT", "8000"))
DATABASE_URL = os.getenv("DATABASE_URL", "")
PRODUCTS_SEED = os.getenv("PRODUCTS_SEED", "Keyboard|49.99;Mouse|19.99;Monitor|159.99")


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
            CREATE TABLE IF NOT EXISTS products(
              id SERIAL PRIMARY KEY,
              name TEXT UNIQUE NOT NULL,
              price NUMERIC NOT NULL
            );
            """
        )
        cur.execute("SELECT COUNT(*) FROM products;")
        (count,) = cur.fetchone()
        if count == 0 and PRODUCTS_SEED.strip():
            items = []
            for part in PRODUCTS_SEED.split(";"):
                if not part.strip():
                    continue
                name, price = part.split("|", 1)
                items.append((name.strip(), float(price)))
            for name, price in items:
                cur.execute(
                    "INSERT INTO products (name, price) VALUES (%s,%s) ON CONFLICT (name) DO NOTHING",
                    (name, price),
                )


def _require_user(authorization: Optional[str]) -> None:
    if not conn:
        raise HTTPException(status_code=500, detail="DATABASE_URL not set")
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(status_code=401, detail="Missing bearer token")
    token = authorization.split(" ", 1)[1]
    with conn.cursor() as cur:
        cur.execute(
            "SELECT 1 FROM sessions WHERE token=%s;",
            (token,),
        )
        if cur.fetchone() is None:
            raise HTTPException(status_code=401, detail="Invalid token")


Instrumentator().instrument(app).expose(app)


@app.get("/health")
def health():
    return {"status": "ok", "host": HOST, "port": PORT, "db_url_set": bool(DATABASE_URL)}


@app.get("/products")
def products(authorization: Optional[str] = Header(default=None)):
    _require_user(authorization)
    with conn.cursor() as cur:
        cur.execute("SELECT id, name, price FROM products ORDER BY id;")
        rows = cur.fetchall()
    return [{"id": r[0], "name": r[1], "price": float(r[2])} for r in rows]
