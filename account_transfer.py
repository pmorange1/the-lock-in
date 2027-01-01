import hmac
import os
import sqlite3

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import HTMLResponse

from account_store import DB_PATH

router = APIRouter()

ACCOUNT_COLUMNS = (
    "id",
    "email",
    "email_normalized",
    "password_hash",
    "password_salt",
    "created_at",
    "updated_at",
    "is_active",
    "session_version",
    "must_change_password",
)


@router.get("/account-transfer", response_class=HTMLResponse)
def account_transfer_page():
    return """
    <!doctype html>
    <html>
    <head>
      <meta name="viewport" content="width=device-width, initial-scale=1">
      <title>Account Recovery</title>
    </head>
    <body style="font-family:Arial;max-width:600px;margin:40px auto;padding:16px">
      <h2>Account Recovery — Staging</h2>
      <p>Select the account export file from Production.</p>
      <input id="file" type="file" accept=".json,application/json">
      <p>Enter the temporary transfer secret:</p>
      <input id="secret" type="password" style="width:100%;padding:10px">
      <p><button onclick="transfer()">Import accounts</button></p>
      <pre id="result"></pre>
      <script>
      async function transfer() {
        const file = document.getElementById("file").files[0];
        const secret = document.getElementById("secret").value;
        const result = document.getElementById("result");

        if (!file || !secret) {
          result.textContent = "Select the file and enter the secret.";
          return;
        }

        try {
          const payload = JSON.parse(await file.text());
          const response = await fetch("/api/account-transfer/import", {
            method: "POST",
            headers: {
              "Content-Type": "application/json",
              "X-Account-Transfer-Secret": secret
            },
            body: JSON.stringify(payload)
          });

          const data = await response.json();
          result.textContent = response.ok
            ? "Import successful. Accounts: " + data.accounts_imported
            : "Import failed: " + (data.detail || "Unknown error");
        } catch (error) {
          result.textContent = "Could not read the file or complete the import.";
        }
      }
      </script>
    </body>
    </html>
    """


@router.post("/api/account-transfer/import")
async def import_accounts(request: Request):
    configured_secret = os.environ.get(
        "ACCOUNT_TRANSFER_SECRET", ""
    )
    supplied_secret = request.headers.get(
        "X-Account-Transfer-Secret", ""
    )

    if (
        not configured_secret
        or not supplied_secret
        or not hmac.compare_digest(
            configured_secret, supplied_secret
        )
    ):
        raise HTTPException(403, "Transfer not authorised.")

    try:
        payload = await request.json()
    except Exception:
        raise HTTPException(400, "Invalid transfer file.")

    if not isinstance(payload, dict) or payload.get("version") != 1:
        raise HTTPException(400, "Unsupported transfer format.")

    accounts = payload.get("accounts")
    owners = payload.get("owners")

    if not isinstance(accounts, list) or len(accounts) != 7:
        raise HTTPException(400, "Expected exactly seven accounts.")

    if not isinstance(owners, list) or not owners:
        raise HTTPException(400, "Owner permissions are missing.")

    account_ids = set()

    for account in accounts:
        if not isinstance(account, dict):
            raise HTTPException(400, "Invalid account record.")

        if set(account) != set(ACCOUNT_COLUMNS):
            raise HTTPException(400, "Account fields do not match.")

        for field in ACCOUNT_COLUMNS:
            if field in (
                "is_active",
                "session_version",
                "must_change_password",
            ):
                if not isinstance(account[field], int):
                    raise HTTPException(400, "Invalid account data.")
            elif not isinstance(account[field], str) or not account[field]:
                raise HTTPException(400, "Invalid account data.")

        if account["id"] in account_ids:
            raise HTTPException(400, "Duplicate account record.")

        account_ids.add(account["id"])

    owner_ids = set()

    for owner in owners:
        if (
            not isinstance(owner, dict)
            or set(owner) != {"account_id", "granted_at"}
            or owner.get("account_id") not in account_ids
            or not isinstance(owner.get("granted_at"), str)
            or not owner["granted_at"]
        ):
            raise HTTPException(400, "Invalid Owner permission.")

        if owner["account_id"] in owner_ids:
            raise HTTPException(400, "Duplicate Owner permission.")

        owner_ids.add(owner["account_id"])

    db = sqlite3.connect(str(DB_PATH), timeout=20)
    try:
        db.execute("PRAGMA foreign_keys = ON")
        db.execute("BEGIN IMMEDIATE")

        existing = db.execute(
            "SELECT COUNT(*) FROM player_accounts"
        ).fetchone()[0]

        if existing != 0:
            raise HTTPException(
                409, "Staging already contains accounts. Nothing imported."
            )

        db.executemany(
            """
            INSERT INTO player_accounts (
                id, email, email_normalized, password_hash,
                password_salt, created_at, updated_at, is_active,
                session_version, must_change_password
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [
                tuple(account[column] for column in ACCOUNT_COLUMNS)
                for account in accounts
            ],
        )

        db.executemany(
            """
            INSERT INTO owner_accounts (account_id, granted_at)
            VALUES (?, ?)
            """,
            [
                (owner["account_id"], owner["granted_at"])
                for owner in owners
            ],
        )

        db.commit()

        return {
            "ok": True,
            "accounts_imported": len(accounts),
            "owners_imported": len(owners),
        }

    except HTTPException:
        db.rollback()
        raise
    except sqlite3.Error:
        db.rollback()
        raise HTTPException(500, "Database import failed.")
    finally:
        db.close()
