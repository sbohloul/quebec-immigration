"""
SQLite persistence for PSTQ draw results.
"""
import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

DB_PATH = Path(__file__).parent / "draws.db"


def _connect() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    with _connect() as conn:
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS draws (
                id            INTEGER PRIMARY KEY AUTOINCREMENT,
                draw_date     TEXT    NOT NULL,
                stream_id     INTEGER,
                stream_name   TEXT,
                exercise_num  INTEGER DEFAULT 1,
                num_invitations INTEGER,
                min_score     INTEGER,
                scraped_at    TEXT    NOT NULL,
                UNIQUE(draw_date, stream_id, exercise_num)
            );

            CREATE TABLE IF NOT EXISTS draw_noc_codes (
                id        INTEGER PRIMARY KEY AUTOINCREMENT,
                draw_id   INTEGER NOT NULL REFERENCES draws(id) ON DELETE CASCADE,
                noc_code  TEXT    NOT NULL,
                noc_title TEXT
            );

            CREATE TABLE IF NOT EXISTS scrape_log (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                ran_at      TEXT NOT NULL,
                year        INTEGER NOT NULL,
                rows_upserted INTEGER,
                error       TEXT
            );
        """)


def upsert_draws(draws: list[dict], year: int) -> int:
    """Insert or update draw records. Returns count of upserted rows."""
    now = datetime.now(timezone.utc).isoformat()
    upserted = 0

    with _connect() as conn:
        for d in draws:
            cur = conn.execute(
                """
                INSERT INTO draws (draw_date, stream_id, stream_name, exercise_num,
                                   num_invitations, min_score, scraped_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(draw_date, stream_id, exercise_num)
                DO UPDATE SET
                    num_invitations = excluded.num_invitations,
                    min_score       = excluded.min_score,
                    stream_name     = excluded.stream_name,
                    scraped_at      = excluded.scraped_at
                """,
                (
                    d["draw_date"],
                    d.get("stream_id"),
                    d.get("stream_name"),
                    d.get("exercise_num", 1),
                    d.get("num_invitations"),
                    d.get("min_score"),
                    now,
                ),
            )
            draw_id = cur.lastrowid or conn.execute(
                "SELECT id FROM draws WHERE draw_date=? AND stream_id=? AND exercise_num=?",
                (d["draw_date"], d.get("stream_id"), d.get("exercise_num", 1)),
            ).fetchone()["id"]

            # Replace NOC codes for this draw
            conn.execute("DELETE FROM draw_noc_codes WHERE draw_id=?", (draw_id,))
            for noc in d.get("noc_codes", []):
                conn.execute(
                    "INSERT INTO draw_noc_codes (draw_id, noc_code, noc_title) VALUES (?,?,?)",
                    (draw_id, noc["code"], noc.get("title")),
                )
            upserted += 1

        conn.execute(
            "INSERT INTO scrape_log (ran_at, year, rows_upserted) VALUES (?,?,?)",
            (now, year, upserted),
        )

    return upserted


def get_draws(stream_ids: list[int] | None = None, noc_filter: str | None = None) -> list[dict]:
    """Return all draws as dicts, optionally filtered."""
    query = """
        SELECT d.id, d.draw_date, d.stream_id, d.stream_name,
               d.exercise_num, d.num_invitations, d.min_score, d.scraped_at,
               GROUP_CONCAT(dn.noc_code || ':' || COALESCE(dn.noc_title,''), '|') AS noc_list
        FROM draws d
        LEFT JOIN draw_noc_codes dn ON dn.draw_id = d.id
    """
    conditions = []
    params: list = []

    if stream_ids:
        placeholders = ",".join("?" * len(stream_ids))
        conditions.append(f"d.stream_id IN ({placeholders})")
        params.extend(stream_ids)

    if noc_filter:
        conditions.append(
            "(dn.noc_code LIKE ? OR LOWER(dn.noc_title) LIKE ?)"
        )
        like = f"%{noc_filter.lower()}%"
        params.extend([like, like])

    if conditions:
        query += " WHERE " + " AND ".join(conditions)

    query += " GROUP BY d.id ORDER BY d.draw_date DESC, d.stream_id, d.exercise_num"

    with _connect() as conn:
        rows = conn.execute(query, params).fetchall()

    result = []
    for row in rows:
        d = dict(row)
        noc_list = d.pop("noc_list") or ""
        d["noc_codes"] = [
            {"code": p.split(":")[0], "title": p.split(":", 1)[1]}
            for p in noc_list.split("|")
            if p and ":" in p
        ]
        result.append(d)
    return result


def get_last_scrape() -> dict | None:
    with _connect() as conn:
        row = conn.execute(
            "SELECT * FROM scrape_log ORDER BY id DESC LIMIT 1"
        ).fetchone()
    return dict(row) if row else None


def get_draw_count() -> int:
    with _connect() as conn:
        return conn.execute("SELECT COUNT(*) FROM draws").fetchone()[0]
