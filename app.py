import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from flask import Flask, abort, jsonify, render_template, request

from static_launches import STATIC_LAUNCHES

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


def status_key(item):
    status_name = (item.get("status_name") or "").lower()
    status_id = item.get("status_id")
    if status_id == 3 or "success" in status_name:
        return "success"
    if status_id in (1, 2) or "go" in status_name:
        return "ready"
    return "tbc"


def serialize_launch(item):
    return {
        "id": item["id"],
        "name": item["name"],
        "date": item["date"],
        "provider": item.get("provider") or "Оператор уточняется",
        "rocket": item.get("rocket") or "Носитель уточняется",
        "location": item.get("location") or "Площадка уточняется",
        "pad": item.get("pad") or "",
        "status": status_key(item),
        "statusText": item.get("status_name") or "Статус уточняется",
        "description": item.get("description") or "Подробности миссии будут опубликованы позднее.",
        "image": item.get("image"),
        "webcast": item.get("webcast"),
        "missionType": item.get("mission_type") or "Космический запуск",
        "orbit": item.get("orbit") or "Уточняется",
        "sourceUrl": item.get("source_url"),
    }


def launch_datetime(item):
    return datetime.fromisoformat(item["date"].replace("Z", "+00:00"))


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/launches")
def launches_page():
    return render_template("launches.html")


@app.route("/launch/<launch_id>")
def launch_detail(launch_id):
    launch = next((item for item in STATIC_LAUNCHES if item["id"] == launch_id), None)
    if launch is None:
        abort(404)
    return render_template("launch.html", launch=serialize_launch(launch))


@app.route("/api/launches")
def launches_api():
    query = request.args.get("q", "").strip().lower()
    status = request.args.get("status", "all")
    period = request.args.get("period", "all")
    limit = min(max(request.args.get("limit", 30, type=int), 1), 100)

    launches = list(STATIC_LAUNCHES)

    if query:
        launches = [
            item
            for item in launches
            if query in item["name"].lower()
            or query in (item.get("provider") or "").lower()
            or query in (item.get("rocket") or "").lower()
            or query in (item.get("description") or "").lower()
        ]

    if status in ("ready", "success", "tbc"):
        launches = [item for item in launches if status_key(item) == status]

    if period in ("week", "month"):
        now = datetime.now(timezone.utc)
        max_days = 7 if period == "week" else 30
        launches = [
            item
            for item in launches
            if 0 <= (launch_datetime(item) - now).days <= max_days
        ]

    launches = sorted(launches, key=lambda item: item["date"])[:limit]
    return jsonify(
        {
            "results": [serialize_launch(item) for item in launches],
            "count": len(launches),
            "lastUpdate": "2026-07-09T13:10:00+00:00",
        }
    )


@app.route("/api/health")
def health():
    return jsonify(
        {
            "status": "ok",
            "launches": len(STATIC_LAUNCHES),
            "time": datetime.now(timezone.utc).isoformat(),
        }
    )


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
