import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from flask import Flask, abort, jsonify, render_template, request

BASE_DIR = Path(__file__).resolve().parent
DATABASE = Path(os.environ.get("DATABASE_PATH", BASE_DIR / "spacewatch.db"))

app = Flask(__name__, template_folder=".", static_folder=".", static_url_path="")


def get_db():
    connection = sqlite3.connect(DATABASE)
    connection.row_factory = sqlite3.Row
    return connection


def init_db():
    DATABASE.parent.mkdir(parents=True, exist_ok=True)
    with get_db() as db:
        db.executescript(
            """
            CREATE TABLE IF NOT EXISTS launches (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                date TEXT NOT NULL,
                status_id INTEGER,
                status_name TEXT,
                status_abbrev TEXT,
                description TEXT,
                provider TEXT,
                rocket TEXT,
                location TEXT,
                pad TEXT,
                image TEXT,
                webcast TEXT,
                mission_type TEXT,
                orbit TEXT,
                source_url TEXT,
                updated_at TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS idx_launches_date ON launches(date);
            CREATE INDEX IF NOT EXISTS idx_launches_status ON launches(status_id);
            CREATE TABLE IF NOT EXISTS metadata (
                key TEXT PRIMARY KEY,
                value TEXT
            );
            CREATE TABLE IF NOT EXISTS news (
                id INTEGER PRIMARY KEY,
                title TEXT NOT NULL,
                summary TEXT,
                url TEXT NOT NULL,
                image TEXT,
                news_site TEXT,
                published_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );
            """
        )


def serialize_launch(row):
    status_name = row["status_name"] or "Статус уточняется"
    status_lower = status_name.lower()
    if row["status_id"] in (1, 2) or "go" in status_lower:
        status = "ready"
    elif row["status_id"] == 3 or "success" in status_lower:
        status = "success"
    else:
        status = "tbc"
    return {
        "id": row["id"],
        "name": row["name"],
        "date": row["date"],
        "provider": row["provider"] or "Оператор уточняется",
        "rocket": row["rocket"] or "Носитель уточняется",
        "location": row["location"] or "Площадка уточняется",
        "pad": row["pad"] or "",
        "status": status,
        "statusText": status_name,
        "description": row["description"] or "Подробности миссии будут опубликованы позднее.",
        "image": row["image"],
        "webcast": row["webcast"],
        "missionType": row["mission_type"] or "Космический запуск",
        "orbit": row["orbit"] or "Уточняется",
        "sourceUrl": row["source_url"],
    }


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/launches")
def launches_page():
    return render_template("launches.html")


@app.route("/launch/<launch_id>")
def launch_detail(launch_id):
    with get_db() as db:
        row = db.execute("SELECT * FROM launches WHERE id = ?", (launch_id,)).fetchone()
    if row is None:
        abort(404)
    return render_template("launch.html", launch=serialize_launch(row))


@app.route("/api/launches")
def launches_api():
    query = request.args.get("q", "").strip()
    status = request.args.get("status", "all")
    period = request.args.get("period", "all")
    limit = min(max(request.args.get("limit", 30, type=int), 1), 100)

    # Каталог показывает ближайшие запуски, поэтому прошедшие события не отправляем на страницу.
    sql = "SELECT * FROM launches WHERE datetime(date) > datetime('now')"
    params = []
    if query:
        sql += " AND (name LIKE ? OR provider LIKE ? OR rocket LIKE ? OR description LIKE ?)"
        term = f"%{query}%"
        params.extend([term] * 4)
    if status == "ready":
        sql += " AND status_id IN (1, 2)"
    elif status == "success":
        sql += " AND status_id = 3"
    elif status == "tbc":
        sql += " AND (status_id IS NULL OR status_id NOT IN (1, 2, 3))"
    if period in ("week", "month"):
        days = "+7 days" if period == "week" else "+30 days"
        sql += " AND datetime(date) <= datetime('now', ?)"
        params.append(days)
    sql += " ORDER BY datetime(date) ASC LIMIT ?"
    params.append(limit)

    with get_db() as db:
        rows = db.execute(sql, params).fetchall()
        updated = db.execute("SELECT value FROM metadata WHERE key='last_update'").fetchone()
    return jsonify(
        {
            "results": [serialize_launch(row) for row in rows],
            "count": len(rows),
            "lastUpdate": updated["value"] if updated else None,
        }
    )


@app.route("/api/health")
def health():
    with get_db() as db:
        count = db.execute("SELECT COUNT(*) AS count FROM launches").fetchone()["count"]
    return jsonify({"status": "ok", "launches": count, "time": datetime.now(timezone.utc).isoformat()})


@app.route("/api/news")
def news_api():
    limit = min(max(request.args.get("limit", 4, type=int), 1), 20)
    with get_db() as db:
        rows = db.execute(
            "SELECT * FROM news ORDER BY datetime(published_at) DESC LIMIT ?", (limit,)
        ).fetchall()
    return jsonify(
        {
            "count": len(rows),
            "results": [
                {
                    "id": row["id"],
                    "title": row["title"],
                    "summary": row["summary"],
                    "url": row["url"],
                    "image": row["image"],
                    "newsSite": row["news_site"],
                    "publishedAt": row["published_at"],
                }
                for row in rows
            ],
        }
    )


@app.errorhandler(404)
def not_found(_error):
    return render_template("404.html"), 404


init_db()

if __name__ == "__main__":
    app.run(
        debug=os.environ.get("FLASK_DEBUG") == "1",
        port=int(os.environ.get("PORT", "5000")),
    )
