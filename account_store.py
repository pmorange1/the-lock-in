
"""Permanent player accounts and game-room memberships.

Stored separately from temporary game-run files.
Uses SQLite on the persistent Railway data volume.
"""
from __future__ import annotations

import json
import hashlib
import hmac
import re
import secrets
import sqlite3
import uuid
from datetime import datetime, timezone

from paths import DATA, ensure_data_dir

DB_PATH = DATA / "player_accounts.sqlite3"
PBKDF2_ITERATIONS = 600_000


def _now():
    return datetime.now(timezone.utc).isoformat()


def _connect():
    ensure_data_dir()
    db = sqlite3.connect(str(DB_PATH), timeout=20)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys = ON")
    db.execute("PRAGMA busy_timeout = 20000")
    return db


def init_db():
    """Create the permanent account and membership tables."""
    db = _connect()
    try:
        db.execute("PRAGMA journal_mode = WAL")

        db.executescript("""
        CREATE TABLE IF NOT EXISTS player_accounts (
            id TEXT PRIMARY KEY,
            email TEXT NOT NULL,
            email_normalized TEXT NOT NULL UNIQUE,
            password_hash TEXT NOT NULL,
            password_salt TEXT NOT NULL,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            is_active INTEGER NOT NULL DEFAULT 1
        );

        CREATE TABLE IF NOT EXISTS owner_accounts (
            account_id TEXT PRIMARY KEY,
            granted_at TEXT NOT NULL,
            FOREIGN KEY(account_id)
                REFERENCES player_accounts(id)
                ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS room_memberships (
            id TEXT PRIMARY KEY,
            account_id TEXT NOT NULL,
            room_code TEXT NOT NULL,
            player_name TEXT NOT NULL,
            role_key TEXT NOT NULL,
            is_archivist INTEGER NOT NULL DEFAULT 0,
            status TEXT NOT NULL DEFAULT 'active',
            created_at TEXT NOT NULL,
            UNIQUE(account_id, room_code),
            FOREIGN KEY(account_id)
                REFERENCES player_accounts(id)
                ON DELETE CASCADE
        );

        CREATE INDEX IF NOT EXISTS idx_membership_room
        ON room_memberships(room_code);

        CREATE INDEX IF NOT EXISTS idx_membership_account
        ON room_memberships(account_id);

        CREATE TABLE IF NOT EXISTS upcoming_games (
            id TEXT PRIMARY KEY,
            title TEXT NOT NULL,
            case_id TEXT NOT NULL,
            start_date TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'open',
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS upcoming_game_enrolments (
            id TEXT PRIMARY KEY,
            upcoming_game_id TEXT NOT NULL,
            account_id TEXT NOT NULL,
            player_name TEXT NOT NULL,
            created_at TEXT NOT NULL,
            UNIQUE(upcoming_game_id, account_id),
            FOREIGN KEY(upcoming_game_id)
                REFERENCES upcoming_games(id)
                ON DELETE CASCADE,
            FOREIGN KEY(account_id)
                REFERENCES player_accounts(id)
                ON DELETE CASCADE
        );
        CREATE TABLE IF NOT EXISTS game_scheduled_releases (
            game_id TEXT NOT NULL,
            schedule_id TEXT NOT NULL,
            send_at TEXT NOT NULL,
            target_type TEXT NOT NULL,
            account_id TEXT,
            payload_json TEXT NOT NULL,
            released_at TEXT NOT NULL,
            release_source TEXT NOT NULL DEFAULT 'automatic',
            PRIMARY KEY (game_id, schedule_id),
            FOREIGN KEY(game_id)
                REFERENCES upcoming_games(id)
                ON DELETE CASCADE,
            FOREIGN KEY(account_id)
                REFERENCES player_accounts(id)
                ON DELETE CASCADE
        );
                
        CREATE TABLE IF NOT EXISTS game_final_votes (
            game_id TEXT NOT NULL,
            account_id TEXT NOT NULL,
            player_name TEXT NOT NULL,
            payload_json TEXT NOT NULL,
            submitted_at TEXT NOT NULL,
            PRIMARY KEY (game_id, account_id),
            FOREIGN KEY(game_id)
                REFERENCES upcoming_games(id)
                ON DELETE CASCADE,
            FOREIGN KEY(account_id)
                REFERENCES player_accounts(id)
                ON DELETE CASCADE
        );
        CREATE TABLE IF NOT EXISTS game_final_score_state (
            game_id TEXT PRIMARY KEY,
            group_json TEXT NOT NULL,
            overrides_json TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            FOREIGN KEY(game_id)
                REFERENCES upcoming_games(id)
                ON DELETE CASCADE
        );
        CREATE TABLE IF NOT EXISTS game_soft_pressure_state (
            game_id TEXT PRIMARY KEY,
            state_json TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            FOREIGN KEY(game_id)
                REFERENCES upcoming_games(id)
                ON DELETE CASCADE
        );

        
        CREATE TABLE IF NOT EXISTS game_house_chat (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            game_id TEXT NOT NULL,
            account_id TEXT NOT NULL,
            player_name TEXT NOT NULL,
            message TEXT NOT NULL,
            created_at TEXT NOT NULL,
            FOREIGN KEY(game_id)
                REFERENCES upcoming_games(id)
                ON DELETE CASCADE,
            FOREIGN KEY(account_id)
                REFERENCES player_accounts(id)
                ON DELETE CASCADE
        );

        CREATE INDEX IF NOT EXISTS idx_game_house_chat_history
        ON game_house_chat(game_id, id);

        CREATE TABLE IF NOT EXISTS game_announcements (
            game_id TEXT NOT NULL,
            announcement_id TEXT NOT NULL,
            payload_json TEXT NOT NULL,
            published_at TEXT NOT NULL,
            PRIMARY KEY(game_id, announcement_id),
            FOREIGN KEY(game_id)
                REFERENCES upcoming_games(id)
                ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS game_evidence_notes (
            game_id TEXT NOT NULL,
            account_id TEXT NOT NULL,
            evidence_key TEXT NOT NULL,
            status TEXT NOT NULL,
            note TEXT NOT NULL DEFAULT '',
            updated_at TEXT NOT NULL,
            PRIMARY KEY(game_id, account_id, evidence_key),
            FOREIGN KEY(game_id)
                REFERENCES upcoming_games(id)
                ON DELETE CASCADE,
            FOREIGN KEY(account_id)
                REFERENCES player_accounts(id)
                ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS game_notebook_notes (
            game_id TEXT NOT NULL,
            account_id TEXT NOT NULL,
            notes_json TEXT NOT NULL DEFAULT '[]',
            updated_at TEXT NOT NULL,
            PRIMARY KEY(game_id, account_id),
            FOREIGN KEY(game_id)
                REFERENCES upcoming_games(id)
                ON DELETE CASCADE,
            FOREIGN KEY(account_id)
                REFERENCES player_accounts(id)
                ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS game_ability_events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            game_id TEXT NOT NULL,
            account_id TEXT NOT NULL,
            player_name TEXT NOT NULL,
            event_json TEXT NOT NULL,
            created_at TEXT NOT NULL,
            FOREIGN KEY(game_id)
                REFERENCES upcoming_games(id)
                ON DELETE CASCADE,
            FOREIGN KEY(account_id)
                REFERENCES player_accounts(id)
                ON DELETE CASCADE
        );

        CREATE INDEX IF NOT EXISTS idx_game_ability_events_history
        ON game_ability_events(game_id, id);

        CREATE TABLE IF NOT EXISTS game_office_hours (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            game_id TEXT NOT NULL,
            account_id TEXT NOT NULL,
            player_name TEXT NOT NULL,
            payload_json TEXT NOT NULL,
            created_at TEXT NOT NULL,
            FOREIGN KEY(game_id)
                REFERENCES upcoming_games(id)
                ON DELETE CASCADE,
            FOREIGN KEY(account_id)
                REFERENCES player_accounts(id)
                ON DELETE CASCADE
        );

        CREATE INDEX IF NOT EXISTS idx_game_office_hours_history
        ON game_office_hours(game_id, account_id, id);


        CREATE INDEX IF NOT EXISTS idx_game_releases_account
        ON game_scheduled_releases(game_id, account_id, released_at);

        CREATE INDEX IF NOT EXISTS idx_game_releases_public
        ON game_scheduled_releases(game_id, target_type, released_at);

        CREATE UNIQUE INDEX IF NOT EXISTS idx_upcoming_enrolment_names
        ON upcoming_game_enrolments(
            upcoming_game_id, lower(player_name)
        );

        CREATE INDEX IF NOT EXISTS idx_upcoming_games_status_date
        ON upcoming_games(status, start_date);

        CREATE UNIQUE INDEX IF NOT EXISTS idx_membership_room_player
        ON room_memberships(room_code, lower(player_name));
        """)

        # Grant Owner access to the designated existing account.
        db.execute(
            """
            INSERT OR IGNORE INTO owner_accounts
            (account_id, granted_at)
            SELECT id, ?
            FROM player_accounts
            WHERE email_normalized = ?
              AND is_active = 1
            """,
            (_now(), "phillip.orange23@gmail.com"),
        )

        # Safely add security fields to existing account databases.
        columns = {
            row["name"]
            for row in db.execute(
                "PRAGMA table_info(player_accounts)"
            ).fetchall()
        }

        if "session_version" not in columns:
            db.execute("""
                ALTER TABLE player_accounts
                ADD COLUMN session_version INTEGER NOT NULL DEFAULT 0
            """)

        if "must_change_password" not in columns:
            db.execute("""
                ALTER TABLE player_accounts
                ADD COLUMN must_change_password INTEGER NOT NULL DEFAULT 0
            """)

        
        # Safely add game-start tracking to existing databases.
        game_columns = {
            row["name"]
            for row in db.execute(
                "PRAGMA table_info(upcoming_games)"
            ).fetchall()
        }

        if "started_at" not in game_columns:
            db.execute("""
                ALTER TABLE upcoming_games
                ADD COLUMN started_at TEXT
            """)

        if "final_vote_locked" not in game_columns:
            db.execute("""
                ALTER TABLE upcoming_games
                ADD COLUMN final_vote_locked INTEGER NOT NULL DEFAULT 0
            """)

        if "final_vote_opened" not in game_columns:
            db.execute("""
                ALTER TABLE upcoming_games
                ADD COLUMN final_vote_opened INTEGER NOT NULL DEFAULT 0
            """)

        if "final_reveal_published" not in game_columns:
            db.execute("""
                ALTER TABLE upcoming_games
                ADD COLUMN final_reveal_published INTEGER NOT NULL DEFAULT 0
            """)

        if "archivist_account_id" not in game_columns:
            db.execute("""
                ALTER TABLE upcoming_games
                ADD COLUMN archivist_account_id TEXT
            """)
        if "generation_lock_token" not in game_columns:
            db.execute("""
                ALTER TABLE upcoming_games
                ADD COLUMN generation_lock_token TEXT
            """)

        if "generation_lock_until" not in game_columns:
            db.execute("""
                ALTER TABLE upcoming_games
                ADD COLUMN generation_lock_until TEXT
            """)


        db.commit()
    finally:
        db.close()

    try:
        DB_PATH.chmod(0o600)
    except OSError:
        pass

def _normalise_email(email):
    return (email or "").strip().casefold()


def _validate_email(email):
    email = (email or "").strip()

    if len(email) > 254 or not re.fullmatch(
        r"[^@\s]+@[^@\s]+\.[^@\s]+", email
    ):
        raise ValueError("Enter a valid email address.")

    return email


def _validate_password(password):
    if not isinstance(password, str):
        raise ValueError("Enter a password.")

    if len(password) < 12:
        raise ValueError("Your password must be at least 12 characters.")

    if len(password) > 128:
        raise ValueError("Your password is too long.")

    return password


def _hash_password(password, salt):
    return hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        bytes.fromhex(salt),
        PBKDF2_ITERATIONS,
    ).hex()


def _public_account(row):
    if not row:
        return None

    return {
        "id": row["id"],
        "email": row["email"],
        "created_at": row["created_at"],
        "is_active": bool(row["is_active"]),
        "must_change_password": bool(row["must_change_password"]),
    }


def create_account(email, password):
    """Register a permanent player account."""
    init_db()

    email = _validate_email(email)
    password = _validate_password(password)

    salt = secrets.token_hex(16)
    password_hash = _hash_password(password, salt)
    account_id = str(uuid.uuid4())
    now = _now()

    db = _connect()
    try:
        db.execute(
            """
            INSERT INTO player_accounts
            (id, email, email_normalized, password_hash,
             password_salt, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                account_id,
                email,
                _normalise_email(email),
                password_hash,
                salt,
                now,
                now,
            ),
        )
        db.commit()

        row = db.execute(
            "SELECT * FROM player_accounts WHERE id = ?",
            (account_id,),
        ).fetchone()

        return _public_account(row)

    except sqlite3.IntegrityError:
        db.rollback()
        raise ValueError(
            "An account with this email address already exists."
        )
    finally:
        db.close()


def authenticate_account(email, password):
    """Return an account when its email and password are correct."""
    init_db()

    email = _normalise_email(email)

    if not email or not isinstance(password, str):
        return None

    db = _connect()
    try:
        row = db.execute(
            """
            SELECT * FROM player_accounts
            WHERE email_normalized = ?
            AND is_active = 1
            """,
            (email,),
        ).fetchone()

        if not row:
            return None

        supplied_hash = _hash_password(
            password,
            row["password_salt"],
        )

        if not hmac.compare_digest(
            supplied_hash,
            row["password_hash"],
        ):
            return None

        return _public_account(row)
    finally:
        db.close()

def get_account(account_id):
    init_db()

    db = _connect()
    try:
        row = db.execute(
            """
            SELECT * FROM player_accounts
            WHERE id = ? AND is_active = 1
            """,
            (account_id,),
        ).fetchone()

        return _public_account(row)
    finally:
        db.close()

def is_owner_account(account_id):
    """Check whether an active account has permanent Owner access."""
    init_db()

    db = _connect()
    try:
        row = db.execute(
            """
            SELECT 1
            FROM owner_accounts o
            JOIN player_accounts a ON a.id = o.account_id
            WHERE o.account_id = ?
              AND a.is_active = 1
            """,
            (account_id,),
        ).fetchone()

        return row is not None
    finally:
        db.close()

def reset_account_password(account_id):
    """Set a temporary password and require the player to change it."""
    init_db()

    temporary_password = secrets.token_urlsafe(12)
    salt = secrets.token_hex(16)
    password_hash = _hash_password(temporary_password, salt)

    db = _connect()
    try:
        cursor = db.execute(
            """
            UPDATE player_accounts
            SET password_hash = ?,
                password_salt = ?,
                must_change_password = 1,
                session_version = session_version + 1,
                updated_at = ?
            WHERE id = ? AND is_active = 1
            """,
            (password_hash, salt, _now(), account_id),
        )

        if cursor.rowcount != 1:
            db.rollback()
            raise ValueError("Player account not found or inactive.")

        db.commit()
        return temporary_password
    finally:
        db.close()


def change_account_password(account_id, new_password):
    """Set a new permanent password and clear the forced-change flag."""
    init_db()
    new_password = _validate_password(new_password)

    salt = secrets.token_hex(16)
    password_hash = _hash_password(new_password, salt)

    db = _connect()
    try:
        cursor = db.execute(
            """
            UPDATE player_accounts
            SET password_hash = ?,
                password_salt = ?,
                must_change_password = 0,
                session_version = session_version + 1,
                updated_at = ?
            WHERE id = ? AND is_active = 1
            """,
            (password_hash, salt, _now(), account_id),
        )

        if cursor.rowcount != 1:
            db.rollback()
            raise ValueError("Player account not found or inactive.")

        db.commit()
    finally:
        db.close()


def delete_account(account_id):
    """Permanently delete an account and its memberships."""
    init_db()

    db = _connect()
    try:
        db.execute("BEGIN IMMEDIATE")

        active_game = db.execute(
            """
            SELECT g.id
            FROM upcoming_game_enrolments e
            JOIN upcoming_games g
              ON g.id = e.upcoming_game_id
            WHERE e.account_id = ?
              AND g.status IN ('starting', 'started')
            LIMIT 1
            """,
            (account_id,),
        ).fetchone()

        if active_game:
            db.rollback()
            raise ValueError(
                "This account is enrolled in a game that is "
                "starting or active. It cannot be deleted yet."
            )
        cursor = db.execute(
            "DELETE FROM player_accounts WHERE id = ?",
            (account_id,),
        )

        if cursor.rowcount != 1:
            db.rollback()
            raise ValueError("Player account not found.")

        db.commit()
    finally:
        db.close()

def create_membership(
    account_id,
    room_code,
    player_name,
    role_key,
    is_archivist=False,
):
    """Attach an existing account to a particular game room."""
    init_db()

    room_code = (room_code or "").strip().upper()
    player_name = (player_name or "").strip()
    role_key = (role_key or "").strip()

    if not room_code or not player_name or not role_key:
        raise ValueError("Room and player details are required.")

    membership_id = str(uuid.uuid4())

    db = _connect()
    try:
        db.execute(
            """
            INSERT INTO room_memberships
            (id, account_id, room_code, player_name,
             role_key, is_archivist, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                membership_id,
                account_id,
                room_code,
                player_name,
                role_key,
                int(bool(is_archivist)),
                _now(),
            ),
        )
        db.commit()

        return {
            "id": membership_id,
            "account_id": account_id,
            "room_code": room_code,
            "player_name": player_name,
            "role_key": role_key,
            "is_archivist": bool(is_archivist),
        }

    except sqlite3.IntegrityError:
        db.rollback()
        raise ValueError(
            "This account already has a membership in that room, "
            "or the account does not exist."
        )
    finally:
        db.close()


def list_memberships(account_id):
    """List the game rooms belonging to an account."""
    init_db()

    db = _connect()
    try:
        rows = db.execute(
            """
            SELECT id, account_id, room_code, player_name,
                   role_key, is_archivist, status, created_at
            FROM room_memberships
            WHERE account_id = ?
            ORDER BY created_at DESC
            """,
            (account_id,),
        ).fetchall()

        return [
            {
                **dict(row),
                "is_archivist": bool(row["is_archivist"]),
            }
            for row in rows
        ]
    finally:
        db.close()

def account_owns_player(account_id, player):
    """Confirm this account owns the exact active character assignment."""

    return any(
        (m.get("room_code") or "").strip().upper()
        == (player.get("case_code") or "").strip().upper()

        and (m.get("player_name") or "").strip().casefold()
        == (player.get("name") or "").strip().casefold()

        and m.get("role_key")
        == player.get("role_key")

        and bool(m.get("is_archivist"))
        == bool(player.get("is_archivist"))

        and m.get("status") == "active"

        for m in list_memberships(account_id)
    )


def list_claimed_player_names(room_code):
    """Return names already linked to accounts in a game room."""
    init_db()
    db = _connect()

    try:
        rows = db.execute(
            """
            SELECT lower(player_name)
            FROM room_memberships
            WHERE room_code = ?
            """,
            ((room_code or "").strip().upper(),),
        ).fetchall()

        return {row[0] for row in rows}

    finally:
        db.close()

def issue_account_token(account_id, ttl_s=60 * 60 * 24 * 30):
    """Issue a revocable permanent account session."""
    from player_access import _secret
    import time

    init_db()
    db = _connect()
    try:
        row = db.execute(
            """
            SELECT session_version, must_change_password
            FROM player_accounts
            WHERE id = ? AND is_active = 1
            """,
            (account_id,),
        ).fetchone()

        if not row:
            raise ValueError("Account not found or inactive.")

        if row["must_change_password"]:
            raise ValueError("You must change your password first.")

        version = row["session_version"]
    finally:
        db.close()

    expires = int(time.time()) + ttl_s
    payload = f"acct|{account_id}|{expires}|{version}"

    key = hmac.new(
        _secret(),
        b"the-lock-in-account-session-v1",
        hashlib.sha256,
    ).digest()

    signature = hmac.new(
        key, payload.encode("utf-8"), hashlib.sha256
    ).hexdigest()

    return f"{payload}|{signature}"


def parse_account_token(token):
    """Validate a permanent account session and its current version."""
    from player_access import _secret
    import time

    if not token:
        raise ValueError("Account login required.")

    parts = token.split("|")
    if len(parts) != 5 or parts[0] != "acct":
        raise ValueError("Invalid account session. Please sign in again.")

    _, account_id, expires_text, version_text, supplied_signature = parts

    payload = f"acct|{account_id}|{expires_text}|{version_text}"

    key = hmac.new(
        _secret(),
        b"the-lock-in-account-session-v1",
        hashlib.sha256,
    ).digest()

    expected_signature = hmac.new(
        key, payload.encode("utf-8"), hashlib.sha256
    ).hexdigest()

    if not hmac.compare_digest(
        supplied_signature, expected_signature
    ):
        raise ValueError("Invalid account session.")

    try:
        expires = int(expires_text)
        version = int(version_text)
    except (TypeError, ValueError):
        raise ValueError("Invalid account session.")

    if expires < int(time.time()):
        raise ValueError("Account session expired. Please sign in again.")

    init_db()
    db = _connect()
    try:
        row = db.execute(
            """
            SELECT * FROM player_accounts
            WHERE id = ? AND is_active = 1
            """,
            (account_id,),
        ).fetchone()

        if not row:
            raise ValueError("Account not found or inactive.")

        if row["must_change_password"]:
            raise ValueError("You must change your password first.")

        if row["session_version"] != version:
            raise ValueError("Your session has expired. Please sign in again.")

        return _public_account(row)
    finally:
        db.close()

def issue_password_change_token(account_id, ttl_s=15 * 60):
    """Issue a short-lived token only for changing a temporary password."""
    from player_access import _secret
    import time

    init_db()
    db = _connect()
    try:
        row = db.execute(
            """
            SELECT session_version, must_change_password
            FROM player_accounts
            WHERE id = ? AND is_active = 1
            """,
            (account_id,),
        ).fetchone()

        if not row or not row["must_change_password"]:
            raise ValueError("Password change is not required.")

        version = row["session_version"]
    finally:
        db.close()

    expires = int(time.time()) + ttl_s
    payload = f"pwchange|{account_id}|{expires}|{version}"

    key = hmac.new(
        _secret(),
        b"the-lock-in-password-change-v1",
        hashlib.sha256,
    ).digest()

    signature = hmac.new(
        key, payload.encode("utf-8"), hashlib.sha256
    ).hexdigest()

    return f"{payload}|{signature}"


def parse_password_change_token(token):
    """Validate a restricted token that permits password changes only."""
    from player_access import _secret
    import time

    if not token:
        raise ValueError("Password change session required.")

    parts = token.split("|")
    if len(parts) != 5 or parts[0] != "pwchange":
        raise ValueError("Invalid password change session.")

    _, account_id, expires_text, version_text, supplied_signature = parts

    payload = f"pwchange|{account_id}|{expires_text}|{version_text}"

    key = hmac.new(
        _secret(),
        b"the-lock-in-password-change-v1",
        hashlib.sha256,
    ).digest()

    expected_signature = hmac.new(
        key, payload.encode("utf-8"), hashlib.sha256
    ).hexdigest()

    if not hmac.compare_digest(supplied_signature, expected_signature):
        raise ValueError("Invalid password change session.")

    try:
        expires = int(expires_text)
        version = int(version_text)
    except (TypeError, ValueError):
        raise ValueError("Invalid password change session.")

    if expires < int(time.time()):
        raise ValueError("Password change session expired. Sign in again.")

    init_db()
    db = _connect()
    try:
        row = db.execute(
            """
            SELECT session_version, must_change_password
            FROM player_accounts
            WHERE id = ? AND is_active = 1
            """,
            (account_id,),
        ).fetchone()

        if (
            not row
            or not row["must_change_password"]
            or row["session_version"] != version
        ):
            raise ValueError("Password change session is no longer valid.")

        return account_id
    finally:
        db.close()


def list_all_accounts():
    """Return registered accounts and all legacy and new game assignments.
    Never expose password hashes, salts or authentication tokens.
    """
    init_db()
    db = _connect()

    try:
        accounts = db.execute("""
            SELECT id, email, created_at, is_active
            FROM player_accounts
            ORDER BY created_at DESC
        """).fetchall()

        result = []

        for account in accounts:
            account_id = account["id"]

            memberships = db.execute("""
                SELECT room_code, player_name, status, created_at
                FROM room_memberships
                WHERE account_id = ?
                ORDER BY created_at DESC
            """, (account_id,)).fetchall()

            investigator_games = db.execute("""
                SELECT
                    g.id AS game_id,
                    g.title AS game_title,
                    g.start_date,
                    g.status,
                    e.player_name,
                    'Investigator' AS game_role
                FROM upcoming_game_enrolments e
                JOIN upcoming_games g
                  ON g.id = e.upcoming_game_id
                WHERE e.account_id = ?
            """, (account_id,)).fetchall()

            archivist_games = db.execute("""
                SELECT
                    id AS game_id,
                    title AS game_title,
                    start_date,
                    status,
                    archivist_name AS player_name,
                    'Archivist' AS game_role
                FROM upcoming_games
                WHERE archivist_account_id = ?
            """, (account_id,)).fetchall()

            game_access = [
                dict(game)
                for game in investigator_games
            ] + [
                dict(game)
                for game in archivist_games
            ]

            game_access.sort(
                key=lambda game: (
                    game.get("start_date") or "",
                    game.get("game_title") or "",
                )
            )

            result.append({
                "id": account_id,
                "email": account["email"],
                "created_at": account["created_at"],
                "is_active": bool(account["is_active"]),
                "memberships": [dict(m) for m in memberships],
                "game_access": game_access,
            })

        return result

    finally:
        db.close()


def create_upcoming_game(
    title,
    case_id,
    start_date,
    archivist_name,
    archivist_account_id,
):
    """Create a game and bind it to a registered Archivist account."""
    init_db()

    title = (title or "").strip()
    case_id = (case_id or "").strip()
    start_date = (start_date or "").strip()
    archivist_name = (archivist_name or "").strip()
    archivist_account_id = (archivist_account_id or "").strip()

    if (
        not title
        or not case_id
        or not start_date
        or not archivist_name
        or not archivist_account_id
    ):
        raise ValueError(
            "Game title, case, start date, Archivist name "
            "and registered Archivist account are required."
        )

    if len(archivist_name) > 40:
        raise ValueError(
            "Archivist name must be 40 characters or fewer."
        )

    game_id = str(uuid.uuid4())
    now = _now()

    db = _connect()

    try:
        account = db.execute(
            """
            SELECT id, is_active
            FROM player_accounts
            WHERE id = ?
            """,
            (archivist_account_id,),
        ).fetchone()

        if not account or not account["is_active"]:
            raise ValueError(
                "Select an active registered account for the Archivist."
            )

        db.execute(
            """
            INSERT INTO upcoming_games
            (
                id,
                title,
                case_id,
                start_date,
                archivist_name,
                archivist_account_id,
                status,
                created_at,
                updated_at
            )
            VALUES (?, ?, ?, ?, ?, ?, 'open', ?, ?)
            """,
            (
                game_id,
                title,
                case_id,
                start_date,
                archivist_name,
                archivist_account_id,
                now,
                now,
            ),
        )

        db.commit()

        return {
            "id": game_id,
            "title": title,
            "case_id": case_id,
            "start_date": start_date,
            "archivist_name": archivist_name,
            "status": "open",
            "created_at": now,
            "updated_at": now,
        }

    finally:
        db.close()


def list_upcoming_games():
    """Return scheduled games in date order."""
    init_db()

    db = _connect()
    try:
        rows = db.execute(
            """
            SELECT id, title, case_id, start_date,
                   archivist_name, status, created_at, updated_at
            FROM upcoming_games
            ORDER BY start_date ASC, created_at ASC
            """
        ).fetchall()

        return [dict(row) for row in rows]
    finally:
        db.close()


def list_account_archivist_games(account_id):
    """List games assigned to one registered Archivist account."""
    init_db()

    db = _connect()
    try:
        rows = db.execute(
            """
            SELECT
                id,
                title,
                case_id,
                start_date,
                archivist_name,
                status
            FROM upcoming_games
            WHERE archivist_account_id = ?
            ORDER BY start_date ASC, created_at ASC
            """,
            (account_id,),
        ).fetchall()

        return [dict(row) for row in rows]

    finally:
        db.close()


def enrol_account_in_upcoming_game(upcoming_game_id, account_id, player_name):
    """Enrol an account in an open upcoming game."""
    init_db()

    upcoming_game_id = (upcoming_game_id or "").strip()
    account_id = (account_id or "").strip()
    player_name = (player_name or "").strip()

    if not upcoming_game_id or not account_id:
        raise ValueError("Game and account are required.")

    if not player_name:
        raise ValueError("Enter the name you want to use for this game.")

    if len(player_name) > 40:
        raise ValueError("Your game name must be 40 characters or fewer.")

    db = _connect()

    try:
        game = db.execute(
            """
            SELECT id, status, archivist_account_id
            FROM upcoming_games
            WHERE id = ?
            """,
            (upcoming_game_id,),
        ).fetchone()

        if not game:
            raise ValueError("This upcoming game could not be found.")

        if game["status"] != "open":
            raise ValueError("Enrolment for this game is closed.")

        existing = db.execute(
            """
            SELECT id
            FROM upcoming_game_enrolments
            WHERE upcoming_game_id = ? AND account_id = ?
            """,
            (upcoming_game_id, account_id),
        ).fetchone()

        if existing:
            raise ValueError("You have already joined this game.")

        if game["archivist_account_id"] == account_id:
            raise ValueError(
                "The Archivist cannot also enrol as an investigator."
            )

        enrolment_id = str(uuid.uuid4())
        created_at = _now()

        try:
            db.execute(
                """
                INSERT INTO upcoming_game_enrolments
                (id, upcoming_game_id, account_id, player_name, created_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    enrolment_id,
                    upcoming_game_id,
                    account_id,
                    player_name,
                    created_at,
                ),
            )
            db.commit()

        except sqlite3.IntegrityError:
            raise ValueError(
                "That name is already being used in this game. Please choose another."
            )

        return {
            "id": enrolment_id,
            "upcoming_game_id": upcoming_game_id,
            "account_id": account_id,
            "player_name": player_name,
            "created_at": created_at,
        }

    finally:
        db.close()


def list_upcoming_game_enrolments(upcoming_game_id):
    """List the players enrolled in one upcoming game."""
    init_db()

    db = _connect()

    try:
        rows = db.execute(
            """
            SELECT id, account_id, player_name, created_at
            FROM upcoming_game_enrolments
            WHERE upcoming_game_id = ?
            ORDER BY created_at ASC
            """,
            (upcoming_game_id,),
        ).fetchall()

        return [dict(row) for row in rows]

    finally:
        db.close()

def list_account_upcoming_game_enrolments(account_id):
    """List all upcoming games an account has joined."""
    init_db()

    db = _connect()

    try:
        rows = db.execute(
            """
            SELECT
                upcoming_game_id,
                player_name,
                created_at
            FROM upcoming_game_enrolments
            WHERE account_id = ?
            """,
            (account_id,),
        ).fetchall()

        return [dict(row) for row in rows]

    finally:
        db.close()

def close_upcoming_game_enrolment(upcoming_game_id):
    """Close enrolment for an upcoming game."""
    init_db()

    db = _connect()

    try:
        row = db.execute(
            """
            SELECT id, status
            FROM upcoming_games
            WHERE id = ?
            """,
            (upcoming_game_id,),
        ).fetchone()

        if not row:
            raise ValueError("Upcoming game could not be found.")

        if row["status"] != "open":
            raise ValueError("Enrolment is already closed for this game.")

        now = _now()

        db.execute(
            """
            UPDATE upcoming_games
            SET status = 'closed', updated_at = ?
            WHERE id = ?
            """,
            (now, upcoming_game_id),
        )

        db.commit()

        return {
            "ok": True,
            "status": "closed",
        }

    finally:
        db.close()

def cancel_started_upcoming_game(upcoming_game_id):
    """Permanently cancel a started game without deleting its records."""
    init_db()

    upcoming_game_id = (upcoming_game_id or "").strip()
    if not upcoming_game_id:
        raise ValueError("Game ID is required.")

    db = _connect()
    try:
        db.execute("BEGIN IMMEDIATE")

        game = db.execute(
            """
            SELECT id, status
            FROM upcoming_games
            WHERE id = ?
            """,
            (upcoming_game_id,),
        ).fetchone()

        if not game:
            raise ValueError("Upcoming game could not be found.")

        if game["status"] != "started":
            raise ValueError(
                "Only a currently started game can be ended this way."
            )

        now = _now()
        cursor = db.execute(
            """
            UPDATE upcoming_games
            SET status = 'cancelled', updated_at = ?
            WHERE id = ? AND status = 'started'
            """,
            (now, upcoming_game_id),
        )

        if cursor.rowcount != 1:
            db.rollback()
            raise ValueError("The game is no longer active.")

        db.commit()
        return {"ok": True, "status": "cancelled"}
    finally:
        db.close()


def reserve_upcoming_game_start(upcoming_game_id):
    """Reserve a closed game while its files are being generated."""
    init_db()

    upcoming_game_id = (upcoming_game_id or "").strip()

    if not upcoming_game_id:
        raise ValueError("Game ID is required.")

    db = _connect()

    try:
        db.execute("BEGIN IMMEDIATE")

        game = db.execute(
            """
            SELECT id, title, case_id, start_date,
                   archivist_name, archivist_account_id,
                   status, started_at
            FROM upcoming_games
            WHERE id = ?
            """,
            (upcoming_game_id,),
        ).fetchone()

        if not game:
            raise ValueError("Upcoming game could not be found.")

        if not game["archivist_account_id"]:
            raise ValueError(
                "This game has no registered Archivist account assigned. "
                "It cannot be started until that identity is configured."
            )

        archivist_account = db.execute(
            """
            SELECT id, is_active
            FROM player_accounts
            WHERE id = ?
            """,
            (game["archivist_account_id"],),
        ).fetchone()

        if not archivist_account or not archivist_account["is_active"]:
            raise ValueError(
                "The assigned Archivist account is unavailable or inactive."
            )

        if game["status"] != "closed":
            raise ValueError("Close enrolment before starting this game.")

        if game["started_at"]:
            raise ValueError("This game has already been started.")

        active_game = db.execute(
            """
            SELECT id
            FROM upcoming_games
            WHERE status IN ('starting', 'started')
            LIMIT 1
            """
        ).fetchone()

        if active_game:
            raise ValueError(
                "Another game is already starting or active. "
                "Finish it before starting another."
            )

        enrolments = db.execute(
            """
            SELECT account_id, player_name
            FROM upcoming_game_enrolments
            WHERE upcoming_game_id = ?
            ORDER BY created_at ASC
            """,
            (upcoming_game_id,),
        ).fetchall()

        player_count = len(enrolments)

        if player_count < 4:
            raise ValueError(
                "At least 4 enrolled players are required, "
                "plus the Archivist."
            )

        if player_count > 7:
            raise ValueError(
                "A maximum of 7 players can enrol, "
                "plus the Archivist."
            )

        now = _now()

        db.execute(
            """
            UPDATE upcoming_games
            SET status = 'starting',
                updated_at = ?
            WHERE id = ?
            """,
            (now, upcoming_game_id),
        )

        db.commit()

        return {
            "ok": True,
            "game_id": upcoming_game_id,
            "title": game["title"],
            "case_id": game["case_id"],
            "start_date": game["start_date"],
            "archivist_name": game["archivist_name"],
            "archivist_account_id": game["archivist_account_id"],
            "status": "starting",
            "player_count": player_count,
            "total_with_archivist": player_count + 1,
            "enrolments": [dict(row) for row in enrolments],
        }

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()


def acquire_game_generation_lock(upcoming_game_id):
    """Atomically claim or recover a game's generation process."""
    init_db()

    upcoming_game_id = (upcoming_game_id or "").strip()

    if not upcoming_game_id:
        raise ValueError("Game ID is required.")

    token = secrets.token_urlsafe(32)
    db = _connect()

    try:
        db.execute("BEGIN IMMEDIATE")

        game = db.execute(
            """
            SELECT status, started_at,
                   generation_lock_token, generation_lock_until
            FROM upcoming_games
            WHERE id = ?
            """,
            (upcoming_game_id,),
        ).fetchone()

        if not game:
            raise ValueError("Upcoming game could not be found.")

        if game["status"] != "starting" or game["started_at"]:
            raise ValueError("This game is not waiting to be generated.")

        now = datetime.now(timezone.utc)
        lock_until = game["generation_lock_until"]

        if game["generation_lock_token"] and lock_until:
            try:
                expiry = datetime.fromisoformat(lock_until)
                if expiry > now:
                    raise ValueError(
                        "Another session is already preparing this game."
                    )
            except ValueError as error:
                if str(error).startswith("Another session"):
                    raise

        new_expiry = (
            now.replace(microsecond=0)
            + __import__("datetime").timedelta(minutes=30)
        ).isoformat()

        db.execute(
            """
            UPDATE upcoming_games
            SET generation_lock_token = ?,
                generation_lock_until = ?,
                updated_at = ?
            WHERE id = ?
            """,
            (token, new_expiry, _now(), upcoming_game_id),
        )

        db.commit()
        return token

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()


def release_game_generation_lock(upcoming_game_id, token):
    """Release a generation lock only when the supplied token owns it."""
    init_db()

    upcoming_game_id = (upcoming_game_id or "").strip()
    token = (token or "").strip()

    if not upcoming_game_id or not token:
        raise ValueError("Game ID and lock token are required.")

    db = _connect()

    try:
        result = db.execute(
            """
            UPDATE upcoming_games
            SET generation_lock_token = NULL,
                generation_lock_until = NULL,
                updated_at = ?
            WHERE id = ?
              AND status = 'starting'
              AND generation_lock_token = ?
            """,
            (_now(), upcoming_game_id, token),
        )

        if result.rowcount != 1:
            raise ValueError(
                "The generation lock could not be released."
            )

        db.commit()
        return {"ok": True}

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()




def get_starting_upcoming_game(upcoming_game_id):
    """Retrieve saved details for safely resuming a game start."""
    init_db()

    upcoming_game_id = (upcoming_game_id or "").strip()

    if not upcoming_game_id:
        raise ValueError("Game ID is required.")

    db = _connect()

    try:
        game = db.execute(
            """
            SELECT id, title, case_id, start_date,
                   archivist_name, archivist_account_id,
                   status, started_at
            FROM upcoming_games
            WHERE id = ?
            """,
            (upcoming_game_id,),
        ).fetchone()

        if not game:
            raise ValueError("Upcoming game could not be found.")

        if not game["archivist_account_id"]:
            raise ValueError(
                "This game has no registered Archivist account assigned. "
                "It cannot be started until that identity is configured."
            )

        archivist_account = db.execute(
            """
            SELECT id, is_active
            FROM player_accounts
            WHERE id = ?
            """,
            (game["archivist_account_id"],),
        ).fetchone()

        if not archivist_account or not archivist_account["is_active"]:
            raise ValueError(
                "The assigned Archivist account is unavailable or inactive."
            )

        if game["status"] != "starting" or game["started_at"]:
            raise ValueError(
                "This game is not waiting to be resumed."
            )

        enrolments = db.execute(
            """
            SELECT account_id, player_name
            FROM upcoming_game_enrolments
            WHERE upcoming_game_id = ?
            ORDER BY created_at ASC
            """,
            (upcoming_game_id,),
        ).fetchall()

        player_count = len(enrolments)

        if not 4 <= player_count <= 7:
            raise ValueError(
                "The saved roster must contain 4 to 7 players."
            )

        return {
            "ok": True,
            "game_id": upcoming_game_id,
            "title": game["title"],
            "case_id": game["case_id"],
            "start_date": game["start_date"],
            "archivist_name": game["archivist_name"],
            "archivist_account_id": game["archivist_account_id"],
            "status": "starting",
            "player_count": player_count,
            "total_with_archivist": player_count + 1,
            "enrolments": [dict(row) for row in enrolments],
        }

    finally:
        db.close()


def complete_upcoming_game_start(upcoming_game_id, token):
    """Mark a successfully generated game as started by the lock owner."""
    init_db()

    upcoming_game_id = (upcoming_game_id or "").strip()
    token = (token or "").strip()

    if not upcoming_game_id or not token:
        raise ValueError("Game ID and generation lock token are required.")

    db = _connect()

    try:
        now = _now()

        result = db.execute(
            """
            UPDATE upcoming_games
            SET status = 'started',
                started_at = ?,
                generation_lock_token = NULL,
                generation_lock_until = NULL,
                updated_at = ?
            WHERE id = ?
              AND status = 'starting'
              AND started_at IS NULL
              AND generation_lock_token = ?
            """,
            (now, now, upcoming_game_id, token),
        )

        if result.rowcount != 1:
            raise ValueError(
                "This session no longer owns the game generation lock."
            )

        db.commit()

        return {
            "ok": True,
            "game_id": upcoming_game_id,
            "status": "started",
            "started_at": now,
        }

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()



def release_failed_upcoming_game_start(upcoming_game_id):
    """Return a failed generation attempt to closed enrolment."""
    init_db()

    upcoming_game_id = (upcoming_game_id or "").strip()

    if not upcoming_game_id:
        raise ValueError("Game ID is required.")

    db = _connect()

    try:
        now = _now()

        result = db.execute(
            """
            UPDATE upcoming_games
            SET status = 'closed',
                generation_lock_token = NULL,
                generation_lock_until = NULL,
                updated_at = ?
            WHERE id = ?
              AND status = 'starting'
              AND started_at IS NULL
            """,
            (now, upcoming_game_id),
        )

        if result.rowcount != 1:
            raise ValueError(
                "This game cannot be returned to closed status."
            )

        db.commit()

        return {
            "ok": True,
            "game_id": upcoming_game_id,
            "status": "closed",
        }

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()


def record_game_scheduled_release(
    game_id,
    schedule_id,
    send_at,
    target_type,
    payload,
    account_id=None,
    release_source="automatic",
):
    """Record one scheduled release exactly once."""
    init_db()

    game_id = (game_id or "").strip()
    schedule_id = (schedule_id or "").strip()
    send_at = (send_at or "").strip()
    target_type = (target_type or "").strip()
    release_source = (release_source or "").strip()

    if not game_id or not schedule_id or not send_at:
        raise ValueError("Game, schedule ID and send time are required.")

    if target_type not in ("group", "dm"):
        raise ValueError("Release target must be group or dm.")

    if release_source not in ("automatic", "manual"):
        raise ValueError("Invalid release source.")

    if target_type == "dm":
        account_id = (account_id or "").strip()
        if not account_id:
            raise ValueError("A private release needs a recipient account.")
    elif account_id is not None:
        raise ValueError("A public release cannot have a recipient account.")

    if not isinstance(payload, dict):
        raise ValueError("Release payload must be an object.")

    payload_json = json.dumps(payload, ensure_ascii=False)
    released_at = _now()

    db = _connect()

    try:
        db.execute("BEGIN IMMEDIATE")

        game = db.execute(
            """
            SELECT status
            FROM upcoming_games
            WHERE id = ?
            """,
            (game_id,),
        ).fetchone()

        if not game or game["status"] != "started":
            raise ValueError("Only a started game can release messages.")

        if target_type == "dm":
            recipient = db.execute(
                """
                SELECT 1
                FROM upcoming_game_enrolments
                WHERE upcoming_game_id = ?
                  AND account_id = ?
                """,
                (game_id, account_id),
            ).fetchone()

            if not recipient:
                raise ValueError("Private release recipient is not enrolled.")

        cursor = db.execute(
            """
            INSERT OR IGNORE INTO game_scheduled_releases
            (
                game_id, schedule_id, send_at, target_type,
                account_id, payload_json, released_at, release_source
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                game_id,
                schedule_id,
                send_at,
                target_type,
                account_id,
                payload_json,
                released_at,
                release_source,
            ),
        )

        db.commit()

        return {
            "ok": True,
            "inserted": cursor.rowcount == 1,
        }

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()


def record_game_final_reveal(game_id, send_at, payload):
    """Atomically publish one game's final reveal and lock its scores."""
    init_db()

    game_id = (game_id or "").strip()
    send_at = (send_at or "").strip()
    schedule_id = "pub_d5_2100_final_reveal"

    if not game_id or not send_at:
        raise ValueError("Game ID and release time are required.")

    if not isinstance(payload, dict):
        raise ValueError("Final reveal payload must be an object.")

    payload_json = json.dumps(payload, ensure_ascii=False)
    db = _connect()

    try:
        db.execute("BEGIN IMMEDIATE")

        game = db.execute(
            """
            SELECT status, final_vote_locked, final_reveal_published
            FROM upcoming_games
            WHERE id = ?
            """,
            (game_id,),
        ).fetchone()

        if not game or game["status"] != "started":
            raise ValueError("This game is not active.")

        if not game["final_vote_locked"]:
            raise ValueError("Final voting must be closed first.")

        if game["final_reveal_published"]:
            existing = db.execute(
                """
                SELECT 1
                FROM game_scheduled_releases
                WHERE game_id = ? AND schedule_id = ?
                """,
                (game_id, schedule_id),
            ).fetchone()

            if not existing:
                raise ValueError("Published reveal record is missing.")

            db.commit()
            return {
                "ok": True,
                "inserted": False,
                "published": True,
            }

        cursor = db.execute(
            """
            INSERT OR IGNORE INTO game_scheduled_releases
            (
                game_id, schedule_id, send_at, target_type,
                account_id, payload_json, released_at, release_source
            )
            VALUES (?, ?, ?, 'group', NULL, ?, ?, 'automatic')
            """,
            (
                game_id,
                schedule_id,
                send_at,
                payload_json,
                _now(),
            ),
        )

        if cursor.rowcount != 1:
            raise ValueError("A conflicting final reveal record exists.")

        result = db.execute(
            """
            UPDATE upcoming_games
            SET final_reveal_published = 1,
                updated_at = ?
            WHERE id = ?
              AND status = 'started'
              AND final_vote_locked = 1
              AND final_reveal_published = 0
            """,
            (_now(), game_id),
        )

        if result.rowcount != 1:
            raise ValueError("Final reveal publication could not be locked.")

        db.commit()

        return {
            "ok": True,
            "inserted": True,
            "published": True,
        }

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()



def list_game_public_releases(game_id):
    """Return released public messages for one started game."""
    init_db()

    game_id = (game_id or "").strip()
    if not game_id:
        raise ValueError("Game ID is required.")

    db = _connect()

    try:
        game = db.execute(
            "SELECT status FROM upcoming_games WHERE id = ?",
            (game_id,),
        ).fetchone()

        if not game or game["status"] != "started":
            raise ValueError("This game is not active.")

        rows = db.execute(
            """
            SELECT schedule_id, send_at, payload_json,
                   released_at, release_source
            FROM game_scheduled_releases
            WHERE game_id = ?
              AND target_type = 'group'
            ORDER BY send_at ASC, schedule_id ASC
            """,
            (game_id,),
        ).fetchall()

        return [
            {
                "schedule_id": row["schedule_id"],
                "send_at": row["send_at"],
                "payload": json.loads(row["payload_json"]),
                "released_at": row["released_at"],
                "release_source": row["release_source"],
            }
            for row in rows
        ]

    finally:
        db.close()


def list_game_private_releases(game_id, account_id):
    """Return only private releases addressed to this player."""
    init_db()

    game_id = (game_id or "").strip()
    account_id = (account_id or "").strip()

    if not game_id or not account_id:
        raise ValueError("Game and account are required.")

    db = _connect()

    try:
        game = db.execute(
            "SELECT status FROM upcoming_games WHERE id = ?",
            (game_id,),
        ).fetchone()

        if not game or game["status"] != "started":
            raise ValueError("This game is not active.")

        enrolment = db.execute(
            """
            SELECT 1
            FROM upcoming_game_enrolments
            WHERE upcoming_game_id = ?
              AND account_id = ?
            """,
            (game_id, account_id),
        ).fetchone()

        if not enrolment:
            raise ValueError("You are not enrolled in this game.")

        rows = db.execute(
            """
            SELECT schedule_id, send_at, payload_json,
                   released_at, release_source
            FROM game_scheduled_releases
            WHERE game_id = ?
              AND target_type = 'dm'
              AND account_id = ?
            ORDER BY send_at ASC, schedule_id ASC
            """,
            (game_id, account_id),
        ).fetchall()

        return [
            {
                "schedule_id": row["schedule_id"],
                "send_at": row["send_at"],
                "payload": json.loads(row["payload_json"]),
                "released_at": row["released_at"],
                "release_source": row["release_source"],
            }
            for row in rows
        ]

    finally:
        db.close()

def list_started_game_ids():
    """Return IDs of all games currently marked as started."""
    init_db()

    db = _connect()

    try:
        rows = db.execute(
            """
            SELECT id
            FROM upcoming_games
            WHERE status = 'started'
            ORDER BY start_date ASC, id ASC
            """
        ).fetchall()

        return [row["id"] for row in rows]

    finally:
        db.close()


def list_game_release_audit(game_id):
    """Return release status for every scheduled message in a game."""
    init_db()

    game_id = (game_id or "").strip()
    if not game_id:
        raise ValueError("Game ID is required.")

    db = _connect()

    try:
        game = db.execute(
            "SELECT status FROM upcoming_games WHERE id = ?",
            (game_id,),
        ).fetchone()

        if not game or game["status"] != "started":
            raise ValueError("This game is not active.")

        rows = db.execute(
            """
            SELECT schedule_id, send_at, target_type,
                   account_id, released_at, release_source
            FROM game_scheduled_releases
            WHERE game_id = ?
            ORDER BY send_at ASC, schedule_id ASC
            """,
            (game_id,),
        ).fetchall()

        return [dict(row) for row in rows]

    finally:
        db.close()


def save_game_ability_event(game_id, account_id, player_name, event):
    """Save one ability event against the correct game and player account."""
    init_db()

    game_id = (game_id or "").strip()
    account_id = (account_id or "").strip()
    player_name = (player_name or "").strip()

    if not game_id or not account_id or not player_name:
        raise ValueError("Game, account and player details are required.")

    if not isinstance(event, dict):
        raise ValueError("Ability event must be a valid object.")

    db = _connect()

    try:
        game = db.execute(
            "SELECT status FROM upcoming_games WHERE id = ?",
            (game_id,),
        ).fetchone()

        if not game or game["status"] != "started":
            raise ValueError("This game is not active.")

        enrolment = db.execute(
            """
            SELECT 1
            FROM upcoming_game_enrolments
            WHERE upcoming_game_id = ?
              AND account_id = ?
              AND lower(player_name) = lower(?)
            """,
            (game_id, account_id, player_name),
        ).fetchone()

        if not enrolment:
            raise ValueError("This account does not own that player in this game.")

        created_at = _now()

        cursor = db.execute(
            """
            INSERT INTO game_ability_events
            (game_id, account_id, player_name, event_json, created_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                game_id,
                account_id,
                player_name,
                json.dumps(event, ensure_ascii=False),
                created_at,
            ),
        )

        db.commit()

        return {
            "id": cursor.lastrowid,
            "game_id": game_id,
            "account_id": account_id,
            "player_name": player_name,
            "event": event,
            "created_at": created_at,
        }

    finally:
        db.close()


def list_game_ability_events(game_id, account_id=None):
    """List ability events for one game, optionally limited to one account."""
    init_db()

    game_id = (game_id or "").strip()

    if not game_id:
        raise ValueError("Game ID is required.")

    db = _connect()

    try:
        game = db.execute(
            "SELECT status FROM upcoming_games WHERE id = ?",
            (game_id,),
        ).fetchone()

        if not game or game["status"] not in ("started", "completed"):
            raise ValueError("This game is not available.")

        if account_id:
            rows = db.execute(
                """
                SELECT id, account_id, player_name, event_json, created_at
                FROM game_ability_events
                WHERE game_id = ? AND account_id = ?
                ORDER BY id ASC
                """,
                (game_id, account_id),
            ).fetchall()
        else:
            rows = db.execute(
                """
                SELECT id, account_id, player_name, event_json, created_at
                FROM game_ability_events
                WHERE game_id = ?
                ORDER BY id ASC
                """,
                (game_id,),
            ).fetchall()

        return [
            {
                "id": row["id"],
                "account_id": row["account_id"],
                "player_name": row["player_name"],
                "event": json.loads(row["event_json"]),
                "created_at": row["created_at"],
            }
            for row in rows
        ]

    finally:
        db.close()


def save_game_final_vote(game_id, account_id, player_name, payload):
    """Save or replace one player's ballot for one game."""
    init_db()

    game_id = (game_id or "").strip()
    account_id = (account_id or "").strip()
    player_name = (player_name or "").strip()

    if not game_id or not account_id or not player_name:
        raise ValueError("Game, account and player name are required.")

    if not isinstance(payload, dict):
        raise ValueError("Ballot must be an object.")

    db = _connect()

    try:
        db.execute("BEGIN IMMEDIATE")

        game = db.execute(
            """
            SELECT status, final_vote_locked, final_vote_opened
            FROM upcoming_games
            WHERE id = ?
            """,
            (game_id,),
        ).fetchone()

        if not game or game["status"] != "started":
            raise ValueError("This game is not active.")

        if game["final_vote_locked"]:
            raise ValueError("Final voting is closed.")

        if not game["final_vote_opened"]:
            raise ValueError("Final voting has not opened yet.")

        enrolment = db.execute(
            """
            SELECT player_name
            FROM upcoming_game_enrolments
            WHERE upcoming_game_id = ?
              AND account_id = ?
            """,
            (game_id, account_id),
        ).fetchone()

        if not enrolment:
            raise ValueError("You are not enrolled in this game.")

        if enrolment["player_name"] != player_name:
            raise ValueError("Player identity does not match enrolment.")

        now = _now()

        db.execute(
            """
            INSERT INTO game_final_votes
            (game_id, account_id, player_name, payload_json, submitted_at)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(game_id, account_id)
            DO UPDATE SET
                player_name = excluded.player_name,
                payload_json = excluded.payload_json,
                submitted_at = excluded.submitted_at
            """,
            (
                game_id,
                account_id,
                player_name,
                json.dumps(payload, ensure_ascii=False),
                now,
            ),
        )

        db.commit()

        return {"ok": True, "submitted_at": now}

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()


def get_game_final_vote(game_id, account_id):
    """Retrieve only this player's ballot for this game."""
    init_db()

    db = _connect()

    try:
        row = db.execute(
            """
            SELECT v.player_name, v.payload_json, v.submitted_at,
                   g.final_vote_locked
            FROM game_final_votes v
            JOIN upcoming_games g ON g.id = v.game_id
            WHERE v.game_id = ? AND v.account_id = ?
            """,
            (game_id, account_id),
        ).fetchone()

        if not row:
            return None

        return {
            "player_name": row["player_name"],
            "payload": json.loads(row["payload_json"]),
            "submitted_at": row["submitted_at"],
            "locked": bool(row["final_vote_locked"]),
        }

    finally:
        db.close()


def set_game_final_vote_locked(game_id, locked):
    """Lock or unlock final voting for one started game."""
    init_db()

    db = _connect()

    try:
        result = db.execute(
            """
            UPDATE upcoming_games
            SET final_vote_locked = ?,
                updated_at = ?
            WHERE id = ? AND status = 'started'
            """,
            (int(bool(locked)), _now(), game_id),
        )

        if result.rowcount != 1:
            raise ValueError("Started game could not be found.")

        db.commit()

        return {
            "ok": True,
            "game_id": game_id,
            "locked": bool(locked),
        }

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()


def set_game_final_vote_opened(game_id):
    """Open final voting once, safely allowing scheduler retries."""
    init_db()

    db = _connect()

    try:
        db.execute("BEGIN IMMEDIATE")

        game = db.execute(
            """
            SELECT status, final_vote_opened, final_vote_locked
            FROM upcoming_games
            WHERE id = ?
            """,
            (game_id,),
        ).fetchone()

        if not game or game["status"] != "started":
            raise ValueError("Voting could not be opened for this game.")

        if game["final_vote_opened"]:
            db.commit()
            return {
                "ok": True,
                "game_id": game_id,
                "opened": True,
            }

        if game["final_vote_locked"]:
            raise ValueError("Final voting is already closed.")

        db.execute(
            """
            UPDATE upcoming_games
            SET final_vote_opened = 1,
                updated_at = ?
            WHERE id = ?
            """,
            (_now(), game_id),
        )

        db.commit()

        return {
            "ok": True,
            "game_id": game_id,
            "opened": True,
        }

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()


def get_game_final_vote_status(game_id, account_id):
    """Return this player's ballot and the game's voting lock status."""
    init_db()

    db = _connect()

    try:
        row = db.execute(
            """
            SELECT g.status, g.final_vote_locked, g.final_vote_opened,
                   v.player_name, v.payload_json, v.submitted_at
            FROM upcoming_games g
            LEFT JOIN game_final_votes v
              ON v.game_id = g.id
             AND v.account_id = ?
            WHERE g.id = ?
            """,
            (account_id, game_id),
        ).fetchone()

        if not row or row["status"] != "started":
            raise ValueError("This game is not active.")

        result = {
            "submitted": row["payload_json"] is not None,
            "opened": bool(row["final_vote_opened"]),
            "locked": bool(row["final_vote_locked"]),
        }

        if result["submitted"]:
            result.update({
                "player_name": row["player_name"],
                "payload": json.loads(row["payload_json"]),
                "submitted_at": row["submitted_at"],
            })

        return result

    finally:
        db.close()

def list_game_final_votes(game_id):
    """Return all submitted ballots belonging to one started game."""
    init_db()

    db = _connect()

    try:
        game = db.execute(
            """
            SELECT status
            FROM upcoming_games
            WHERE id = ?
            """,
            (game_id,),
        ).fetchone()

        if not game or game["status"] != "started":
            raise ValueError("This game is not active.")

        rows = db.execute(
            """
            SELECT account_id, player_name, payload_json, submitted_at
            FROM game_final_votes
            WHERE game_id = ?
            ORDER BY player_name COLLATE NOCASE
            """,
            (game_id,),
        ).fetchall()

        return [
            {
                "account_id": row["account_id"],
                "player_name": row["player_name"],
                "payload": json.loads(row["payload_json"]),
                "submitted_at": row["submitted_at"],
            }
            for row in rows
        ]

    finally:
        db.close()

def get_game_final_vote_overview(game_id):
    """Return the voting state and ballot count for one started game."""
    init_db()

    db = _connect()

    try:
        game = db.execute(
            """
            SELECT status, final_vote_opened, final_vote_locked
            FROM upcoming_games
            WHERE id = ?
            """,
            (game_id,),
        ).fetchone()

        if not game or game["status"] != "started":
            raise ValueError("This game is not active.")

        count = db.execute(
            """
            SELECT COUNT(*) AS submitted
            FROM game_final_votes
            WHERE game_id = ?
            """,
            (game_id,),
        ).fetchone()

        return {
            "game_id": game_id,
            "opened": bool(game["final_vote_opened"]),
            "locked": bool(game["final_vote_locked"]),
            "submitted": count["submitted"],
        }

    finally:
        db.close()

def get_game_final_score_state(game_id):
    """Load scoring facts and overrides for one game."""
    init_db()

    db = _connect()

    try:
        row = db.execute(
            """
            SELECT g.status, s.group_json, s.overrides_json
            FROM upcoming_games g
            LEFT JOIN game_final_score_state s
              ON s.game_id = g.id
            WHERE g.id = ?
            """,
            (game_id,),
        ).fetchone()

        if not row or row["status"] != "started":
            raise ValueError("This game is not active.")

        group = {
            "reconstructed_door2": False,
            "bonus_correct": False,
            "claimed_plant_ids": [],
            "killer_damaged": False,
            "witness_clue_used": False,
            "archivist_secret_undisclosed": False,
            "killer_motive_identified": False,
            "rumour_influenced_group": False,
        }
        overrides = {}

        if row["group_json"]:
            stored_group = json.loads(row["group_json"])
            if isinstance(stored_group, dict):
                group.update(stored_group)

        if row["overrides_json"]:
            stored_overrides = json.loads(row["overrides_json"])
            if isinstance(stored_overrides, dict):
                overrides = stored_overrides

        return {
            "game_id": game_id,
            "group": group,
            "overrides": overrides,
        }

    finally:
        db.close()



def save_game_final_score_state(game_id, group, overrides):
    """Save scoring facts for one game, including after voting closes."""
    init_db()

    if not isinstance(group, dict):
        raise ValueError("Group scoring facts must be an object.")

    if not isinstance(overrides, dict):
        raise ValueError("Scoring overrides must be an object.")

    allowed_group_keys = {
        "reconstructed_door2",
        "bonus_correct",
        "claimed_plant_ids",
        "killer_damaged",
        "witness_clue_used",
        "archivist_secret_undisclosed",
        "killer_motive_identified",
        "rumour_influenced_group",
    }

    if set(group) - allowed_group_keys:
        raise ValueError("Unknown group scoring fact.")

    for key in (
        "reconstructed_door2",
        "bonus_correct",
        "killer_damaged",
        "witness_clue_used",
        "archivist_secret_undisclosed",
        "killer_motive_identified",
        "rumour_influenced_group",
    ):
        if key in group and not isinstance(group[key], bool):
            raise ValueError(f"{key} must be true or false.")

    if "claimed_plant_ids" in group:
        if not isinstance(group["claimed_plant_ids"], list):
            raise ValueError("Claimed plant IDs must be a list.")

    
    for name, value in overrides.items():
        if not isinstance(name, str) or not name.strip():
            raise ValueError("Override player names must be valid.")

        if value is not None and not isinstance(value, bool):
            raise ValueError(
                "Scoring overrides must be true, false or null."
            )


    db = _connect()

    try:
        db.execute("BEGIN IMMEDIATE")

        row = db.execute(
            """
            SELECT g.status, g.final_reveal_published,
                   s.group_json, s.overrides_json
            FROM upcoming_games g
            LEFT JOIN game_final_score_state s
              ON s.game_id = g.id
            WHERE g.id = ?
            """,
            (game_id,),
        ).fetchone()

        if not row or row["status"] != "started":
            raise ValueError("This game is not active.")

        if row["final_reveal_published"]:
            raise ValueError("Final results have already been published.")

        current_group = {
            "reconstructed_door2": False,
            "bonus_correct": False,
            "claimed_plant_ids": [],
            "killer_damaged": False,
            "witness_clue_used": False,
            "archivist_secret_undisclosed": False,
            "killer_motive_identified": False,
            "rumour_influenced_group": False,
        }
        current_overrides = {}

        if row["group_json"]:
            stored_group = json.loads(row["group_json"])
            if isinstance(stored_group, dict):
                current_group.update(stored_group)

        if row["overrides_json"]:
            stored_overrides = json.loads(row["overrides_json"])
            if isinstance(stored_overrides, dict):
                current_overrides = stored_overrides

        current_group.update(group)
        
        for name, value in overrides.items():
            if value is None:
                current_overrides.pop(name, None)
            else:
                current_overrides[name] = value


        db.execute(
            """
            INSERT INTO game_final_score_state
            (game_id, group_json, overrides_json, updated_at)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(game_id)
            DO UPDATE SET
                group_json = excluded.group_json,
                overrides_json = excluded.overrides_json,
                updated_at = excluded.updated_at
            """,
            (
                game_id,
                json.dumps(current_group),
                json.dumps(current_overrides),
                _now(),
            ),
        )

        db.commit()

        return {
            "ok": True,
            "game_id": game_id,
            "group": current_group,
            "overrides": current_overrides,
        }

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()

def mark_game_final_reveal_published(game_id):
    """Permanently lock scoring facts after the final reveal is published."""
    init_db()

    db = _connect()

    try:
        db.execute("BEGIN IMMEDIATE")

        result = db.execute(
            """
            UPDATE upcoming_games
            SET final_reveal_published = 1,
                updated_at = ?
            WHERE id = ?
              AND status = 'started'
              AND final_vote_locked = 1
              AND final_reveal_published = 0
            """,
            (_now(), game_id),
        )

        if result.rowcount != 1:
            raise ValueError(
                "Game is not ready for final reveal publication."
            )

        db.commit()

        return {"ok": True, "game_id": game_id, "published": True}

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()

def _validated_game_soft_pressure_state(raw_json=None):
    """Load and validate the structure of saved Day 3/4 state."""

    state = {
        "suspects": {},
        "challenge": {},
        "locks": {
            "suspects": False,
            "challenge": False,
        },
        "commitments": {},
    }

    if raw_json is not None:
        try:
            stored = json.loads(raw_json)
        except (TypeError, ValueError):
            raise ValueError("Game soft-pressure state is invalid.")

        if not isinstance(stored, dict):
            raise ValueError("Game soft-pressure state is invalid.")

        state.update(stored)

    for section in ("suspects", "challenge", "commitments"):
        if not isinstance(state.get(section), dict):
            raise ValueError("Game soft-pressure state is invalid.")

    locks = state.get("locks")
    if (
        not isinstance(locks, dict)
        or any(
            not isinstance(locks.get(key), bool)
            for key in ("suspects", "challenge")
        )
    ):
        raise ValueError("Game soft-pressure state is invalid.")

    for choices in state["suspects"].values():
        if (
            not isinstance(choices, list)
            or len(choices) != 2
            or any(not isinstance(name, str) or not name.strip() for name in choices)
            or choices[0].casefold() == choices[1].casefold()
        ):
            raise ValueError("Game soft-pressure state is invalid.")

    for number in state["challenge"].values():
        if not isinstance(number, int) or isinstance(number, bool) or number < 1:
            raise ValueError("Game soft-pressure state is invalid.")

    for choices in state["commitments"].values():
        if not isinstance(choices, dict):
            raise ValueError("Game soft-pressure state is invalid.")

        if set(choices) - {"lookout_path", "double_dealer"}:
            raise ValueError("Game soft-pressure state is invalid.")

        if (
            "lookout_path" in choices
            and choices["lookout_path"] not in ("private", "shared")
        ):
            raise ValueError("Game soft-pressure state is invalid.")

        if (
            "double_dealer" in choices
            and choices["double_dealer"] not in ("a", "b")
        ):
            raise ValueError("Game soft-pressure state is invalid.")

    return state

def get_game_soft_pressure_state(game_id):
    """Load Day 3/4 state belonging only to this game."""
    init_db()

    db = _connect()

    try:
        game = db.execute(
            "SELECT status FROM upcoming_games WHERE id = ?",
            (game_id,),
        ).fetchone()

        if not game or game["status"] != "started":
            raise ValueError("This game is not active.")

        row = db.execute(
            """
            SELECT state_json
            FROM game_soft_pressure_state
            WHERE game_id = ?
            """,
            (game_id,),
        ).fetchone()

        base = {
            "suspects": {},
            "challenge": {},
            "locks": {
                "suspects": False,
                "challenge": False,
            },
            "commitments": {},
        }

        if not row:
            return base

        return _validated_game_soft_pressure_state(
            row["state_json"],
        )

    finally:
        db.close()


def update_game_soft_pressure_state(
    game_id,
    section,
    player_name=None,
    value=None,
):
    """Atomically update one game's Day 3/4 state."""
    init_db()

    if section not in (
        "suspects",
        "challenge",
        "locks",
        "commitments",
    ):
        raise ValueError("Unknown soft-pressure section.")

    if section == "locks":
        if player_name not in ("suspects", "challenge"):
            raise ValueError("Unknown lock type.")
        if not isinstance(value, bool):
            raise ValueError("Lock value must be true or false.")
    else:
        if not isinstance(player_name, str) or not player_name.strip():
            raise ValueError("Player name is required.")

        if section == "suspects":
            if (
                not isinstance(value, list)
                or len(value) != 2
                or any(
                    not isinstance(name, str) or not name.strip()
                    for name in value
                )
                or value[0].casefold() == value[1].casefold()
            ):
                raise ValueError("Two different suspect names are required.")

        elif section == "challenge":
            if (
                not isinstance(value, int)
                or isinstance(value, bool)
                or value < 1
            ):
                raise ValueError("Evidence number must be positive.")

        elif section == "commitments":
            if not isinstance(value, dict):
                raise ValueError("Commitment must be an object.")

            allowed = {
                "lookout_path",
                "double_dealer",
            }

            if set(value) - allowed:
                raise ValueError("Unknown private commitment.")

            if (
                "lookout_path" in value
                and value["lookout_path"] not in ("private", "shared")
            ):
                raise ValueError("Invalid Lookout path.")

            if (
                "double_dealer" in value
                and value["double_dealer"] not in ("a", "b")
            ):
                raise ValueError("Invalid Double-Dealer choice.")

    db = _connect()

    try:
        db.execute("BEGIN IMMEDIATE")

        game = db.execute(
            """
            SELECT status, final_reveal_published
            FROM upcoming_games
            WHERE id = ?
            """,
            (game_id,),
        ).fetchone()

        if not game or game["status"] != "started":
            raise ValueError("This game is not active.")

        if game["final_reveal_published"]:
            raise ValueError("This game's final results are published.")

        row = db.execute(
            """
            SELECT state_json
            FROM game_soft_pressure_state
            WHERE game_id = ?
            """,
            (game_id,),
        ).fetchone()

        state = _validated_game_soft_pressure_state(
            row["state_json"] if row else None
        )

        if section == "locks":
            state["locks"][player_name] = value
        elif section == "commitments":
            existing = state["commitments"].setdefault(
                player_name,
                {},
            )

            for key in value:
                if existing.get(key):
                    raise ValueError(
                        "That private choice is already sealed."
                    )

            existing.update(value)
        else:
            if state["locks"].get(section):
                raise ValueError("This game section is locked.")

            state[section][player_name] = value

        db.execute(
            """
            INSERT INTO game_soft_pressure_state
                (game_id, state_json, updated_at)
            VALUES (?, ?, ?)
            ON CONFLICT(game_id)
            DO UPDATE SET
                state_json = excluded.state_json,
                updated_at = excluded.updated_at
            """,
            (
                game_id,
                json.dumps(state, ensure_ascii=False),
                _now(),
            ),
        )

        db.commit()

        return {
            "ok": True,
            "game_id": game_id,
            "state": state,
        }

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()

class GameChatRateLimitError(Exception):
    """Raised when an account posts too frequently in a game."""


def list_game_house_chat(game_id, account_id, limit=100):
    """List chat messages for an enrolled account in one game."""
    init_db()

    db = _connect()
    try:
        access = db.execute(
            """
            SELECT g.status
            FROM upcoming_games g
            JOIN upcoming_game_enrolments e
              ON e.upcoming_game_id = g.id
            WHERE g.id = ? AND e.account_id = ?
            """,
            (game_id, account_id),
        ).fetchone()

        if not access or access["status"] != "started":
            raise ValueError("This game is not available.")

        rows = db.execute(
            """
            SELECT id, player_name, message, created_at
            FROM game_house_chat
            WHERE game_id = ?
            ORDER BY id DESC
            LIMIT ?
            """,
            (game_id, max(1, min(int(limit), 100))),
        ).fetchall()

        return [dict(row) for row in reversed(rows)]

    finally:
        db.close()

def list_game_house_chat_for_gm(game_id, limit=100):
    """List House Chat messages for the GM of one started game."""
    init_db()

    db = _connect()
    try:
        game = db.execute(
            """
            SELECT status
            FROM upcoming_games
            WHERE id = ?
            """,
            (game_id,),
        ).fetchone()

        if not game or game["status"] != "started":
            raise ValueError("This game is not active.")

        rows = db.execute(
            """
            SELECT id, player_name, message, created_at
            FROM game_house_chat
            WHERE game_id = ?
            ORDER BY id DESC
            LIMIT ?
            """,
            (game_id, max(1, min(int(limit), 100))),
        ).fetchall()

        return [dict(row) for row in reversed(rows)]

    finally:
        db.close()


def post_game_house_chat(game_id, account_id, player_name, message):
    """Post a message under the authenticated account in one game."""
    init_db()

    player_name = (player_name or "").strip()[:80]
    message = (message or "").strip()

    if not player_name or not message:
        raise ValueError("Write a message before sending.")

    if len(message) > 500:
        raise ValueError("Messages must be 500 characters or fewer.")

    db = _connect()
    try:
        db.execute("BEGIN IMMEDIATE")

        access = db.execute(
            """
            SELECT g.status, g.final_reveal_published,
                   e.player_name
            FROM upcoming_games g
            JOIN upcoming_game_enrolments e
              ON e.upcoming_game_id = g.id
            WHERE g.id = ? AND e.account_id = ?
            """,
            (game_id, account_id),
        ).fetchone()

        if not access or access["status"] != "started":
            raise ValueError("This game is not available.")

        if access["final_reveal_published"]:
            raise ValueError("This game's chat is now read-only.")

        if access["player_name"] != player_name:
            raise ValueError("Player identity does not match enrolment.")

        previous = db.execute(
            """
            SELECT created_at
            FROM game_house_chat
            WHERE game_id = ? AND account_id = ?
            ORDER BY id DESC
            LIMIT 1
            """,
            (game_id, account_id),
        ).fetchone()

        now_dt = datetime.now(timezone.utc)

        if previous:
            previous_dt = datetime.fromisoformat(
                previous["created_at"]
            )
            if (now_dt - previous_dt).total_seconds() < 2:
                raise GameChatRateLimitError(
                    "Please wait a moment before sending another message."
                )

        created_at = now_dt.isoformat()

        cursor = db.execute(
            """
            INSERT INTO game_house_chat
                (game_id, account_id, player_name, message, created_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                game_id,
                account_id,
                player_name,
                message,
                created_at,
            ),
        )

        db.commit()

        row = db.execute(
            """
            SELECT id, player_name, message, created_at
            FROM game_house_chat
            WHERE id = ?
            """,
            (cursor.lastrowid,),
        ).fetchone()

        return dict(row)

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()
def publish_game_announcement(game_id, message, author="THE HOUSE"):
    """Publish an official announcement to one started game."""
    init_db()

    game_id = (game_id or "").strip()
    message = (message or "").strip()
    author = (author or "THE HOUSE").strip()[:80]

    if not game_id:
        raise ValueError("Game ID is required.")

    if not message:
        raise ValueError("Write an announcement first.")

    if len(message) > 1000:
        raise ValueError("Announcements must be 1000 characters or fewer.")

    announcement_id = str(uuid.uuid4())
    published_at = _now()

    payload = {
        "id": announcement_id,
        "message": message,
        "author": author,
        "created_at": published_at,
    }

    db = _connect()
    try:
        db.execute("BEGIN IMMEDIATE")

        game = db.execute(
            """
            SELECT status
            FROM upcoming_games
            WHERE id = ?
            """,
            (game_id,),
        ).fetchone()

        if not game or game["status"] != "started":
            raise ValueError("This game is not active.")

        db.execute(
            """
            INSERT INTO game_announcements
                (game_id, announcement_id, payload_json, published_at)
            VALUES (?, ?, ?, ?)
            """,
            (
                game_id,
                announcement_id,
                json.dumps(payload, ensure_ascii=False),
                published_at,
            ),
        )

        db.commit()
        return payload

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()


def list_game_announcements(game_id, limit=30):
    """List official announcements for one started game."""
    init_db()

    db = _connect()
    try:
        game = db.execute(
            """
            SELECT status
            FROM upcoming_games
            WHERE id = ?
            """,
            (game_id,),
        ).fetchone()

        if not game or game["status"] != "started":
            raise ValueError("This game is not active.")

        rows = db.execute(
            """
            SELECT payload_json
            FROM game_announcements
            WHERE game_id = ?
            ORDER BY published_at DESC
            LIMIT ?
            """,
            (game_id, max(1, min(int(limit), 100))),
        ).fetchall()

        return [
            json.loads(row["payload_json"])
            for row in reversed(rows)
        ]

    finally:
        db.close()

def list_game_evidence_notes(game_id, account_id):
    """List private evidence assessments for one account in one game."""
    init_db()

    db = _connect()
    try:
        access = db.execute(
            """
            SELECT g.status
            FROM upcoming_games g
            JOIN upcoming_game_enrolments e
              ON e.upcoming_game_id = g.id
            WHERE g.id = ? AND e.account_id = ?
            """,
            (game_id, account_id),
        ).fetchone()

        if not access or access["status"] != "started":
            raise ValueError("This game is not available.")

        rows = db.execute(
            """
            SELECT evidence_key, status, note
            FROM game_evidence_notes
            WHERE game_id = ? AND account_id = ?
            """,
            (game_id, account_id),
        ).fetchall()

        return {
            row["evidence_key"]: {
                "status": row["status"],
                "note": row["note"],
            }
            for row in rows
        }

    finally:
        db.close()


def save_game_evidence_note(
    game_id, account_id, evidence_key, status, note
):
    """Save one private evidence assessment for one account and game."""
    init_db()

    if status not in ("unmarked", "trusted", "uncertain", "disputed"):
        raise ValueError("Invalid evidence assessment.")

    evidence_key = str(evidence_key or "").strip()
    if not evidence_key or len(evidence_key) > 200:
        raise ValueError("Invalid evidence item.")

    if not isinstance(note, str):
        raise ValueError("Evidence note must be text.")

    note = note[:2000]

    db = _connect()
    try:
        db.execute("BEGIN IMMEDIATE")

        access = db.execute(
            """
            SELECT g.status
            FROM upcoming_games g
            JOIN upcoming_game_enrolments e
              ON e.upcoming_game_id = g.id
            WHERE g.id = ? AND e.account_id = ?
            """,
            (game_id, account_id),
        ).fetchone()

        if not access or access["status"] != "started":
            raise ValueError("This game is not available.")

        db.execute(
            """
            INSERT INTO game_evidence_notes
                (game_id, account_id, evidence_key,
                 status, note, updated_at)
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(game_id, account_id, evidence_key)
            DO UPDATE SET
                status = excluded.status,
                note = excluded.note,
                updated_at = excluded.updated_at
            """,
            (
                game_id,
                account_id,
                evidence_key,
                status,
                note,
                _now(),
            ),
        )

        db.commit()
        return {"ok": True}

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()

def list_game_notebook_notes(game_id, account_id):
    """List private notebook notes while the game is active."""
    init_db()

    db = _connect()
    try:
        access = db.execute(
            """
            SELECT g.status
            FROM upcoming_games g
            JOIN upcoming_game_enrolments e
              ON e.upcoming_game_id = g.id
            WHERE g.id = ? AND e.account_id = ?
            """,
            (game_id, account_id),
        ).fetchone()

        if not access or access["status"] != "started":
            raise ValueError("This game is not available.")

        row = db.execute(
            """
            SELECT notes_json
            FROM game_notebook_notes
            WHERE game_id = ? AND account_id = ?
            """,
            (game_id, account_id),
        ).fetchone()

        return json.loads(row["notes_json"]) if row else []

    finally:
        db.close()


def save_game_notebook_notes(game_id, account_id, notes):
    """Replace the private notebook for one account and game."""
    init_db()

    if not isinstance(notes, list) or len(notes) > 100:
        raise ValueError("Invalid notebook.")

    clean_notes = []
    seen_ids = set()

    for note in notes:
        if not isinstance(note, dict):
            raise ValueError("Invalid notebook entry.")

        note_id = str(note.get("id") or "").strip()
        title = note.get("title", "")
        body = note.get("body", "")

        if (
            not note_id
            or len(note_id) > 100
            or note_id in seen_ids
            or not isinstance(title, str)
            or not isinstance(body, str)
            or len(title) > 200
            or len(body) > 5000
        ):
            raise ValueError("Invalid notebook entry.")

        seen_ids.add(note_id)

        if not title.strip() and not body.strip():
            continue

        clean_notes.append({
            "id": note_id,
            "title": title.strip() or "Untitled",
            "body": body,
        })

    db = _connect()
    try:
        db.execute("BEGIN IMMEDIATE")

        access = db.execute(
            """
            SELECT g.status
            FROM upcoming_games g
            JOIN upcoming_game_enrolments e
              ON e.upcoming_game_id = g.id
            WHERE g.id = ? AND e.account_id = ?
            """,
            (game_id, account_id),
        ).fetchone()

        if not access or access["status"] != "started":
            raise ValueError("This game is not available.")

        db.execute(
            """
            INSERT INTO game_notebook_notes
                (game_id, account_id, notes_json, updated_at)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(game_id, account_id)
            DO UPDATE SET
                notes_json = excluded.notes_json,
                updated_at = excluded.updated_at
            """,
            (
                game_id,
                account_id,
                json.dumps(clean_notes, ensure_ascii=False),
                _now(),
            ),
        )

        db.commit()
        return {"ok": True}

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()

def submit_game_office_hour(
    game_id, account_id, player_name, question, daily_limit=2
):
    """Save a player's Archivist question against their account and game."""
    init_db()

    question = (question or "").strip()
    if not question or len(question) > 800:
        raise ValueError("Write a question of up to 800 characters.")

    db = _connect()
    try:
        db.execute("BEGIN IMMEDIATE")

        access = db.execute(
            """
            SELECT g.status, e.player_name
            FROM upcoming_games g
            JOIN upcoming_game_enrolments e
              ON e.upcoming_game_id = g.id
            WHERE g.id = ? AND e.account_id = ?
            """,
            (game_id, account_id),
        ).fetchone()

        if not access or access["status"] != "started":
            raise ValueError("This game is not available.")

        today = _now()[:10]
        used = db.execute(
            """
            SELECT COUNT(*) AS total
            FROM game_office_hours
            WHERE game_id = ? AND account_id = ?
              AND substr(created_at, 1, 10) = ?
            """,
            (game_id, account_id, today),
        ).fetchone()["total"]

        if used >= daily_limit:
            raise ValueError(
                "No Archivist questions left today."
            )

        payload = {
            "player": access["player_name"],
            "question": question,
            "status": "pending",
            "answer": None,
            "answered_at": None,
        }

        cursor = db.execute(
            """
            INSERT INTO game_office_hours
                (game_id, account_id, player_name,
                 payload_json, created_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                game_id,
                account_id,
                access["player_name"],
                json.dumps(payload),
                _now(),
            ),
        )

        db.commit()
        payload["id"] = cursor.lastrowid
        payload["at"] = _now()
        return {
            "ok": True,
            "remaining": daily_limit - used - 1,
            "question": payload,
        }

    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def list_game_office_hours_for_gm(game_id, owner_account_id):
    """List correspondence for the Owner's active game."""
    init_db()
    db = _connect()
    try:
        game = db.execute(
            """
            SELECT id FROM upcoming_games
            WHERE id = ? AND archivist_account_id = ?
              AND status = 'started'
            """,
            (game_id, owner_account_id),
        ).fetchone()

        if not game:
            raise ValueError("This active game is not available.")

        rows = db.execute(
            """
            SELECT id, player_name, payload_json, created_at
            FROM game_office_hours
            WHERE game_id = ?
            ORDER BY id DESC
            """,
            (game_id,),
        ).fetchall()

        questions = []
        for row in rows:
            item = json.loads(row["payload_json"])
            item["id"] = row["id"]
            item["player"] = row["player_name"]
            item["at"] = row["created_at"]
            questions.append(item)

        return {"ok": True, "questions": questions}

    finally:
        db.close()


def answer_game_office_hour(
    game_id, owner_account_id, question_id, answer
):
    """Save the Archivist's reply without changing correspondence history."""
    init_db()

    answer = (answer or "").strip()
    if not answer or len(answer) > 2000:
        raise ValueError("Write a reply of up to 2000 characters.")

    db = _connect()
    try:
        db.execute("BEGIN IMMEDIATE")

        game = db.execute(
            """
            SELECT id FROM upcoming_games
            WHERE id = ? AND archivist_account_id = ?
              AND status = 'started'
            """,
            (game_id, owner_account_id),
        ).fetchone()

        if not game:
            raise ValueError("This active game is not available.")

        row = db.execute(
            """
            SELECT payload_json FROM game_office_hours
            WHERE id = ? AND game_id = ?
            """,
            (question_id, game_id),
        ).fetchone()

        if not row:
            raise ValueError("Correspondence not found.")

        payload = json.loads(row["payload_json"])
        payload["status"] = "answered"
        payload["answer"] = answer
        payload["answered_at"] = _now()

        db.execute(
            """
            UPDATE game_office_hours
            SET payload_json = ?
            WHERE id = ? AND game_id = ?
            """,
            (json.dumps(payload), question_id, game_id),
        )

        db.commit()
        return {"ok": True, "question": payload}

    except Exception:
        db.rollback()
        raise
    finally:
        db.close()

def list_game_office_hours_for_player(
    game_id, account_id, daily_limit=2
):
    """List one player's office-hours history for one game."""
    init_db()
    db = _connect()
    try:
        today = _now()[:10]

        rows = db.execute(
            """
            SELECT id, player_name, payload_json, created_at
            FROM game_office_hours
            WHERE game_id = ? AND account_id = ?
            ORDER BY id DESC
            """,
            (game_id, account_id),
        ).fetchall()

        history = []
        used_today = 0

        for row in rows:
            item = json.loads(row["payload_json"])
            item["id"] = row["id"]
            item["player"] = row["player_name"]
            item["at"] = row["created_at"]

            if row["created_at"][:10] == today:
                used_today += 1

            history.append(item)

        return {
            "ok": True,
            "remaining": max(0, daily_limit - used_today),
            "max": daily_limit,
            "history": history,
        }

    finally:
        db.close()







