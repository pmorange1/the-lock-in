
"""Persistent, game-scoped House Chat storage."""
from __future__ import annotations

import sqlite3
import time

from paths import data_file


class ChatRateLimitError(Exception):
    """Raised when a player posts too frequently."""


def _connect() -> sqlite3.Connection:
    connection = sqlite3.connect(
        str(data_file("house_chat.sqlite3")),
        timeout=10
    )
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA busy_timeout = 10000")

    connection.execute("""
        CREATE TABLE IF NOT EXISTS house_chat_messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            case_code TEXT NOT NULL,
            player_name TEXT NOT NULL,
            message TEXT NOT NULL,
            created_at INTEGER NOT NULL
        )
    """)

    connection.execute("""
        CREATE INDEX IF NOT EXISTS idx_house_chat_case_id
        ON house_chat_messages (case_code, id)
    """)

    connection.commit()
    return connection


def list_messages(case_code: str, limit: int = 100) -> list[dict]:
    code = (case_code or "").strip().upper()

    if not code:
        return []

    connection = _connect()

    try:
        rows = connection.execute("""
            SELECT id, player_name, message, created_at
            FROM house_chat_messages
            WHERE case_code = ?
            ORDER BY id DESC
            LIMIT ?
        """, (code, max(1, min(int(limit), 100)))).fetchall()

        return [dict(row) for row in reversed(rows)]

    finally:
        connection.close()


def post_message(
    case_code: str,
    player_name: str,
    message: str
) -> dict:

    code = (case_code or "").strip().upper()
    name = (player_name or "").strip()[:80]
    text = (message or "").strip()

    if not code or not name:
        raise ValueError(
            "Your game session is missing its player details."
        )

    if not text:
        raise ValueError("Write a message before sending.")

    if len(text) > 500:
        raise ValueError(
            "Messages must be 500 characters or fewer."
        )

    connection = _connect()

    try:
        previous = connection.execute("""
            SELECT created_at
            FROM house_chat_messages
            WHERE case_code = ? AND player_name = ?
            ORDER BY id DESC
            LIMIT 1
        """, (code, name)).fetchone()

        now = int(time.time())

        if previous and now - int(previous["created_at"]) < 2:
            raise ChatRateLimitError(
                "Please wait a moment before sending another message."
            )

        cursor = connection.execute("""
            INSERT INTO house_chat_messages
                (case_code, player_name, message, created_at)
            VALUES (?, ?, ?, ?)
        """, (code, name, text, now))

        # Keep the most recent 1,000 messages for each game.
        connection.execute("""
            DELETE FROM house_chat_messages
            WHERE case_code = ?
              AND id NOT IN (
                  SELECT id
                  FROM house_chat_messages
                  WHERE case_code = ?
                  ORDER BY id DESC
                  LIMIT 1000
              )
        """, (code, code))

        connection.commit()

        row = connection.execute("""
            SELECT id, player_name, message, created_at
            FROM house_chat_messages
            WHERE id = ?
        """, (cursor.lastrowid,)).fetchone()

        return dict(row)

    finally:
        connection.close()
