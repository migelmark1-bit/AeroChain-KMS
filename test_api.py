"""End-to-end verification tests for AeroChain KMS."""

from __future__ import annotations

import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

# Isolate test database & uploads in a temporary directory so workspace data stays clean
_TMP_DIR = Path(tempfile.mkdtemp(prefix="aerochain_test_"))
import backend.config as cfg

cfg.DATA_DIR = _TMP_DIR
cfg.UPLOADS_DIR = _TMP_DIR / "uploads"
cfg.DB_PATH = _TMP_DIR / "kms.db"
cfg.UPLOADS_DIR.mkdir(parents=True, exist_ok=True)

import backend.database as db_mod
import backend.blockchain as bc_mod
import backend.seed as seed_mod
import backend.main as main_mod

db_mod.DB_PATH = cfg.DB_PATH
bc_mod.UPLOADS_DIR = cfg.UPLOADS_DIR
seed_mod.UPLOADS_DIR = cfg.UPLOADS_DIR
main_mod.UPLOADS_DIR = cfg.UPLOADS_DIR

from fastapi.testclient import TestClient


def _login(client: TestClient, username: str, password: str) -> str:
    res = client.post("/api/auth/login", json={"username": username, "password": password})
    assert res.status_code == 200, f"Login failed for {username}: {res.text}"
    return res.json()["access_token"]


def _auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def run_all_tests() -> None:
    try:
        with TestClient(main_mod.app) as client:
            # 1. Health & Frontend Shell
            assert client.get("/api/health").status_code == 200
            html_res = client.get("/")
            assert html_res.status_code == 200 and "AeroChain KMS" in html_res.text
            assert client.get("/static/styles.css").status_code == 200
            assert client.get("/static/app.js").status_code == 200

            # 2. RBAC & Authentication
            assert client.get("/api/dashboard/summary").status_code == 401
            officer_tok = _login(client, "officer.delhi", "Airport@123")
            reviewer_tok = _login(client, "reviewer.west", "Review@123")
            director_tok = _login(client, "director.hq", "Director@123")

            # 3. Dashboard Summary & Seeded 5 Data Sources
            summary = client.get("/api/dashboard/summary", headers=_auth(officer_tok)).json()
            assert summary["kpis"]["total_projects"] == 6
            assert summary["kpis"]["blockchain_valid"] is True
            assert summary["kpis"]["blockchain_height"] > 20
            for src in ("SAP", "EMAIL", "EOFFICE", "SCAN_DOC", "DATABASE", "OFFICER_UPLOAD"):
                assert summary["source_breakdown"][src] >= 1, f"Missing source: {src}"

            # 4. Hour-of-Need Cross-Source Search
            search_res = client.post(
                "/api/search",
                headers=_auth(officer_tok),
                json={"query": "runway friction VABB"},
            ).json()
            assert search_res["total"] >= 4
            returned_sources = {item["source_type"] for item in search_res["items"]}
            assert {"SAP", "EMAIL", "EOFFICE", "SCAN_DOC", "DATABASE"}.intersection(returned_sources)

            # 5. Create Project + Auto-Link
            proj_res = client.post(
                "/api/projects",
                headers=_auth(officer_tok),
                json={
                    "project_code": "LIC-DEL-2026-99",
                    "title": "Runway 29/11 Lighting Backup Compliance Test",
                    "airport_code": "VIDP",
                    "license_type": "Safety Amendment",
                    "priority": "HIGH",
                    "description": "Test project verifying auto-linking of VIDP CAT-III-B lighting SAP and eOffice records.",
                    "tags": ["runway", "lighting", "cat-iii"],
                },
            )
            assert proj_res.status_code == 201, proj_res.text
            pid = proj_res.json()["id"]
            assert proj_res.json()["auto_linked_count"] >= 2

            # 6. Real File Upload + SHA-256 Verification
            upload_res = client.post(
                "/api/documents/upload",
                headers=_auth(officer_tok),
                data={
                    "title": "CAT-III-B Inspection Evidence",
                    "airport_code": "VIDP",
                    "project_id": str(pid),
                    "category": "Runway & Friction Inspection",
                    "description": "Uploaded evidence packet for automated test.",
                    "tags": "runway,cat-iii,lighting",
                },
                files={"file": ("vidp_evidence.txt", b"Runway 29/11 lighting intensity verified 100% compliant.", "text/plain")},
            )
            assert upload_res.status_code == 201, upload_res.text
            did = upload_res.json()["id"]
            assert upload_res.json()["integrity_status"] == "VERIFIED"

            verify_doc = client.get(f"/api/documents/{did}/verify", headers=_auth(officer_tok)).json()
            assert verify_doc["integrity_status"] == "VERIFIED"
            assert len(verify_doc["blockchain_proofs"]) >= 1

            # 7. Multi-Stage RBAC Approval Workflow
            # Officer submits
            s1 = client.post(f"/api/projects/{pid}/transition", headers=_auth(officer_tok), json={"action": "SUBMIT", "remarks": "Ready"})
            assert s1.status_code == 200 and s1.json()["to_status"] == "SUBMITTED"
            # Officer CANNOT approve Stage 1
            denied = client.post(f"/api/projects/{pid}/transition", headers=_auth(officer_tok), json={"action": "APPROVE"})
            assert denied.status_code == 403
            # Reviewer approves Stage 1 -> PENDING_FINAL
            s2 = client.post(f"/api/projects/{pid}/transition", headers=_auth(reviewer_tok), json={"action": "APPROVE", "remarks": "Verified"})
            assert s2.status_code == 200 and s2.json()["to_status"] == "PENDING_FINAL"
            # Reviewer CANNOT grant final approval
            denied2 = client.post(f"/api/projects/{pid}/transition", headers=_auth(reviewer_tok), json={"action": "APPROVE"})
            assert denied2.status_code == 403
            # Director grants final approval -> APPROVED
            s3 = client.post(f"/api/projects/{pid}/transition", headers=_auth(director_tok), json={"action": "APPROVE", "remarks": "Signed"})
            assert s3.status_code == 200 and s3.json()["to_status"] == "APPROVED"

            # 8. Export Printable Dossier
            dossier = client.get(f"/api/projects/{pid}/dossier", headers=_auth(director_tok))
            assert dossier.status_code == 200 and "LIC-DEL-2026-99" in dossier.text

            # 9. Sync All 5 Data Source Connectors
            sync_res = client.post("/api/sources/sync", headers=_auth(officer_tok)).json()
            assert sync_res["new_records_count"] == 5
            assert sync_res["new_links_created"] >= 1
            # Re-sync is idempotent
            sync_res2 = client.post("/api/sources/sync", headers=_auth(officer_tok)).json()
            assert sync_res2["new_records_count"] == 0

            # 10. Suggestions + Comment + Upvote + Status
            sug = client.post(
                "/api/suggestions",
                headers=_auth(officer_tok),
                json={
                    "project_id": pid,
                    "title": "Add automated lighting lux telemetry feed",
                    "category": "SAFETY",
                    "priority": "HIGH",
                    "body": "Stream nightly lux sensor telemetry directly into the licensing portal.",
                },
            )
            assert sug.status_code == 201
            sid = sug.json()["id"]
            assert client.post(f"/api/suggestions/{sid}/upvote", headers=_auth(reviewer_tok)).json()["upvotes"] == 2
            cmt = client.post(f"/api/suggestions/{sid}/comments", headers=_auth(reviewer_tok), json={"body": "Great recommendation."})
            assert cmt.status_code == 201
            st_upd = client.patch(f"/api/suggestions/{sid}/status", headers=_auth(director_tok), json={"status": "IMPLEMENTED"})
            assert st_upd.status_code == 200 and st_upd.json()["status"] == "IMPLEMENTED"

            # 11. Blockchain Integrity + Non-Destructive Tamper Detection + Certificate Export
            verify_all = client.get("/api/blockchain/verify", headers=_auth(director_tok)).json()
            assert verify_all["valid"] is True and verify_all["tampered_files"] == 0

            sim = client.post("/api/blockchain/simulate-tamper", headers=_auth(director_tok)).json()
            assert sim["detected"] is True
            assert sim["original_block_hash"] != sim["tampered_block_hash"]

            cert = client.get("/api/blockchain/certificate", headers=_auth(director_tok))
            assert cert.status_code == 200 and cert.json()["chain_integrity"]["valid"] is True

            # 12. Real Disk-File Tamper Detection Check
            target_file = cfg.UPLOADS_DIR / upload_res.json()["stored_name"]
            target_file.write_bytes(b"TAMPERED BY UNAUTHORIZED ACTOR")
            verify_after_tamper = client.get("/api/blockchain/verify", headers=_auth(director_tok)).json()
            assert verify_after_tamper["valid"] is False
            assert verify_after_tamper["tampered_files"] == 1

            print("ALL 12 END-TO-END TEST SUITES PASSED!")
    finally:
        shutil.rmtree(_TMP_DIR, ignore_errors=True)


if __name__ == "__main__":
    run_all_tests()
