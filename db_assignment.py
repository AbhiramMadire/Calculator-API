from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from pydantic import BaseModel
import sqlite3
import datetime

app = FastAPI(title="Calculator API with History")

# ── Database setup ────────────────────────────────────────────────────────────

DB_PATH = "calculator.db"

def get_db():
    """Open a database connection with row_factory so rows behave like dicts."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    """Create the history table if it doesn't already exist."""
    with get_db() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS history (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                operation   TEXT    NOT NULL,
                a           REAL    NOT NULL,
                b           REAL    NOT NULL,
                result      REAL,
                error       TEXT,
                created_at  TEXT    NOT NULL
            )
        """)
        conn.commit()

# Run init_db once when the module loads
init_db()

# ── Pydantic models ───────────────────────────────────────────────────────────

class CalculateRequest(BaseModel):
    operation: str   # "add" | "subtract" | "multiply" | "divide"
    a: float
    b: float

# ── Helper ────────────────────────────────────────────────────────────────────

def save_calculation(operation: str, a: float, b: float, result=None, error=None):
    """Persist one calculation to the database."""
    with get_db() as conn:
        conn.execute(
            """
            INSERT INTO history (operation, a, b, result, error, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (operation, a, b, result, error, datetime.datetime.utcnow().isoformat()),
        )
        conn.commit()

# ── Endpoints ─────────────────────────────────────────────────────────────────

@app.get("/", response_class=HTMLResponse)
def serve_ui():
    """Serve the calculator UI from the same server."""
    with open("calculator_ui.html", "r") as f:
        return f.read()

@app.post("/calculate")
def calculate(req: CalculateRequest):
    """
    Perform one arithmetic operation and save it to history.

    Accepted operations: add, subtract, multiply, divide
    """
    op = req.operation.lower().strip()
    a, b = req.a, req.b

    if op == "add":
        result = a + b
        label = "addition"
    elif op == "subtract":
        result = a - b
        label = "subtraction"
    elif op == "multiply":
        result = a * b
        label = "multiplication"
    elif op == "divide":
        if b == 0:
            save_calculation("division", a, b, error="Division by zero")
            return {"error": "Division by zero is not allowed"}
        result = a / b
        label = "division"
    else:
        return {"error": f"Unknown operation '{op}'. Use add, subtract, multiply, or divide."}

    save_calculation(label, a, b, result=result)
    return {"operation": label, "a": a, "b": b, "result": result}

@app.get("/history")
def get_history():
    """Return all past calculations, newest first."""
    with get_db() as conn:
        rows = conn.execute(
            "SELECT * FROM history ORDER BY id DESC"
        ).fetchall()

    return {
        "count": len(rows),
        "calculations": [dict(row) for row in rows],
    }

@app.delete("/history")
def clear_history():
    """Delete all history rows (useful for testing)."""
    with get_db() as conn:
        conn.execute("DELETE FROM history")
        conn.commit()
    return {"message": "History cleared."}
