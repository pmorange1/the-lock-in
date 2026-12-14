
"""Persistent, game-scoped official House announcements."""

from __future__ import annotations

import sqlite3
import time

from paths import data_file


def _connect():
    connection = sqlite3.connect(
        str(data_file("house_announcements.sqlite3")),
        timeout=10
    )
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA busy_timeout = 10000")

    connection.execute("""
        CREATE TABLE IF NOT EXISTS house_announcements (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            case_code TEXT NOT NULL,
            message TEXT NOT NULL,
            author TEXT NOT NULL,
            created_at INTEGER NOT NULL
        )
    """)

    connection.execute("""
        CREATE INDEX IF NOT EXISTS idx_house_announcements_case
        ON house_announcements (case_code, id)
    """)

    connection.commit()
    return connection


def publish_announcement(case_code: str, message: str, author: str = "THE HOUSE"):
    code = (case_code or "").strip().upper()
    text = (message or "").strip()[:1000]

    if not code:
        raise ValueError("No active game was found.")

    if not text:
        raise ValueError("Write an announcement first.")

    connection = _connect()

    try:
        cursor = connection.execute("""
            INSERT INTO house_announcements
                (case_code, message, author, created_at)
            VALUES (?, ?, ?, ?)
        """, (code, text, author[:80], int(time.time())))

        connection.commit()

        row = connection.execute("""
            SELECT id, message, author, created_at
            FROM house_announcements
            WHERE id = ?
        """, (cursor.lastrowid,)).fetchone()

        return dict(row)

    finally:
        connection.close()


def list_announcements(case_code: str, limit: int = 30):
    code = (case_code or "").strip().upper()

    if not code:
        return []

    connection = _connect()

    try:
        rows = connection.execute("""
            SELECT id, message, author, created_at
            FROM house_announcements
            WHERE case_code = ?
            ORDER BY id DESC
            LIMIT ?
        """, (code, max(1, min(int(limit), 100)))).fetchall()

        return [dict(row) for row in reversed(rows)]

    finally:
        connection.close()
