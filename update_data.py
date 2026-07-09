import json
import os
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

BASE_DIR = Path(__file__).resolve().parent
DATABASE = Path(os.environ.get("DATABASE_PATH", BASE_DIR / "spacewatch.db"))
API_URL = os.environ.get(
    "LAUNCH_API_URL",
    "https://ll.thespacedevs.com/2.3.0/launches/upcoming/?limit=30&mode=normal",
)
NEWS_API_URL = os.environ.get(
    "NEWS_API_URL",
    "https://api.spaceflightnewsapi.net/v4/articles/?limit=8",
)


def text(value, fallback=""):
    return value.strip() if isinstance(value, str) and value.strip() else fallback


def nested(data, *keys, default=None):
    current = data
    for key in keys:
        if not isinstance(current, dict):
            return default
        current = current.get(key)
    return current if current is not None else default


def media_url(value):
    if isinstance(value, str):
        return value
    if isinstance(value, dict):
        return value.get("image_url") or value.get("url") or value.get("thumbnail_url")
    return None


def normalize(item):
    mission = item.get("mission") or {}
    pad = item.get("pad") or {}
    location = pad.get("location") or {}
    rocket_config = nested(item, "rocket", "configuration", default={}) or {}
    provider = item.get("launch_service_provider") or {}
    status = item.get("status") or {}
    orbital = mission.get("orbit") or {}
    vid_urls = item.get("vidURLs") or item.get("vid_urls") or []
    webcast = vid_urls[0].get("url") if vid_urls and isinstance(vid_urls[0], dict) else None
    return (
        text(str(item.get("id", ""))),
        text(item.get("name"), "Без названия"),
        item.get("net") or item.get("window_start") or datetime.now(timezone.utc).isoformat(),
        status.get("id"),
        text(status.get("name"), "Статус уточняется"),
        text(status.get("abbrev")),
        text(mission.get("description") or item.get("mission_description"), "Подробности миссии будут опубликованы позднее."),
        text(provider.get("name"), "Оператор уточняется"),
        text(rocket_config.get("full_name") or rocket_config.get("name"), "Носитель уточняется"),
        text(location.get("name"), "Место запуска уточняется"),
        text(pad.get("name") or pad.get("location", {}).get("name")),
        media_url(item.get("image")) or media_url(rocket_config.get("image_url")),
        webcast,
        text(mission.get("type"), "Космический запуск"),
        text(orbital.get("name") or orbital.get("abbrev"), "Уточняется"),
        item.get("url"),
        datetime.now(timezone.utc).isoformat(),
    )


def fetch_launches():
    request = Request(API_URL, headers={"User-Agent": "Orbitra educational project/1.0"})
    with urlopen(request, timeout=25) as response:
        payload = json.load(response)
    launches = payload.get("results", [])
    if len(launches) < 10:
        raise RuntimeError(f"API returned only {len(launches)} launches")
    return launches


def fetch_news():
    request = Request(NEWS_API_URL, headers={"User-Agent": "Orbitra educational project/1.0"})
    with urlopen(request, timeout=25) as response:
        payload = json.load(response)
    return payload.get("results", [])


def save_launches(launches):
    DATABASE.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(DATABASE) as db:
        db.execute(
            """
            CREATE TABLE IF NOT EXISTS launches (
                id TEXT PRIMARY KEY, name TEXT NOT NULL, date TEXT NOT NULL,
                status_id INTEGER, status_name TEXT, status_abbrev TEXT,
                description TEXT, provider TEXT, rocket TEXT, location TEXT,
                pad TEXT, image TEXT, webcast TEXT, mission_type TEXT,
                orbit TEXT, source_url TEXT, updated_at TEXT NOT NULL
            )
            """
        )
        db.execute("CREATE TABLE IF NOT EXISTS metadata (key TEXT PRIMARY KEY, value TEXT)")
        db.execute(
            """
            CREATE TABLE IF NOT EXISTS news (
                id INTEGER PRIMARY KEY, title TEXT NOT NULL, summary TEXT,
                url TEXT NOT NULL, image TEXT, news_site TEXT,
                published_at TEXT NOT NULL, updated_at TEXT NOT NULL
            )
            """
        )
        db.executemany(
            """
            INSERT INTO launches VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
            ON CONFLICT(id) DO UPDATE SET
                name=excluded.name, date=excluded.date, status_id=excluded.status_id,
                status_name=excluded.status_name, status_abbrev=excluded.status_abbrev,
                description=excluded.description, provider=excluded.provider,
                rocket=excluded.rocket, location=excluded.location, pad=excluded.pad,
                image=excluded.image, webcast=excluded.webcast,
                mission_type=excluded.mission_type, orbit=excluded.orbit,
                source_url=excluded.source_url, updated_at=excluded.updated_at
            """,
            [normalize(item) for item in launches],
        )
        updated = datetime.now(timezone.utc).isoformat()
        db.execute(
            "INSERT INTO metadata(key,value) VALUES('last_update',?) "
            "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
            (updated,),
        )
    return len(launches)


def save_news(articles):
    with sqlite3.connect(DATABASE) as db:
        db.executemany(
            """
            INSERT INTO news VALUES (?,?,?,?,?,?,?,?)
            ON CONFLICT(id) DO UPDATE SET title=excluded.title,
                summary=excluded.summary, url=excluded.url, image=excluded.image,
                news_site=excluded.news_site, published_at=excluded.published_at,
                updated_at=excluded.updated_at
            """,
            [
                (
                    article["id"],
                    text(article.get("title"), "Космическая новость"),
                    text(article.get("summary"), "Читайте подробности в источнике."),
                    article.get("url"),
                    media_url(article.get("image_url")),
                    text(article.get("news_site"), "Spaceflight News"),
                    article.get("published_at") or datetime.now(timezone.utc).isoformat(),
                    article.get("updated_at") or datetime.now(timezone.utc).isoformat(),
                )
                for article in articles
                if article.get("id") is not None and article.get("url")
            ],
        )
    return len(articles)


def main():
    try:
        launches = fetch_launches()
        count = save_launches(launches)
        articles = fetch_news()
        news_count = save_news(articles)
        print(f"Updated {count} launches and {news_count} news articles in {DATABASE}")
    except (HTTPError, URLError, TimeoutError, RuntimeError) as error:
        print(f"Update failed: {error}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
