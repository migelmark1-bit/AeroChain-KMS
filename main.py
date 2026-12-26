"""FastAPI application for the Airport Licensing Knowledge Management System through Blockchain."""

from __future__ import annotations

import html
import mimetypes
import re
import secrets
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import Depends, FastAPI, File, Form, HTTPException, Query, UploadFile, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .blockchain import (
    get_entity_proof,
    list_blocks,
    record_event,
    sha256_file,
    simulate_tamper_detection,
    verify_chain,
)
from .config import (
    AIRPORTS,
    ALLOWED_EXTENSIONS,
    DATA_SOURCES,
    DOCUMENT_CATEGORIES,
    FRONTEND_DIR,
    MAX_UPLOAD_BYTES,
    ROLES,
    SUGGESTION_STATUSES,
    UPLOADS_DIR,
)
from .connectors import ingest_source_record, sync_all_connectors
from .database import db_session, init_db, json_dumps, json_loads, rows_to_dicts, utc_now_iso
from .search_engine import auto_link_project, unified_search
from .security import create_access_token, get_current_user, require_roles, verify_password
from .seed import seed_if_empty


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    seed_if_empty()
    yield


app = FastAPI(
    title="AeroChain KMS — Airport Licensing Blockchain Knowledge Management System",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


# ---------------------------------------------------------------------------
# Pydantic Schemas
# ---------------------------------------------------------------------------

class LoginRequest(BaseModel):
    username: str
    password: str


class ProjectCreateRequest(BaseModel):
    project_code: str = Field(..., min_length=4, max_length=40)
    title: str = Field(..., min_length=4, max_length=180)
    airport_code: str = Field(..., min_length=3, max_length=6)
    license_type: str = Field(..., min_length=3, max_length=80)
    priority: str = Field(default="MEDIUM")
    description: str = Field(..., min_length=8, max_length=2000)
    target_date: str | None = None
    license_expiry_date: str | None = None
    tags: list[str] = Field(default_factory=list)


class ApprovalActionRequest(BaseModel):
    action: str  # SUBMIT, PICK_UP, APPROVE, REQUEST_CHANGES, REJECT
    remarks: str = Field(default="", max_length=1000)


class SuggestionCreateRequest(BaseModel):
    project_id: int | None = None
    document_id: int | None = None
    title: str = Field(..., min_length=4, max_length=160)
    category: str = Field(default="PROCESS")
    priority: str = Field(default="MEDIUM")
    body: str = Field(..., min_length=8, max_length=2500)


class SuggestionCommentRequest(BaseModel):
    body: str = Field(..., min_length=2, max_length=1500)


class SuggestionStatusRequest(BaseModel):
    status: str


class SourceIngestRequest(BaseModel):
    source_type: str
    external_ref: str = Field(..., min_length=3, max_length=60)
    airport_code: str
    title: str = Field(..., min_length=4, max_length=180)
    summary: str = Field(..., min_length=4, max_length=400)
    content: str = Field(..., min_length=10, max_length=8000)
    tags: list[str] = Field(default_factory=list)
    record_date: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class LinkRecordRequest(BaseModel):
    source_record_id: int


class SearchRequest(BaseModel):
    query: str = ""
    source_types: list[str] | None = None
    airport_code: str | None = None
    project_id: int | None = None
    limit: int = 40


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _safe_filename(name: str) -> str:
    base = Path(name).name
    cleaned = re.sub(r"[^a-zA-Z0-9._-]+", "_", base).strip("._")
    return cleaned or "document.bin"


def _create_notification(
    conn,
    *,
    recipient_role: str | None,
    title: str,
    message: str,
    severity: str = "INFO",
    entity_type: str | None = None,
    entity_id: int | None = None,
) -> None:
    conn.execute(
        """
        INSERT INTO notifications (recipient_role, title, message, severity, entity_type, entity_id, is_read, created_at)
        VALUES (?, ?, ?, ?, ?, ?, 0, ?)
        """,
        (recipient_role, title, message, severity, entity_type, entity_id, utc_now_iso()),
    )


def _format_project(row: dict[str, Any]) -> dict[str, Any]:
    item = dict(row)
    item["tags"] = json_loads(item.get("tags"), [])
    return item


def _format_document(row: dict[str, Any]) -> dict[str, Any]:
    item = dict(row)
    item["tags"] = json_loads(item.get("tags"), [])
    file_path = UPLOADS_DIR / item["stored_name"]
    if file_path.exists():
        actual = sha256_file(file_path)
        item["integrity_status"] = "VERIFIED" if actual == item["sha256_hash"] else "TAMPERED"
    else:
        item["integrity_status"] = "MISSING"
    return item


# ---------------------------------------------------------------------------
# Meta & Auth Endpoints
# ---------------------------------------------------------------------------

@app.get("/api/health")
def health() -> dict[str, Any]:
    return {"status": "ok", "service": "AeroChain Airport Licensing KMS"}


@app.get("/api/meta")
def meta() -> dict[str, Any]:
    return {
        "airports": AIRPORTS,
        "data_sources": DATA_SOURCES,
        "document_categories": DOCUMENT_CATEGORIES,
        "roles": ROLES,
        "suggestion_statuses": SUGGESTION_STATUSES,
    }


@app.get("/api/auth/demo-accounts")
def demo_accounts() -> list[dict[str, str]]:
    """Expose demo accounts metadata for one-click evaluator sign-in (passwords visible only in README/UI hint)."""
    return [
        {"username": "officer.delhi", "label": "Rajesh Sharma", "role": "airport_officer", "role_label": "Airport Licensing Officer (DEL)", "hint": "Airport@123"},
        {"username": "officer.mumbai", "label": "Priya Nair", "role": "airport_officer", "role_label": "Airport Licensing Officer (BOM)", "hint": "Airport@123"},
        {"username": "reviewer.west", "label": "Capt. Arjun Mehta", "role": "reviewer", "role_label": "Regional Licensing Reviewer (DGCA)", "hint": "Review@123"},
        {"username": "director.hq", "label": "Dr. Sunita Rao", "role": "director", "role_label": "Executive Director (Final Approver)", "hint": "Director@123"},
        {"username": "admin.chain", "label": "Vikram Kulkarni", "role": "admin", "role_label": "System & Blockchain Admin", "hint": "Admin@123"},
    ]


@app.post("/api/auth/login")
def login(body: LoginRequest) -> dict[str, Any]:
    with db_session() as conn:
        row = conn.execute("SELECT * FROM users WHERE username = ?", (body.username.strip(),)).fetchone()
    if not row or not verify_password(body.password, row["password_hash"]):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid username or password.")
    user = dict(row)
    user.pop("password_hash", None)
    token = create_access_token(user)
    return {"access_token": token, "token_type": "bearer", "user": user}


@app.get("/api/auth/me")
def me(user: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
    return user


# ---------------------------------------------------------------------------
# Centralized Monitoring Dashboard
# ---------------------------------------------------------------------------

@app.get("/api/dashboard/summary")
def dashboard_summary(user: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
    with db_session() as conn:
        total_projects = int(conn.execute("SELECT COUNT(*) AS c FROM projects").fetchone()["c"])
        status_rows = rows_to_dicts(conn.execute("SELECT status, COUNT(*) AS count FROM projects GROUP BY status").fetchall())
        airport_rows = rows_to_dicts(
            conn.execute(
                """
                SELECT a.code, a.iata, a.name, a.city, a.category,
                       COUNT(p.id) AS project_count,
                       COALESCE(AVG(p.compliance_score), 0) AS avg_compliance
                FROM airports a
                LEFT JOIN projects p ON p.airport_code = a.code
                GROUP BY a.code
                ORDER BY a.code
                """
            ).fetchall()
        )
        source_rows = rows_to_dicts(
            conn.execute("SELECT source_type, COUNT(*) AS count FROM source_records GROUP BY source_type").fetchall()
        )
        total_docs = int(conn.execute("SELECT COUNT(*) AS c FROM documents").fetchone()["c"])
        total_links = int(conn.execute("SELECT COUNT(*) AS c FROM project_source_links").fetchone()["c"])
        total_source_records = int(conn.execute("SELECT COUNT(*) AS c FROM source_records").fetchone()["c"])
        open_suggestions = int(
            conn.execute("SELECT COUNT(*) AS c FROM suggestions WHERE status IN ('OPEN', 'UNDER_CONSIDERATION')").fetchone()["c"]
        )
        pending_approvals = int(
            conn.execute(
                "SELECT COUNT(*) AS c FROM projects WHERE status IN ('SUBMITTED', 'UNDER_REVIEW', 'PENDING_FINAL')"
            ).fetchone()["c"]
        )
        unread_notifs = int(
            conn.execute(
                "SELECT COUNT(*) AS c FROM notifications WHERE is_read = 0 AND (recipient_role IS NULL OR recipient_role = ?)",
                (user["role"],),
            ).fetchone()["c"]
        )
        expiring_projects = rows_to_dicts(
            conn.execute(
                """
                SELECT id, project_code, title, airport_code, status, priority, license_expiry_date, compliance_score
                FROM projects
                WHERE license_expiry_date IS NOT NULL
                ORDER BY license_expiry_date ASC
                LIMIT 5
                """
            ).fetchall()
        )
        recent_blocks = list_blocks(limit=8)["items"]
        connectors = rows_to_dicts(conn.execute("SELECT * FROM connector_status ORDER BY source_type").fetchall())

    chain_status = verify_chain(include_file_checks=True)

    status_map = {r["status"]: r["count"] for r in status_rows}
    source_map = {r["source_type"]: r["count"] for r in source_rows}
    source_map["OFFICER_UPLOAD"] = total_docs

    return {
        "kpis": {
            "total_projects": total_projects,
            "pending_approvals": pending_approvals,
            "verified_documents": total_docs,
            "source_records": total_source_records,
            "linked_records": total_links,
            "open_suggestions": open_suggestions,
            "blockchain_height": chain_status["blocks_checked"],
            "blockchain_valid": chain_status["valid"],
            "tampered_files": chain_status["tampered_files"],
            "unread_notifications": unread_notifs,
        },
        "status_breakdown": status_map,
        "source_breakdown": source_map,
        "airports_overview": [
            {
                **r,
                "avg_compliance": round(float(r["avg_compliance"] or 0), 1),
            }
            for r in airport_rows
        ],
        "expiring_licenses": expiring_projects,
        "recent_blocks": recent_blocks,
        "connectors": connectors,
        "chain_summary": {
            "valid": chain_status["valid"],
            "blocks_checked": chain_status["blocks_checked"],
            "files_checked": chain_status["files_checked"],
            "tampered_files": chain_status["tampered_files"],
            "latest_block_hash": chain_status["latest_block_hash"],
            "verified_at": chain_status["verified_at"],
        },
    }


# ---------------------------------------------------------------------------
# Projects & 360° Knowledge Hub
# ---------------------------------------------------------------------------

@app.get("/api/projects")
def list_projects(
    airport_code: str | None = None,
    status_filter: str | None = Query(default=None, alias="status"),
    q: str | None = None,
    _user: dict[str, Any] = Depends(get_current_user),
) -> list[dict[str, Any]]:
    clauses: list[str] = []
    params: list[Any] = []
    if airport_code:
        clauses.append("p.airport_code = ?")
        params.append(airport_code)
    if status_filter:
        clauses.append("p.status = ?")
        params.append(status_filter)
    if q:
        clauses.append("(p.project_code LIKE ? OR p.title LIKE ? OR p.description LIKE ? OR p.airport_code LIKE ?)")
        like = f"%{q.strip()}%"
        params.extend([like, like, like, like])
    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""

    with db_session() as conn:
        rows = conn.execute(
            f"""
            SELECT p.*, a.name AS airport_name, a.city AS airport_city, a.iata AS airport_iata,
                   (SELECT COUNT(*) FROM documents d WHERE d.project_id = p.id) AS doc_count,
                   (SELECT COUNT(*) FROM project_source_links l WHERE l.project_id = p.id) AS linked_source_count,
                   (SELECT COUNT(*) FROM suggestions s WHERE s.project_id = p.id AND s.status IN ('OPEN', 'UNDER_CONSIDERATION')) AS open_suggestion_count
            FROM projects p
            JOIN airports a ON a.code = p.airport_code
            {where}
            ORDER BY p.updated_at DESC, p.id DESC
            """,
            params,
        ).fetchall()
    return [_format_project(dict(r)) for r in rows]


@app.post("/api/projects", status_code=status.HTTP_201_CREATED)
def create_project(body: ProjectCreateRequest, user: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
    now = utc_now_iso()
    code = body.project_code.strip().upper()
    airport = body.airport_code.strip().upper()
    priority = body.priority.upper() if body.priority.upper() in {"LOW", "MEDIUM", "HIGH", "CRITICAL"} else "MEDIUM"

    with db_session() as conn:
        ap = conn.execute("SELECT code FROM airports WHERE code = ?", (airport,)).fetchone()
        if not ap:
            raise HTTPException(status_code=400, detail=f"Unknown airport ICAO code: {airport}")
        dup = conn.execute("SELECT id FROM projects WHERE project_code = ?", (code,)).fetchone()
        if dup:
            raise HTTPException(status_code=409, detail=f"Project code {code} already exists.")
        cur = conn.execute(
            """
            INSERT INTO projects (
                project_code, title, airport_code, license_type, status, priority,
                description, owner_id, owner_name, target_date, license_expiry_date,
                compliance_score, tags, created_at, updated_at
            ) VALUES (?, ?, ?, ?, 'DRAFT', ?, ?, ?, ?, ?, ?, 40, ?, ?, ?)
            """,
            (
                code, body.title.strip(), airport, body.license_type.strip(), priority,
                body.description.strip(), user["id"], user["full_name"],
                body.target_date, body.license_expiry_date, json_dumps([t.strip().lower() for t in body.tags if t.strip()]),
                now, now,
            ),
        )
        pid = int(cur.lastrowid)
        record_event(
            conn=conn,
            actor=user["full_name"],
            role=user["role"],
            action_type="PROJECT_CREATED",
            entity_type="PROJECT",
            entity_id=pid,
            project_code=code,
            summary=f"Created licensing project {code} ({airport})",
            payload={"project_code": code, "airport_code": airport, "license_type": body.license_type, "priority": priority},
            timestamp=now,
        )
        row = conn.execute("SELECT * FROM projects WHERE id = ?", (pid,)).fetchone()

    links = auto_link_project(pid, actor=user["full_name"], role=user["role"])
    result = _format_project(dict(row))
    result["auto_linked_count"] = len(links)
    return result


@app.get("/api/projects/{project_id}")
def get_project_detail(project_id: int, _user: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
    with db_session() as conn:
        proj_row = conn.execute(
            """
            SELECT p.*, a.name AS airport_name, a.city AS airport_city, a.iata AS airport_iata, a.region AS airport_region, a.category AS airport_category
            FROM projects p
            JOIN airports a ON a.code = p.airport_code
            WHERE p.id = ?
            """,
            (project_id,),
        ).fetchone()
        if not proj_row:
            raise HTTPException(status_code=404, detail="Project not found.")
        project = _format_project(dict(proj_row))

        docs = [
            _format_document(dict(r))
            for r in conn.execute(
                "SELECT * FROM documents WHERE project_id = ? ORDER BY created_at DESC",
                (project_id,),
            ).fetchall()
        ]
        linked_sources_rows = conn.execute(
            """
            SELECT sr.*, l.id AS link_id, l.link_type, l.confidence, l.matched_terms, l.linked_by, l.linked_at
            FROM project_source_links l
            JOIN source_records sr ON sr.id = l.source_record_id
            WHERE l.project_id = ?
            ORDER BY l.confidence DESC, sr.record_date DESC
            """,
            (project_id,),
        ).fetchall()
        linked_sources = []
        for r in linked_sources_rows:
            item = dict(r)
            item["metadata"] = json_loads(item.pop("metadata_json"), {})
            item["tags"] = json_loads(item.get("tags"), [])
            item["matched_terms"] = json_loads(item.get("matched_terms"), [])
            linked_sources.append(item)

        approvals = rows_to_dicts(
            conn.execute(
                "SELECT * FROM approvals WHERE project_id = ? ORDER BY id DESC",
                (project_id,),
            ).fetchall()
        )
        suggestions = rows_to_dicts(
            conn.execute(
                "SELECT * FROM suggestions WHERE project_id = ? ORDER BY id DESC",
                (project_id,),
            ).fetchall()
        )

    chain_blocks = list_blocks(limit=40, project_code=project["project_code"])["items"]
    return {
        "project": project,
        "documents": docs,
        "linked_sources": linked_sources,
        "approvals": approvals,
        "suggestions": suggestions,
        "blockchain_proofs": chain_blocks,
    }


@app.post("/api/projects/{project_id}/auto-link")
def trigger_project_auto_link(project_id: int, user: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
    with db_session() as conn:
        exists = conn.execute("SELECT project_code FROM projects WHERE id = ?", (project_id,)).fetchone()
    if not exists:
        raise HTTPException(status_code=404, detail="Project not found.")
    new_links = auto_link_project(project_id, actor=user["full_name"], role=user["role"], threshold=0.35)
    return {"project_id": project_id, "new_links_created": len(new_links), "links": new_links}


@app.post("/api/projects/{project_id}/link-source")
def manual_link_source(
    project_id: int,
    body: LinkRecordRequest,
    user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    now = utc_now_iso()
    with db_session() as conn:
        proj = conn.execute("SELECT id, project_code FROM projects WHERE id = ?", (project_id,)).fetchone()
        src = conn.execute("SELECT id, external_ref, source_type FROM source_records WHERE id = ?", (body.source_record_id,)).fetchone()
        if not proj or not src:
            raise HTTPException(status_code=404, detail="Project or source record not found.")
        conn.execute(
            """
            INSERT OR REPLACE INTO project_source_links (
                project_id, source_record_id, link_type, confidence, matched_terms, linked_by, linked_at
            ) VALUES (?, ?, 'MANUAL', 1.0, '["manual-officer-link"]', ?, ?)
            """,
            (project_id, body.source_record_id, user["full_name"], now),
        )
        record_event(
            conn=conn,
            actor=user["full_name"],
            role=user["role"],
            action_type="SOURCE_MANUALLY_LINKED",
            entity_type="PROJECT",
            entity_id=project_id,
            project_code=proj["project_code"],
            summary=f"Manually linked {src['source_type']} {src['external_ref']} to {proj['project_code']}",
            payload={"external_ref": src["external_ref"], "source_type": src["source_type"]},
            timestamp=now,
        )
    return {"linked": True, "project_code": proj["project_code"], "external_ref": src["external_ref"]}


@app.delete("/api/projects/{project_id}/link-source/{source_record_id}")
def unlink_source(
    project_id: int,
    source_record_id: int,
    user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    with db_session() as conn:
        proj = conn.execute("SELECT project_code FROM projects WHERE id = ?", (project_id,)).fetchone()
        src = conn.execute("SELECT external_ref, source_type FROM source_records WHERE id = ?", (source_record_id,)).fetchone()
        conn.execute(
            "DELETE FROM project_source_links WHERE project_id = ? AND source_record_id = ?",
            (project_id, source_record_id),
        )
        if proj and src:
            record_event(
                conn=conn,
                actor=user["full_name"],
                role=user["role"],
                action_type="SOURCE_UNLINKED",
                entity_type="PROJECT",
                entity_id=project_id,
                project_code=proj["project_code"],
                summary=f"Unlinked {src['source_type']} {src['external_ref']} from {proj['project_code']}",
                payload={"external_ref": src["external_ref"]},
            )
    return {"unlinked": True}


@app.post("/api/projects/{project_id}/transition")
def transition_project_status(
    project_id: int,
    body: ApprovalActionRequest,
    user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    action = body.action.strip().upper()
    role = user["role"]
    now = utc_now_iso()

    with db_session() as conn:
        row = conn.execute("SELECT * FROM projects WHERE id = ?", (project_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Project not found.")
        proj = dict(row)
        current = proj["status"]
        pcode = proj["project_code"]

        # Define RBAC-guarded workflow transitions
        new_status = None
        stage = "WORKFLOW"
        notify_role = None
        severity = "INFO"

        if action == "SUBMIT":
            if current not in {"DRAFT", "CHANGES_REQUESTED"}:
                raise HTTPException(status_code=400, detail=f"Cannot submit project from status {current}.")
            new_status = "SUBMITTED"
            stage = "SUBMISSION"
            notify_role = "reviewer"
        elif action == "PICK_UP":
            if role not in {"reviewer", "director", "admin"}:
                raise HTTPException(status_code=403, detail="Only Reviewers, Directors, or Admins can pick up reviews.")
            if current != "SUBMITTED":
                raise HTTPException(status_code=400, detail=f"Only SUBMITTED projects can enter UNDER_REVIEW (current: {current}).")
            new_status = "UNDER_REVIEW"
            stage = "STAGE_1_REVIEW"
        elif action == "APPROVE":
            if current in {"SUBMITTED", "UNDER_REVIEW"}:
                if role not in {"reviewer", "director", "admin"}:
                    raise HTTPException(status_code=403, detail="Only Reviewers/Directors can approve Stage 1.")
                new_status = "PENDING_FINAL"
                stage = "STAGE_1_REVIEW"
                notify_role = "director"
                severity = "WARNING"
            elif current == "PENDING_FINAL":
                if role not in {"director", "admin"}:
                    raise HTTPException(status_code=403, detail="Only Executive Directors or Admins can grant final approval.")
                new_status = "APPROVED"
                stage = "STAGE_2_FINAL"
                notify_role = "airport_officer"
                severity = "SUCCESS"
            else:
                raise HTTPException(status_code=400, detail=f"Cannot approve project in status {current}.")
        elif action == "REQUEST_CHANGES":
            if role not in {"reviewer", "director", "admin"}:
                raise HTTPException(status_code=403, detail="Only Reviewers/Directors can request changes.")
            if current not in {"SUBMITTED", "UNDER_REVIEW", "PENDING_FINAL"}:
                raise HTTPException(status_code=400, detail=f"Cannot request changes from status {current}.")
            new_status = "CHANGES_REQUESTED"
            stage = "STAGE_2_FINAL" if current == "PENDING_FINAL" else "STAGE_1_REVIEW"
            notify_role = "airport_officer"
            severity = "ALERT"
        elif action == "REJECT":
            if role not in {"director", "admin"}:
                raise HTTPException(status_code=403, detail="Only Executive Directors or Admins can reject a project.")
            if current not in {"SUBMITTED", "UNDER_REVIEW", "PENDING_FINAL"}:
                raise HTTPException(status_code=400, detail=f"Cannot reject project from status {current}.")
            new_status = "REJECTED"
            stage = "STAGE_2_FINAL"
            notify_role = "airport_officer"
            severity = "ALERT"
        else:
            raise HTTPException(status_code=400, detail=f"Unknown approval action: {action}")

        score_bump = {"SUBMITTED": 5, "PENDING_FINAL": 8, "APPROVED": 10}.get(new_status, 0)
        new_score = min(100, int(proj["compliance_score"]) + score_bump)

        conn.execute(
            "UPDATE projects SET status = ?, compliance_score = ?, updated_at = ? WHERE id = ?",
            (new_status, new_score, now, project_id),
        )
        conn.execute(
            """
            INSERT INTO approvals (
                entity_type, entity_id, project_id, stage, from_status, to_status,
                decision, remarks, actor_id, actor_name, actor_role, created_at
            ) VALUES ('PROJECT', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (project_id, project_id, stage, current, new_status, action, body.remarks.strip(), user["id"], user["full_name"], role, now),
        )
        if notify_role:
            _create_notification(
                conn,
                recipient_role=notify_role,
                title=f"{pcode}: {new_status.replace('_', ' ')}",
                message=body.remarks.strip() or f"Project {pcode} moved from {current} to {new_status} by {user['full_name']}.",
                severity=severity,
                entity_type="PROJECT",
                entity_id=project_id,
            )
        block = record_event(
            conn=conn,
            actor=user["full_name"],
            role=role,
            action_type=f"APPROVAL_{action}",
            entity_type="PROJECT",
            entity_id=project_id,
            project_code=pcode,
            summary=f"{stage}: {pcode} moved {current} → {new_status}",
            payload={
                "stage": stage,
                "from_status": current,
                "to_status": new_status,
                "decision": action,
                "remarks": body.remarks.strip(),
            },
            timestamp=now,
        )

    return {
        "project_id": project_id,
        "project_code": pcode,
        "from_status": current,
        "to_status": new_status,
        "compliance_score": new_score,
        "block": block,
    }


@app.get("/api/projects/{project_id}/dossier", response_class=HTMLResponse)
def export_project_dossier(project_id: int, user: dict[str, Any] = Depends(get_current_user)) -> HTMLResponse:
    """Printable HTML 'Hour-of-Need' project dossier compiling all 5 sources + blockchain proofs."""
    detail = get_project_detail(project_id, user)
    p = detail["project"]
    e = lambda v: html.escape(str(v or ""))

    doc_rows = "".join(
        f"<tr><td><code>{e(d['doc_code'])}</code></td><td>{e(d['title'])}</td><td>{e(d['category'])}</td>"
        f"<td>{e(d['integrity_status'])}</td><td><code style='font-size:10px'>{e(d['sha256_hash'][:20])}…</code></td></tr>"
        for d in detail["documents"]
    ) or "<tr><td colspan='5'>No officer-uploaded documents yet.</td></tr>"

    src_rows = "".join(
        f"<tr><td><strong>{e(s['source_type'])}</strong></td><td><code>{e(s['external_ref'])}</code></td>"
        f"<td>{e(s['title'])}</td><td>{e(s['record_date'])}</td><td>{int(float(s['confidence']) * 100)}%</td></tr>"
        for s in detail["linked_sources"]
    ) or "<tr><td colspan='5'>No linked data source records yet.</td></tr>"

    appr_rows = "".join(
        f"<tr><td>{e(a['stage'])}</td><td>{e(a['from_status'])} → {e(a['to_status'])}</td>"
        f"<td>{e(a['actor_name'])}</td><td>{e(a['remarks'])}</td><td>{e(a['created_at'][:19])}</td></tr>"
        for a in detail["approvals"]
    ) or "<tr><td colspan='5'>No approval history recorded yet.</td></tr>"

    blk_rows = "".join(
        f"<tr><td>#{e(b['block_index'])}</td><td>{e(b['action_type'])}</td><td>{e(b['summary'])}</td>"
        f"<td><code style='font-size:10px'>{e(b['block_hash'][:22])}…</code></td></tr>"
        for b in detail["blockchain_proofs"][:15]
    )

    page = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><title>Hour-of-Need Dossier — {e(p['project_code'])}</title>
<style>
  body {{ font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif; color: #0f172a; margin: 32px; line-height: 1.45; }}
  .header {{ border-bottom: 3px solid #0b1f3a; padding-bottom: 14px; margin-bottom: 20px; display: flex; justify-content: space-between; align-items: flex-end; }}
  h1 {{ margin: 0; font-size: 22px; color: #0b1f3a; }}
  h2 {{ font-size: 14px; text-transform: uppercase; letter-spacing: .06em; color: #1d6feb; border-bottom: 1px solid #cbd5e1; padding-bottom: 4px; margin-top: 22px; }}
  table {{ width: 100%; border-collapse: collapse; margin-top: 8px; font-size: 12px; }}
  th, td {{ border: 1px solid #cbd5e1; padding: 7px 9px; text-align: left; vertical-align: top; }}
  th {{ background: #f1f5f9; font-weight: 600; }}
  .meta {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 10px; background: #f8fafc; border: 1px solid #e2e8f0; padding: 12px; border-radius: 6px; font-size: 12.5px; }}
  .print-btn {{ padding: 8px 14px; background: #0b1f3a; color: #fff; border: 0; border-radius: 6px; cursor: pointer; font-weight: 600; }}
  @media print {{ .print-btn {{ display: none; }} body {{ margin: 16px; }} }}
</style></head><body>
<div class="header">
  <div>
    <div style="font-size:11px;font-weight:700;color:#059669;letter-spacing:.08em">AEROCHAIN KMS — BLOCKCHAIN-VERIFIED EMERGENCY DOSSIER</div>
    <h1>{e(p['project_code'])} — {e(p['title'])}</h1>
    <div style="font-size:12px;color:#475569">{e(p['airport_code'])} ({e(p['airport_name'])}) · Generated {e(utc_now_iso())} by {e(user['full_name'])}</div>
  </div>
  <button class="print-btn" onclick="window.print()">Print / Save PDF</button>
</div>
<div class="meta">
  <div><strong>Status:</strong> {e(p['status'])}</div>
  <div><strong>License Type:</strong> {e(p['license_type'])}</div>
  <div><strong>Priority:</strong> {e(p['priority'])}</div>
  <div><strong>Compliance Score:</strong> {e(p['compliance_score'])}%</div>
  <div><strong>Expiry Date:</strong> {e(p['license_expiry_date'] or 'N/A')}</div>
  <div><strong>Owner:</strong> {e(p['owner_name'])}</div>
</div>
<p style="font-size:13px;margin-top:12px">{e(p['description'])}</p>
<h2>1. Linked Cross-Source Records (SAP · E-mail · E-office · Scan Docs · DB)</h2>
<table><thead><tr><th>Source</th><th>Ref</th><th>Title</th><th>Date</th><th>Link Confidence</th></tr></thead><tbody>{src_rows}</tbody></table>
<h2>2. Officer-Uploaded Evidence Documents</h2>
<table><thead><tr><th>Doc Code</th><th>Title</th><th>Category</th><th>Hash Integrity</th><th>SHA-256 Digest</th></tr></thead><tbody>{doc_rows}</tbody></table>
<h2>3. Approval Audit Trail</h2>
<table><thead><tr><th>Stage</th><th>Transition</th><th>Actor</th><th>Remarks</th><th>Timestamp</th></tr></thead><tbody>{appr_rows}</tbody></table>
<h2>4. Blockchain Ledger Verification Proofs</h2>
<table><thead><tr><th>Block</th><th>Action</th><th>Summary</th><th>Block Hash</th></tr></thead><tbody>{blk_rows}</tbody></table>
</body></html>"""
    return HTMLResponse(content=page)


# ---------------------------------------------------------------------------
# Officer Document Uploads & Integrity Checks
# ---------------------------------------------------------------------------

@app.get("/api/documents")
def list_documents(
    airport_code: str | None = None,
    project_id: int | None = None,
    category: str | None = None,
    _user: dict[str, Any] = Depends(get_current_user),
) -> list[dict[str, Any]]:
    clauses: list[str] = []
    params: list[Any] = []
    if airport_code:
        clauses.append("d.airport_code = ?")
        params.append(airport_code)
    if project_id:
        clauses.append("d.project_id = ?")
        params.append(project_id)
    if category:
        clauses.append("d.category = ?")
        params.append(category)
    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    with db_session() as conn:
        rows = conn.execute(
            f"""
            SELECT d.*, p.project_code, p.title AS project_title
            FROM documents d
            LEFT JOIN projects p ON p.id = d.project_id
            {where}
            ORDER BY d.created_at DESC, d.id DESC
            """,
            params,
        ).fetchall()
    return [_format_document(dict(r)) for r in rows]


@app.post("/api/documents/upload", status_code=status.HTTP_201_CREATED)
async def upload_document(
    file: UploadFile = File(...),
    title: str = Form(...),
    airport_code: str = Form(...),
    category: str = Form(...),
    description: str = Form(""),
    project_id: int | None = Form(None),
    tags: str = Form(""),
    extracted_text: str = Form(""),
    expiry_date: str | None = Form(None),
    user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    airport = airport_code.strip().upper()
    orig_name = _safe_filename(file.filename or "upload.txt")
    ext = Path(orig_name).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"File type '{ext or 'unknown'}' not allowed. Supported: {', '.join(sorted(ALLOWED_EXTENSIONS))}",
        )

    raw_bytes = await file.read()
    if not raw_bytes:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")
    if len(raw_bytes) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="File exceeds 20 MB upload limit.")

    stored_name = f"{utc_now_iso().replace(':', '').replace('-', '')}_{secrets.token_hex(4)}_{orig_name}"
    dest = UPLOADS_DIR / stored_name
    dest.write_bytes(raw_bytes)
    file_hash = sha256_file(dest)
    mime_type = file.content_type or mimetypes.guess_type(orig_name)[0] or "application/octet-stream"

    auto_text = extracted_text.strip()
    if not auto_text and ext in {".txt", ".md", ".csv", ".json", ".xml"}:
        auto_text = raw_bytes[:20000].decode("utf-8", errors="ignore").strip()

    tag_list = [t.strip().lower() for t in tags.split(",") if t.strip()]
    now = utc_now_iso()

    with db_session() as conn:
        ap = conn.execute("SELECT code FROM airports WHERE code = ?", (airport,)).fetchone()
        if not ap:
            dest.unlink(missing_ok=True)
            raise HTTPException(status_code=400, detail=f"Unknown airport ICAO code: {airport}")

        project_code = None
        if project_id:
            pr = conn.execute("SELECT id, project_code FROM projects WHERE id = ?", (project_id,)).fetchone()
            if not pr:
                dest.unlink(missing_ok=True)
                raise HTTPException(status_code=404, detail="Selected project not found.")
            project_code = pr["project_code"]

        seq = int(conn.execute("SELECT COUNT(*) AS c FROM documents").fetchone()["c"]) + 1
        doc_code = f"DOC-{airport[-3:]}-2026-{seq:03d}"
        while conn.execute("SELECT 1 FROM documents WHERE doc_code = ?", (doc_code,)).fetchone():
            seq += 1
            doc_code = f"DOC-{airport[-3:]}-2026-{seq:03d}"

        cur = conn.execute(
            """
            INSERT INTO documents (
                doc_code, project_id, airport_code, title, category, source_type,
                description, extracted_text, tags, file_name, stored_name, mime_type,
                file_size, sha256_hash, version, status, expiry_date,
                uploaded_by, uploaded_by_name, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, 'OFFICER_UPLOAD', ?, ?, ?, ?, ?, ?, ?, ?, 1, 'SUBMITTED', ?, ?, ?, ?, ?)
            """,
            (
                doc_code, project_id, airport, title.strip(), category.strip(),
                description.strip() or f"Uploaded by {user['full_name']} from {airport}.",
                auto_text, json_dumps(tag_list), orig_name, stored_name, mime_type,
                len(raw_bytes), file_hash, expiry_date or None,
                user["id"], user["full_name"], now, now,
            ),
        )
        did = int(cur.lastrowid)

        _create_notification(
            conn,
            recipient_role="reviewer",
            title=f"New Officer Upload: {doc_code}",
            message=f"{user['full_name']} uploaded '{title.strip()}' ({airport}) — SHA-256 anchored on blockchain.",
            severity="INFO",
            entity_type="DOCUMENT",
            entity_id=did,
        )

        block = record_event(
            conn=conn,
            actor=user["full_name"],
            role=user["role"],
            action_type="DOCUMENT_UPLOADED",
            entity_type="DOCUMENT",
            entity_id=did,
            project_code=project_code,
            summary=f"Uploaded {doc_code}: {title.strip()} ({orig_name})",
            payload={
                "doc_code": doc_code,
                "file_name": orig_name,
                "file_size": len(raw_bytes),
                "sha256_hash": file_hash,
                "airport_code": airport,
                "category": category.strip(),
                "project_code": project_code,
            },
            timestamp=now,
        )
        row = conn.execute("SELECT * FROM documents WHERE id = ?", (did,)).fetchone()

    doc = _format_document(dict(row))
    doc["block"] = block
    return doc


@app.get("/api/documents/{doc_id}/download")
def download_document(doc_id: int, _user: dict[str, Any] = Depends(get_current_user)):
    with db_session() as conn:
        row = conn.execute("SELECT file_name, stored_name, mime_type FROM documents WHERE id = ?", (doc_id,)).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Document not found.")
    file_path = UPLOADS_DIR / row["stored_name"]
    if not file_path.exists():
        raise HTTPException(status_code=404, detail="Stored file is missing from vault.")
    return FileResponse(path=str(file_path), filename=row["file_name"], media_type=row["mime_type"])


@app.get("/api/documents/{doc_id}/verify")
def verify_document(doc_id: int, _user: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
    with db_session() as conn:
        row = conn.execute("SELECT * FROM documents WHERE id = ?", (doc_id,)).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Document not found.")
    doc = _format_document(dict(row))
    file_path = UPLOADS_DIR / doc["stored_name"]
    actual_hash = sha256_file(file_path) if file_path.exists() else None
    proofs = get_entity_proof("DOCUMENT", doc_id)
    return {
        "doc_code": doc["doc_code"],
        "file_name": doc["file_name"],
        "expected_sha256": doc["sha256_hash"],
        "actual_sha256": actual_hash,
        "integrity_status": doc["integrity_status"],
        "blockchain_proofs": proofs,
    }


# ---------------------------------------------------------------------------
# Approvals Inbox
# ---------------------------------------------------------------------------

@app.get("/api/approvals")
def list_approvals(limit: int = 50, _user: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
    with db_session() as conn:
        queue = rows_to_dicts(
            conn.execute(
                """
                SELECT p.*, a.name AS airport_name, a.city AS airport_city
                FROM projects p
                JOIN airports a ON a.code = p.airport_code
                WHERE p.status IN ('SUBMITTED', 'UNDER_REVIEW', 'PENDING_FINAL', 'CHANGES_REQUESTED')
                ORDER BY CASE p.priority WHEN 'CRITICAL' THEN 0 WHEN 'HIGH' THEN 1 WHEN 'MEDIUM' THEN 2 ELSE 3 END, p.updated_at DESC
                """
            ).fetchall()
        )
        history = rows_to_dicts(
            conn.execute(
                """
                SELECT ap.*, p.project_code, p.title AS project_title, p.airport_code
                FROM approvals ap
                LEFT JOIN projects p ON p.id = ap.project_id
                ORDER BY ap.id DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
        )
    return {"queue": [_format_project(q) for q in queue], "history": history}


# ---------------------------------------------------------------------------
# Suggestions & Collaborative Feedback
# ---------------------------------------------------------------------------

@app.get("/api/suggestions")
def list_suggestions(
    project_id: int | None = None,
    status_filter: str | None = Query(default=None, alias="status"),
    _user: dict[str, Any] = Depends(get_current_user),
) -> list[dict[str, Any]]:
    clauses: list[str] = []
    params: list[Any] = []
    if project_id:
        clauses.append("s.project_id = ?")
        params.append(project_id)
    if status_filter:
        clauses.append("s.status = ?")
        params.append(status_filter)
    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""

    with db_session() as conn:
        rows = conn.execute(
            f"""
            SELECT s.*, p.project_code, p.title AS project_title, d.doc_code
            FROM suggestions s
            LEFT JOIN projects p ON p.id = s.project_id
            LEFT JOIN documents d ON d.id = s.document_id
            {where}
            ORDER BY s.id DESC
            """,
            params,
        ).fetchall()
        items = []
        for r in rows:
            item = dict(r)
            comments = rows_to_dicts(
                conn.execute(
                    "SELECT * FROM suggestion_comments WHERE suggestion_id = ? ORDER BY id ASC",
                    (item["id"],),
                ).fetchall()
            )
            item["comments"] = comments
            items.append(item)
    return items


@app.post("/api/suggestions", status_code=status.HTTP_201_CREATED)
def create_suggestion(body: SuggestionCreateRequest, user: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
    now = utc_now_iso()
    prio = body.priority.upper() if body.priority.upper() in {"LOW", "MEDIUM", "HIGH", "CRITICAL"} else "MEDIUM"
    cat = body.category.upper()
    with db_session() as conn:
        seq = int(conn.execute("SELECT COUNT(*) AS c FROM suggestions").fetchone()["c"]) + 1
        code = f"SUG-2026-{seq:03d}"
        project_code = None
        if body.project_id:
            pr = conn.execute("SELECT project_code FROM projects WHERE id = ?", (body.project_id,)).fetchone()
            project_code = pr["project_code"] if pr else None

        cur = conn.execute(
            """
            INSERT INTO suggestions (
                suggestion_code, project_id, document_id, title, category, priority,
                body, status, author_id, author_name, author_role, upvotes, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, 'OPEN', ?, ?, ?, 1, ?, ?)
            """,
            (
                code, body.project_id, body.document_id, body.title.strip(), cat, prio,
                body.body.strip(), user["id"], user["full_name"], user["role"], now, now,
            ),
        )
        sid = int(cur.lastrowid)
        record_event(
            conn=conn,
            actor=user["full_name"],
            role=user["role"],
            action_type="SUGGESTION_SUBMITTED",
            entity_type="SUGGESTION",
            entity_id=sid,
            project_code=project_code,
            summary=f"Suggestion {code}: {body.title.strip()}",
            payload={"suggestion_code": code, "category": cat, "priority": prio},
            timestamp=now,
        )
        row = conn.execute("SELECT * FROM suggestions WHERE id = ?", (sid,)).fetchone()
    item = dict(row)
    item["comments"] = []
    return item


@app.post("/api/suggestions/{suggestion_id}/comments", status_code=status.HTTP_201_CREATED)
def add_suggestion_comment(
    suggestion_id: int,
    body: SuggestionCommentRequest,
    user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    now = utc_now_iso()
    with db_session() as conn:
        exists = conn.execute("SELECT id FROM suggestions WHERE id = ?", (suggestion_id,)).fetchone()
        if not exists:
            raise HTTPException(status_code=404, detail="Suggestion not found.")
        cur = conn.execute(
            """
            INSERT INTO suggestion_comments (suggestion_id, author_id, author_name, author_role, body, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (suggestion_id, user["id"], user["full_name"], user["role"], body.body.strip(), now),
        )
        conn.execute("UPDATE suggestions SET updated_at = ? WHERE id = ?", (now, suggestion_id))
        row = conn.execute("SELECT * FROM suggestion_comments WHERE id = ?", (int(cur.lastrowid),)).fetchone()
    return dict(row)


@app.post("/api/suggestions/{suggestion_id}/upvote")
def upvote_suggestion(suggestion_id: int, _user: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
    with db_session() as conn:
        cur = conn.execute("UPDATE suggestions SET upvotes = upvotes + 1 WHERE id = ?", (suggestion_id,))
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="Suggestion not found.")
        row = conn.execute("SELECT id, upvotes FROM suggestions WHERE id = ?", (suggestion_id,)).fetchone()
    return dict(row)


@app.patch("/api/suggestions/{suggestion_id}/status")
def update_suggestion_status(
    suggestion_id: int,
    body: SuggestionStatusRequest,
    user: dict[str, Any] = Depends(require_roles("reviewer", "director", "admin")),
) -> dict[str, Any]:
    new_status = body.status.strip().upper()
    if new_status not in SUGGESTION_STATUSES:
        raise HTTPException(status_code=400, detail=f"Invalid status. Allowed: {SUGGESTION_STATUSES}")
    now = utc_now_iso()
    with db_session() as conn:
        row = conn.execute("SELECT * FROM suggestions WHERE id = ?", (suggestion_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Suggestion not found.")
        conn.execute("UPDATE suggestions SET status = ?, updated_at = ? WHERE id = ?", (new_status, now, suggestion_id))
        record_event(
            conn=conn,
            actor=user["full_name"],
            role=user["role"],
            action_type="SUGGESTION_STATUS_UPDATED",
            entity_type="SUGGESTION",
            entity_id=suggestion_id,
            project_code=None,
            summary=f"Suggestion {row['suggestion_code']} marked {new_status}",
            payload={"suggestion_code": row["suggestion_code"], "from": row["status"], "to": new_status},
            timestamp=now,
        )
    return {"id": suggestion_id, "status": new_status}


# ---------------------------------------------------------------------------
# Hour-of-Need Search & Enterprise Data Source Connectors
# ---------------------------------------------------------------------------

@app.post("/api/search")
def search_knowledge_base(body: SearchRequest, _user: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
    return unified_search(
        body.query,
        source_types=body.source_types,
        airport_code=body.airport_code or None,
        project_id=body.project_id,
        limit=max(1, min(body.limit, 100)),
    )


@app.get("/api/sources")
def list_source_records(
    source_type: str | None = None,
    airport_code: str | None = None,
    _user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    clauses: list[str] = []
    params: list[Any] = []
    if source_type:
        clauses.append("sr.source_type = ?")
        params.append(source_type.upper())
    if airport_code:
        clauses.append("sr.airport_code = ?")
        params.append(airport_code.upper())
    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""

    with db_session() as conn:
        connectors = rows_to_dicts(conn.execute("SELECT * FROM connector_status ORDER BY source_type").fetchall())
        rows = conn.execute(
            f"""
            SELECT sr.*,
                   (SELECT GROUP_CONCAT(p.project_code, ', ')
                    FROM project_source_links l
                    JOIN projects p ON p.id = l.project_id
                    WHERE l.source_record_id = sr.id) AS linked_project_codes
            FROM source_records sr
            {where}
            ORDER BY sr.record_date DESC, sr.id DESC
            """,
            params,
        ).fetchall()

    items = []
    for r in rows:
        item = dict(r)
        item["metadata"] = json_loads(item.pop("metadata_json"), {})
        item["tags"] = json_loads(item.get("tags"), [])
        items.append(item)
    return {"connectors": connectors, "records": items}


@app.post("/api/sources/sync")
def trigger_connector_sync(user: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
    return sync_all_connectors(actor=user["full_name"], role=user["role"])


@app.post("/api/sources/ingest", status_code=status.HTTP_201_CREATED)
def ingest_manual_source_record(body: SourceIngestRequest, user: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
    src_type = body.source_type.upper()
    if src_type not in {"SAP", "EMAIL", "EOFFICE", "SCAN_DOC", "DATABASE"}:
        raise HTTPException(status_code=400, detail="source_type must be SAP, EMAIL, EOFFICE, SCAN_DOC, or DATABASE.")
    record = {
        "source_type": src_type,
        "external_ref": body.external_ref.strip().upper(),
        "airport_code": body.airport_code.strip().upper(),
        "title": body.title.strip(),
        "summary": body.summary.strip(),
        "content": body.content.strip(),
        "tags": [t.strip().lower() for t in body.tags if t.strip()],
        "record_date": body.record_date or utc_now_iso()[:10],
        "metadata": body.metadata,
    }
    inserted, rec_id = ingest_source_record(record, actor=user["full_name"], role=user["role"], sync_batch="MANUAL_INGEST")
    if not inserted:
        raise HTTPException(status_code=409, detail=f"Source record {record['external_ref']} already exists.")
    return {"id": rec_id, "external_ref": record["external_ref"], "ingested": True}


# ---------------------------------------------------------------------------
# Notifications
# ---------------------------------------------------------------------------

@app.get("/api/notifications")
def list_notifications(user: dict[str, Any] = Depends(get_current_user)) -> list[dict[str, Any]]:
    with db_session() as conn:
        rows = conn.execute(
            """
            SELECT * FROM notifications
            WHERE recipient_role IS NULL OR recipient_role = ?
            ORDER BY id DESC LIMIT 30
            """,
            (user["role"],),
        ).fetchall()
    return rows_to_dicts(rows)


@app.post("/api/notifications/mark-read")
def mark_notifications_read(user: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
    with db_session() as conn:
        conn.execute(
            "UPDATE notifications SET is_read = 1 WHERE recipient_role IS NULL OR recipient_role = ?",
            (user["role"],),
        )
    return {"ok": True}


# ---------------------------------------------------------------------------
# Blockchain Ledger Explorer & Integrity Audits
# ---------------------------------------------------------------------------

@app.get("/api/blockchain/blocks")
def get_blockchain_blocks(
    limit: int = 100,
    offset: int = 0,
    project_code: str | None = None,
    action_type: str | None = None,
    _user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    return list_blocks(limit=limit, offset=offset, project_code=project_code or None, action_type=action_type or None)


@app.get("/api/blockchain/verify")
def verify_blockchain(_user: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
    return verify_chain(include_file_checks=True)


@app.post("/api/blockchain/simulate-tamper")
def simulate_tamper(
    block_index: int | None = None,
    _user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    return simulate_tamper_detection(block_index=block_index)


@app.get("/api/blockchain/certificate")
def export_audit_certificate(user: dict[str, Any] = Depends(get_current_user)) -> JSONResponse:
    report = verify_chain(include_file_checks=True)
    blocks = list_blocks(limit=500)["items"]
    cert = {
        "certificate_type": "AEROCHAIN_KMS_BLOCKCHAIN_AUDIT_CERTIFICATE",
        "issued_at": utc_now_iso(),
        "issued_to": f"{user['full_name']} ({user['role']})",
        "chain_integrity": report,
        "block_count": len(blocks),
        "latest_block_hash": report["latest_block_hash"],
        "ledger_snapshot": blocks,
    }
    return JSONResponse(
        content=cert,
        headers={"Content-Disposition": 'attachment; filename="aerochain_audit_certificate.json"'},
    )


# ---------------------------------------------------------------------------
# Frontend Static Assets & SPA Fallback
# ---------------------------------------------------------------------------

if FRONTEND_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(FRONTEND_DIR)), name="static")


@app.get("/", response_class=HTMLResponse)
def serve_index():
    index_file = FRONTEND_DIR / "index.html"
    if not index_file.exists():
        return HTMLResponse("<h1>AeroChain KMS Backend Running</h1><p>Frontend assets not found.</p>")
    return FileResponse(str(index_file))
