"""Tamper-evident permissioned SHA-256 blockchain ledger for Airport Licensing KMS.

Each critical event (project creation, officer document upload, source ingestion/link,
approval transition, suggestion milestone) is sealed into a chained block containing:
- canonicalized payload JSON + SHA-256 payload digest
- Merkle root computed over block event leaves (metadata + payload hash + entity ref)
- previous_hash linking to the preceding block
- lightweight Proof-of-Work nonce (configurable difficulty)
- HMAC-SHA256 authority node signature for permissioned provenance
- block_hash sealing the entire header
"""

from __future__ import annotations

import hashlib
import hmac
import sqlite3
from pathlib import Path
from typing import Any

from .config import BLOCKCHAIN_DIFFICULTY, CHAIN_HMAC_KEY, UPLOADS_DIR
from .database import db_session, json_dumps, json_loads, utc_now_iso

GENESIS_PREV_HASH = "0" * 64


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def compute_merkle_root(leaves: list[str]) -> str:
    if not leaves:
        return sha256_text("EMPTY_TREE")
    level = [sha256_text(leaf) for leaf in leaves]
    while len(level) > 1:
        next_level: list[str] = []
        for idx in range(0, len(level), 2):
            left = level[idx]
            right = level[idx + 1] if idx + 1 < len(level) else left
            next_level.append(sha256_text(left + right))
        level = next_level
    return level[0]


def _authority_sign(header_digest: str) -> str:
    return hmac.new(CHAIN_HMAC_KEY.encode("utf-8"), header_digest.encode("utf-8"), hashlib.sha256).hexdigest()


def _compute_block_hash(
    block_index: int,
    timestamp: str,
    actor: str,
    role: str,
    action_type: str,
    project_code: str | None,
    entity_type: str,
    entity_id: str,
    payload_hash: str,
    merkle_root: str,
    previous_hash: str,
    nonce: int,
) -> str:
    header = "|".join(
        [
            str(block_index),
            timestamp,
            actor,
            role,
            action_type,
            project_code or "",
            entity_type,
            entity_id,
            payload_hash,
            merkle_root,
            previous_hash,
            str(nonce),
        ]
    )
    return sha256_text(header)


def _mine_block(
    block_index: int,
    timestamp: str,
    actor: str,
    role: str,
    action_type: str,
    project_code: str | None,
    entity_type: str,
    entity_id: str,
    payload_hash: str,
    merkle_root: str,
    previous_hash: str,
) -> tuple[int, str, str]:
    target = "0" * BLOCKCHAIN_DIFFICULTY
    nonce = 0
    while True:
        candidate = _compute_block_hash(
            block_index, timestamp, actor, role, action_type, project_code,
            entity_type, entity_id, payload_hash, merkle_root, previous_hash, nonce,
        )
        if candidate.startswith(target):
            return nonce, candidate, _authority_sign(candidate)
        nonce += 1


def _append_block_in_conn(
    conn: sqlite3.Connection,
    *,
    actor: str,
    role: str,
    action_type: str,
    entity_type: str,
    entity_id: str | int,
    summary: str,
    payload: dict[str, Any],
    project_code: str | None = None,
    timestamp: str | None = None,
) -> dict[str, Any]:
    last_row = conn.execute(
        "SELECT block_index, block_hash FROM blockchain_ledger ORDER BY block_index DESC LIMIT 1"
    ).fetchone()
    if last_row:
        block_index = int(last_row["block_index"]) + 1
        previous_hash = str(last_row["block_hash"])
    else:
        block_index = 0
        previous_hash = GENESIS_PREV_HASH

    ts = timestamp or utc_now_iso()
    entity_id_str = str(entity_id)
    payload_json = json_dumps(payload)
    payload_hash = sha256_text(payload_json)
    merkle_leaves = [
        f"action:{action_type}",
        f"actor:{actor}:{role}",
        f"entity:{entity_type}:{entity_id_str}",
        f"project:{project_code or 'GLOBAL'}",
        f"payload:{payload_hash}",
    ]
    merkle_root = compute_merkle_root(merkle_leaves)
    nonce, block_hash, signature = _mine_block(
        block_index, ts, actor, role, action_type, project_code,
        entity_type, entity_id_str, payload_hash, merkle_root, previous_hash,
    )

    conn.execute(
        """
        INSERT INTO blockchain_ledger (
            block_index, timestamp, actor, role, action_type, project_code,
            entity_type, entity_id, summary, payload_json, payload_hash,
            merkle_root, previous_hash, nonce, authority_signature, block_hash
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            block_index, ts, actor, role, action_type, project_code,
            entity_type, entity_id_str, summary, payload_json, payload_hash,
            merkle_root, previous_hash, nonce, signature, block_hash,
        ),
    )
    return {
        "block_index": block_index,
        "timestamp": ts,
        "actor": actor,
        "role": role,
        "action_type": action_type,
        "project_code": project_code,
        "entity_type": entity_type,
        "entity_id": entity_id_str,
        "summary": summary,
        "payload_hash": payload_hash,
        "merkle_root": merkle_root,
        "previous_hash": previous_hash,
        "nonce": nonce,
        "authority_signature": signature,
        "block_hash": block_hash,
    }


def ensure_genesis_block() -> None:
    with db_session() as conn:
        row = conn.execute("SELECT COUNT(*) AS cnt FROM blockchain_ledger").fetchone()
        if int(row["cnt"]) == 0:
            _append_block_in_conn(
                conn,
                actor="SYSTEM_GENESIS_NODE",
                role="admin",
                action_type="GENESIS",
                entity_type="SYSTEM",
                entity_id="CHAIN-ROOT",
                summary="Genesis block initialized for Airport Licensing Blockchain KMS",
                payload={
                    "network": "AAI-DGCA-LICENSING-PERMISSIONED-CHAIN",
                    "consensus": "PoA-HMAC-SHA256 + Light-PoW",
                    "difficulty": BLOCKCHAIN_DIFFICULTY,
                    "data_sources": ["SAP", "EMAIL", "EOFFICE", "SCAN_DOC", "DATABASE"],
                },
                project_code="GLOBAL",
            )


def record_event(
    *,
    actor: str,
    role: str,
    action_type: str,
    entity_type: str,
    entity_id: str | int,
    summary: str,
    payload: dict[str, Any],
    project_code: str | None = None,
    conn: sqlite3.Connection | None = None,
    timestamp: str | None = None,
) -> dict[str, Any]:
    if conn is not None:
        return _append_block_in_conn(
            conn,
            actor=actor,
            role=role,
            action_type=action_type,
            entity_type=entity_type,
            entity_id=entity_id,
            summary=summary,
            payload=payload,
            project_code=project_code,
            timestamp=timestamp,
        )
    with db_session() as new_conn:
        return _append_block_in_conn(
            new_conn,
            actor=actor,
            role=role,
            action_type=action_type,
            entity_type=entity_type,
            entity_id=entity_id,
            summary=summary,
            payload=payload,
            project_code=project_code,
            timestamp=timestamp,
        )


def verify_chain(include_file_checks: bool = True) -> dict[str, Any]:
    """Recompute every hash, Merkle root, linkage, signature, and uploaded file digest."""
    issues: list[dict[str, Any]] = []
    file_checks: list[dict[str, Any]] = []

    with db_session() as conn:
        blocks = conn.execute("SELECT * FROM blockchain_ledger ORDER BY block_index ASC").fetchall()
        docs = conn.execute(
            "SELECT id, doc_code, title, stored_name, sha256_hash FROM documents"
        ).fetchall() if include_file_checks else []

    expected_prev = GENESIS_PREV_HASH
    for idx, row in enumerate(blocks):
        b = dict(row)
        block_issues: list[str] = []

        if int(b["block_index"]) != idx:
            block_issues.append(f"Sequence mismatch: expected index {idx}, got {b['block_index']}")
        if b["previous_hash"] != expected_prev:
            block_issues.append("Previous hash link broken")

        recomputed_payload_hash = sha256_text(b["payload_json"])
        if recomputed_payload_hash != b["payload_hash"]:
            block_issues.append("Payload JSON digest mismatch (data tampered)")

        leaves = [
            f"action:{b['action_type']}",
            f"actor:{b['actor']}:{b['role']}",
            f"entity:{b['entity_type']}:{b['entity_id']}",
            f"project:{b['project_code'] or 'GLOBAL'}",
            f"payload:{b['payload_hash']}",
        ]
        recomputed_merkle = compute_merkle_root(leaves)
        if recomputed_merkle != b["merkle_root"]:
            block_issues.append("Merkle root mismatch")

        recomputed_hash = _compute_block_hash(
            int(b["block_index"]),
            b["timestamp"],
            b["actor"],
            b["role"],
            b["action_type"],
            b["project_code"],
            b["entity_type"],
            b["entity_id"],
            b["payload_hash"],
            b["merkle_root"],
            b["previous_hash"],
            int(b["nonce"]),
        )
        if recomputed_hash != b["block_hash"]:
            block_issues.append("Block header hash invalid")
        if not recomputed_hash.startswith("0" * BLOCKCHAIN_DIFFICULTY):
            block_issues.append("Proof-of-Work difficulty target not met")

        expected_sig = _authority_sign(b["block_hash"])
        if not hmac.compare_digest(expected_sig, b["authority_signature"]):
            block_issues.append("Authority node HMAC signature invalid")

        if block_issues:
            issues.append({
                "block_index": b["block_index"],
                "action_type": b["action_type"],
                "entity_id": b["entity_id"],
                "problems": block_issues,
            })

        expected_prev = b["block_hash"]

    tampered_files = 0
    for doc in docs:
        file_path = UPLOADS_DIR / doc["stored_name"]
        if not file_path.exists():
            tampered_files += 1
            file_checks.append({
                "doc_code": doc["doc_code"],
                "title": doc["title"],
                "status": "MISSING",
                "expected_hash": doc["sha256_hash"],
                "actual_hash": None,
            })
        else:
            actual_hash = sha256_file(file_path)
            ok = hmac.compare_digest(actual_hash, doc["sha256_hash"])
            if not ok:
                tampered_files += 1
            file_checks.append({
                "doc_code": doc["doc_code"],
                "title": doc["title"],
                "status": "VERIFIED" if ok else "TAMPERED",
                "expected_hash": doc["sha256_hash"],
                "actual_hash": actual_hash,
            })

    chain_valid = len(issues) == 0 and tampered_files == 0
    return {
        "valid": chain_valid,
        "blocks_checked": len(blocks),
        "latest_block_hash": blocks[-1]["block_hash"] if blocks else None,
        "difficulty": BLOCKCHAIN_DIFFICULTY,
        "block_issues": issues,
        "files_checked": len(file_checks),
        "tampered_files": tampered_files,
        "file_checks": file_checks,
        "verified_at": utc_now_iso(),
    }


def simulate_tamper_detection(block_index: int | None = None) -> dict[str, Any]:
    """Non-destructive in-memory tamper simulation showing how the ledger catches modification."""
    with db_session() as conn:
        if block_index is not None:
            row = conn.execute("SELECT * FROM blockchain_ledger WHERE block_index = ?", (block_index,)).fetchone()
        else:
            row = conn.execute(
                "SELECT * FROM blockchain_ledger WHERE block_index > 0 ORDER BY block_index DESC LIMIT 1"
            ).fetchone()
    if not row:
        return {"detected": False, "reason": "No block available to simulate tampering."}

    b = dict(row)
    original_payload = json_loads(b["payload_json"], {})
    tampered_payload = dict(original_payload)
    tampered_payload["_tampered_field"] = "UNAUTHORIZED_MODIFICATION_TEST"
    tampered_json = json_dumps(tampered_payload)
    tampered_payload_hash = sha256_text(tampered_json)

    tampered_leaves = [
        f"action:{b['action_type']}",
        f"actor:{b['actor']}:{b['role']}",
        f"entity:{b['entity_type']}:{b['entity_id']}",
        f"project:{b['project_code'] or 'GLOBAL'}",
        f"payload:{tampered_payload_hash}",
    ]
    tampered_merkle = compute_merkle_root(tampered_leaves)
    tampered_hash = _compute_block_hash(
        int(b["block_index"]),
        b["timestamp"],
        b["actor"],
        b["role"],
        b["action_type"],
        b["project_code"],
        b["entity_type"],
        b["entity_id"],
        tampered_payload_hash,
        tampered_merkle,
        b["previous_hash"],
        int(b["nonce"]),
    )
    return {
        "detected": tampered_hash != b["block_hash"],
        "mode": "NON_DESTRUCTIVE_SIMULATION",
        "block_index": b["block_index"],
        "action_type": b["action_type"],
        "entity_id": b["entity_id"],
        "original_payload_hash": b["payload_hash"],
        "tampered_payload_hash": tampered_payload_hash,
        "original_merkle_root": b["merkle_root"],
        "tampered_merkle_root": tampered_merkle,
        "original_block_hash": b["block_hash"],
        "tampered_block_hash": tampered_hash,
        "message": (
            f"Tampering detected on Block #{b['block_index']}: payload digest, Merkle root, "
            "and block hash immediately diverged from the anchored ledger. Live database remains intact."
        ),
    }


def list_blocks(
    *,
    limit: int = 100,
    offset: int = 0,
    project_code: str | None = None,
    action_type: str | None = None,
) -> dict[str, Any]:
    clauses: list[str] = []
    params: list[Any] = []
    if project_code:
        clauses.append("project_code = ?")
        params.append(project_code)
    if action_type:
        clauses.append("action_type = ?")
        params.append(action_type)
    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""

    with db_session() as conn:
        total = int(conn.execute(f"SELECT COUNT(*) AS cnt FROM blockchain_ledger {where}", params).fetchone()["cnt"])
        rows = conn.execute(
            f"SELECT * FROM blockchain_ledger {where} ORDER BY block_index DESC LIMIT ? OFFSET ?",
            [*params, limit, offset],
        ).fetchall()

    items = []
    for r in rows:
        item = dict(r)
        item["payload"] = json_loads(item.pop("payload_json"), {})
        items.append(item)
    return {"total": total, "items": items}


def get_entity_proof(entity_type: str, entity_id: str | int) -> list[dict[str, Any]]:
    with db_session() as conn:
        rows = conn.execute(
            """
            SELECT block_index, timestamp, actor, role, action_type, project_code,
                   summary, payload_hash, merkle_root, previous_hash, block_hash, nonce
            FROM blockchain_ledger
            WHERE entity_type = ? AND entity_id = ?
            ORDER BY block_index DESC
            """,
            (entity_type, str(entity_id)),
        ).fetchall()
    return [dict(r) for r in rows]
