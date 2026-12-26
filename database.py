"""SQLite database initialization and helpers."""

from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Any, Iterator

from .config import DB_PATH


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(str(DB_PATH), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA foreign_keys=ON;")
    return conn


@contextmanager
def db_session() -> Iterator[sqlite3.Connection]:
    conn = get_connection()
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def rows_to_dicts(rows: list[sqlite3.Row]) -> list[dict[str, Any]]:
    return [dict(r) for r in rows]


def init_db() -> None:
    with db_session() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL,
                full_name TEXT NOT NULL,
                email TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                role TEXT NOT NULL,
                airport_code TEXT,
                designation TEXT NOT NULL,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS airports (
                code TEXT PRIMARY KEY,
                iata TEXT NOT NULL,
                name TEXT NOT NULL,
                city TEXT NOT NULL,
                region TEXT NOT NULL,
                category TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS projects (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                project_code TEXT UNIQUE NOT NULL,
                title TEXT NOT NULL,
                airport_code TEXT NOT NULL,
                license_type TEXT NOT NULL,
                status TEXT NOT NULL,
                priority TEXT NOT NULL DEFAULT 'MEDIUM',
                description TEXT NOT NULL,
                owner_id INTEGER NOT NULL,
                owner_name TEXT NOT NULL,
                target_date TEXT,
                license_expiry_date TEXT,
                compliance_score INTEGER NOT NULL DEFAULT 0,
                tags TEXT NOT NULL DEFAULT '[]',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                FOREIGN KEY (airport_code) REFERENCES airports(code),
                FOREIGN KEY (owner_id) REFERENCES users(id)
            );

            CREATE TABLE IF NOT EXISTS documents (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                doc_code TEXT UNIQUE NOT NULL,
                project_id INTEGER,
                airport_code TEXT NOT NULL,
                title TEXT NOT NULL,
                category TEXT NOT NULL,
                source_type TEXT NOT NULL DEFAULT 'OFFICER_UPLOAD',
                description TEXT NOT NULL,
                extracted_text TEXT NOT NULL DEFAULT '',
                tags TEXT NOT NULL DEFAULT '[]',
                file_name TEXT NOT NULL,
                stored_name TEXT NOT NULL,
                mime_type TEXT NOT NULL,
                file_size INTEGER NOT NULL,
                sha256_hash TEXT NOT NULL,
                version INTEGER NOT NULL DEFAULT 1,
                status TEXT NOT NULL DEFAULT 'SUBMITTED',
                expiry_date TEXT,
                uploaded_by INTEGER NOT NULL,
                uploaded_by_name TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE SET NULL,
                FOREIGN KEY (airport_code) REFERENCES airports(code),
                FOREIGN KEY (uploaded_by) REFERENCES users(id)
            );

            CREATE TABLE IF NOT EXISTS source_records (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                source_type TEXT NOT NULL,
                external_ref TEXT UNIQUE NOT NULL,
                airport_code TEXT NOT NULL,
                title TEXT NOT NULL,
                summary TEXT NOT NULL,
                content TEXT NOT NULL,
                metadata_json TEXT NOT NULL DEFAULT '{}',
                tags TEXT NOT NULL DEFAULT '[]',
                record_date TEXT NOT NULL,
                content_hash TEXT NOT NULL,
                ingested_at TEXT NOT NULL,
                sync_batch TEXT NOT NULL DEFAULT 'INITIAL'
            );

            CREATE TABLE IF NOT EXISTS project_source_links (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                project_id INTEGER NOT NULL,
                source_record_id INTEGER NOT NULL,
                link_type TEXT NOT NULL DEFAULT 'AUTO',
                confidence REAL NOT NULL DEFAULT 0.0,
                matched_terms TEXT NOT NULL DEFAULT '[]',
                linked_by TEXT NOT NULL,
                linked_at TEXT NOT NULL,
                UNIQUE(project_id, source_record_id),
                FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE CASCADE,
                FOREIGN KEY (source_record_id) REFERENCES source_records(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS approvals (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                entity_type TEXT NOT NULL,
                entity_id INTEGER NOT NULL,
                project_id INTEGER,
                stage TEXT NOT NULL,
                from_status TEXT NOT NULL,
                to_status TEXT NOT NULL,
                decision TEXT NOT NULL,
                remarks TEXT NOT NULL DEFAULT '',
                actor_id INTEGER NOT NULL,
                actor_name TEXT NOT NULL,
                actor_role TEXT NOT NULL,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS suggestions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                suggestion_code TEXT UNIQUE NOT NULL,
                project_id INTEGER,
                document_id INTEGER,
                title TEXT NOT NULL,
                category TEXT NOT NULL,
                priority TEXT NOT NULL DEFAULT 'MEDIUM',
                body TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'OPEN',
                author_id INTEGER NOT NULL,
                author_name TEXT NOT NULL,
                author_role TEXT NOT NULL,
                upvotes INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE SET NULL,
                FOREIGN KEY (document_id) REFERENCES documents(id) ON DELETE SET NULL,
                FOREIGN KEY (author_id) REFERENCES users(id)
            );

            CREATE TABLE IF NOT EXISTS suggestion_comments (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                suggestion_id INTEGER NOT NULL,
                author_id INTEGER NOT NULL,
                author_name TEXT NOT NULL,
                author_role TEXT NOT NULL,
                body TEXT NOT NULL,
                created_at TEXT NOT NULL,
                FOREIGN KEY (suggestion_id) REFERENCES suggestions(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS notifications (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                recipient_role TEXT,
                recipient_user_id INTEGER,
                title TEXT NOT NULL,
                message TEXT NOT NULL,
                severity TEXT NOT NULL DEFAULT 'INFO',
                entity_type TEXT,
                entity_id INTEGER,
                is_read INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS connector_status (
                source_type TEXT PRIMARY KEY,
                display_name TEXT NOT NULL,
                endpoint_label TEXT NOT NULL,
                status TEXT NOT NULL,
                last_sync_at TEXT,
                records_count INTEGER NOT NULL DEFAULT 0,
                sync_notes TEXT NOT NULL DEFAULT ''
            );

            CREATE TABLE IF NOT EXISTS blockchain_ledger (
                block_index INTEGER PRIMARY KEY,
                timestamp TEXT NOT NULL,
                actor TEXT NOT NULL,
                role TEXT NOT NULL,
                action_type TEXT NOT NULL,
                project_code TEXT,
                entity_type TEXT NOT NULL,
                entity_id TEXT NOT NULL,
                summary TEXT NOT NULL,
                payload_json TEXT NOT NULL,
                payload_hash TEXT NOT NULL,
                merkle_root TEXT NOT NULL,
                previous_hash TEXT NOT NULL,
                nonce INTEGER NOT NULL,
                authority_signature TEXT NOT NULL,
                block_hash TEXT NOT NULL
            );

            CREATE INDEX IF NOT EXISTS idx_docs_project ON documents(project_id);
            CREATE INDEX IF NOT EXISTS idx_docs_airport ON documents(airport_code);
            CREATE INDEX IF NOT EXISTS idx_source_type ON source_records(source_type);
            CREATE INDEX IF NOT EXISTS idx_source_airport ON source_records(airport_code);
            CREATE INDEX IF NOT EXISTS idx_links_project ON project_source_links(project_id);
            CREATE INDEX IF NOT EXISTS idx_approvals_entity ON approvals(entity_type, entity_id);
            CREATE INDEX IF NOT EXISTS idx_chain_project ON blockchain_ledger(project_code);
            """
        )


def json_dumps(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def json_loads(raw: str | None, default: Any = None) -> Any:
    if not raw:
        return default
    try:
        return json.loads(raw)
    except (ValueError, TypeError):
        return default
