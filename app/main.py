"""Study Board: a tiny task board backed by PostgreSQL."""
# not used import
from collections.abc import Iterable, Mapping, Sequence

import os
import time
from datetime import date

# added this comment to run the jenkins pipeline
import psycopg
from flask import Flask, abort, redirect, render_template, request, url_for
from psycopg.rows import dict_row

DATABASE_URL = os.environ.get(
    "DATABASE_URL", "postgresql://taskboard:taskboard@localhost:5432/taskboard"
)

SCHEMA = """
CREATE TABLE IF NOT EXISTS tasks (
    id         SERIAL PRIMARY KEY,
    title      VARCHAR(120) NOT NULL,
    subject    VARCHAR(60)  NOT NULL DEFAULT 'General',
    due        DATE,
    done       BOOLEAN      NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ  NOT NULL DEFAULT now()
)
"""


def connect() -> psycopg.Connection:
    return psycopg.connect(DATABASE_URL, row_factory=dict_row)


def init_db(retries: int = 30, delay: float = 1.0) -> None:
    """Create the table. Retries because the DB container may still be starting."""
    for attempt in range(retries):
        try:
            with connect() as conn:
                conn.execute(SCHEMA)
            return
        except psycopg.OperationalError:
            if attempt == retries - 1:
                raise
            time.sleep(delay)


def parse_due(raw: str) -> date | None:
    try:
        return date.fromisoformat(raw) if raw else None
    except ValueError:
        return None


def create_app() -> Flask:
    app = Flask(__name__)
    init_db()

    @app.get("/")
    def index():
        with connect() as conn:
            tasks = conn.execute(
                "SELECT id, title, subject, due, done FROM tasks "
                "ORDER BY done, due NULLS LAST, id"
            ).fetchall()
        open_count = sum(1 for t in tasks if not t["done"])
        return render_template(
            "index.html",
            tasks=tasks,
            open_count=open_count,
            done_count=len(tasks) - open_count,
            today=date.today(),
        )

    @app.post("/add")
    def add():
        title = request.form.get("title", "").strip()[:120]
        subject = request.form.get("subject", "").strip()[:60] or "General"
        if not title:
            abort(400, "A task needs a title.")
        with connect() as conn:
            conn.execute(
                "INSERT INTO tasks (title, subject, due) VALUES (%s, %s, %s)",
                (title, subject, parse_due(request.form.get("due", ""))),
            )
        return redirect(url_for("index"))

    @app.post("/toggle/<int:task_id>")
    def toggle(task_id: int):
        with connect() as conn:
            conn.execute("UPDATE tasks SET done = NOT done WHERE id = %s", (task_id,))
        return redirect(url_for("index"))

    @app.post("/delete/<int:task_id>")
    def delete(task_id: int):
        with connect() as conn:
            conn.execute("DELETE FROM tasks WHERE id = %s", (task_id,))
        return redirect(url_for("index"))

    @app.get("/health")
    def health():
        with connect() as conn:
            conn.execute("SELECT 1")
        return {"status": "ok"}

    return app
