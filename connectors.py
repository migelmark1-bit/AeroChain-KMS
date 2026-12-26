"""Simulated enterprise data source connectors for SAP, E-mail, E-office, Scan Docs, and Database.

Each connector models realistic Airport Licensing payloads, computes SHA-256 content fingerprints,
ingests new records idempotently, anchors batch ingestion on the blockchain ledger, and triggers
automatic project linking.
"""

from __future__ import annotations

from typing import Any

from .blockchain import record_event, sha256_text
from .database import db_session, json_dumps, utc_now_iso
from .search_engine import auto_link_all_projects

CONNECTOR_DEFS = [
    ("SAP", "SAP S/4HANA ERP", "sap-rfc://aai-erp.internal/PP-LIC"),
    ("EMAIL", "Exchange E-mail Gateway", "imap://licensing-cell@aai.aero"),
    ("EOFFICE", "NIC eOffice File Tracker", "https://eoffice.aai.internal/api/v2"),
    ("SCAN_DOC", "DMS & OCR Scan Vault", "s3://airport-scans-ocr/licensing"),
    ("DATABASE", "Legacy Aerodrome Compliance DB", "jdbc:oracle://ops-db.internal/AERO"),
]

# Additional records discovered when an admin/officer clicks "Sync All Sources"
INCREMENTAL_SYNC_FEED: list[dict[str, Any]] = [
    {
        "source_type": "SAP",
        "external_ref": "SAP-PO-2026-9104",
        "airport_code": "VIDP",
        "title": "Runway 29/11 Centerline LED Lighting Phase-II Release Order",
        "summary": "CAPEX PO INR 6.45 Cr approved under WBS LIC-DEL-2026-01 for CAT-III-B lighting compliance.",
        "content": (
            "SAP Purchase Order SAP-PO-2026-9104 released to Aerolight Systems Pvt Ltd for Runway 29/11 "
            "centerline and touchdown zone LED fixture replacement at Indira Gandhi International Airport (VIDP). "
            "Cost Center: DEL-OPS-440. Linked Project: LIC-DEL-2026-01. Delivery milestone verified against "
            "DGCA Aerodrome Lighting inspection checklist item AL-14. Amount INR 6,45,00,000."
        ),
        "metadata": {"vendor": "Aerolight Systems Pvt Ltd", "wbs": "WBS-DEL-CAT3B-02", "amount_inr": 64500000, "sap_status": "RELEASED"},
        "tags": ["runway", "lighting", "cat-iii", "capex", "po", "LIC-DEL-2026-01"],
        "record_date": "2026-12-20",
    },
    {
        "source_type": "EMAIL",
        "external_ref": "MAIL-DGCA-2026-3812",
        "airport_code": "VABB",
        "title": "RE: Pre-Renewal Joint Friction Test Schedule for Runway 09/27",
        "summary": "DGCA Western Region confirms friction measurement slots and Mu-meter calibration requirement.",
        "content": (
            "From: ddg.wr@dgca.gov.in | To: apd.mumbai@aai.aero | Subject: Pre-Renewal Joint Friction Test VABB. "
            "Joint runway surface friction evaluation for Runway 09/27 is scheduled for 28 Dec 2026 between 0130-0430 IST. "
            "Ensure calibrated continuous friction measuring equipment (CFME) certificate and rubber deposit removal logs "
            "are attached under project LIC-BOM-2026-02 prior to inspection."
        ),
        "metadata": {"from": "ddg.wr@dgca.gov.in", "to": "apd.mumbai@aai.aero", "attachments": 2, "thread_id": "THR-BOM-FRICTION"},
        "tags": ["friction", "runway", "dgca", "inspection", "renewal", "LIC-BOM-2026-02"],
        "record_date": "2026-12-22",
    },
    {
        "source_type": "EOFFICE",
        "external_ref": "EOF-2026-BLR-7741",
        "airport_code": "VOBL",
        "title": "eOffice File Noting: ARFF Vehicle Procurement Concurrence",
        "summary": "Finance & Operations note concurring Category 10 crash fire tender commissioning for South Runway.",
        "content": (
            "File No. AAI/LIC/SR/VOBL/2026/7741 — Diary #11489. Concurrence granted for induction of two Rosenbauer "
            "Panther 6x6 Crash Fire Tenders supporting RFFS Category 10 upgrade linked to LIC-BLR-2026-03. "
            "Response time drill report demonstrates 2m 24s to runway threshold (compliant with ICAO Annex 14 <= 3m)."
        ),
        "metadata": {"file_no": "AAI/LIC/SR/VOBL/2026/7741", "diary_no": "11489", "department": "Fire & Rescue Directorate"},
        "tags": ["rffs", "fire", "category-10", "south-runway", "icao", "LIC-BLR-2026-03"],
        "record_date": "2026-12-23",
    },
    {
        "source_type": "SCAN_DOC",
        "external_ref": "SCAN-OCR-MAA-5519",
        "airport_code": "VOMM",
        "title": "Scanned Certificate: Coastal Zone Environmental NOC Extension",
        "summary": "OCR-extracted MoEFCC addendum extending apron expansion environmental clearance through 2029.",
        "content": (
            "OCR Transcript (Confidence 97.4%): Ministry of Environment, Forest and Climate Change letter "
            "F.No. 10-44/2026-IA-III. Environmental Clearance extension granted for Parallel Taxiway & Apron Bay 31-38 "
            "expansion at Chennai International Airport (VOMM). Valid up to 31 December 2029 subject to quarterly "
            "noise contour monitoring and stormwater runoff test submissions. Linked to LIC-MAA-2026-04."
        ),
        "metadata": {"ocr_confidence": 97.4, "pages": 6, "issuing_authority": "MoEFCC"},
        "tags": ["noc", "environmental", "apron", "taxiway", "clearance", "LIC-MAA-2026-04"],
        "record_date": "2026-12-24",
    },
    {
        "source_type": "DATABASE",
        "external_ref": "DB-OPS-CCU-9082",
        "airport_code": "VECC",
        "title": "ILS Localizer & Glide Path Flight Calibration Sync Record",
        "summary": "Updated periodic flight inspection status: Runway 19L ILS PASSED, next calibration due Jun 2027.",
        "content": (
            "Legacy Compliance DB Table: NAVAIDS_CALIBRATION | Aerodrome: VECC | Facility: ILS-19L | "
            "Inspection Unit: FIU-02 | Date: 2026-12-18 | Localizer Alignment: +0.02 DDM (PASS) | "
            "Glide Path Angle: 3.00 deg (PASS) | DME Accuracy: 0.04 NM (PASS) | Next Due: 2027-06-18. "
            "Referenced in project LIC-CCU-2026-05."
        ),
        "metadata": {"table": "NAVAIDS_CALIBRATION", "facility": "ILS-19L", "result": "PASS", "next_due": "2027-06-18"},
        "tags": ["ils", "calibration", "cns", "atm", "navaids", "LIC-CCU-2026-05"],
        "record_date": "2026-12-19",
    },
]


def ensure_connector_rows() -> None:
    now = utc_now_iso()
    with db_session() as conn:
        for src_type, display, endpoint in CONNECTOR_DEFS:
            cnt = int(
                conn.execute("SELECT COUNT(*) AS cnt FROM source_records WHERE source_type = ?", (src_type,)).fetchone()["cnt"]
            )
            conn.execute(
                """
                INSERT INTO connector_status (source_type, display_name, endpoint_label, status, last_sync_at, records_count, sync_notes)
                VALUES (?, ?, ?, 'CONNECTED', ?, ?, 'Ready for real-time & batch sync')
                ON CONFLICT(source_type) DO UPDATE SET records_count = excluded.records_count
                """,
                (src_type, display, endpoint, now, cnt),
            )


def ingest_source_record(record: dict[str, Any], *, actor: str, role: str, sync_batch: str = "MANUAL", conn=None) -> tuple[bool, int]:
    """Insert a source record idempotently and return (was_inserted, record_id)."""
    payload_for_hash = {
        "source_type": record["source_type"],
        "external_ref": record["external_ref"],
        "airport_code": record["airport_code"],
        "title": record["title"],
        "content": record["content"],
        "record_date": record["record_date"],
    }
    content_hash = sha256_text(json_dumps(payload_for_hash))
    now = utc_now_iso()

    def _run(c):
        existing = c.execute(
            "SELECT id FROM source_records WHERE external_ref = ?",
            (record["external_ref"],),
        ).fetchone()
        if existing:
            return False, int(existing["id"])
        cur = c.execute(
            """
            INSERT INTO source_records (
                source_type, external_ref, airport_code, title, summary, content,
                metadata_json, tags, record_date, content_hash, ingested_at, sync_batch
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                record["source_type"],
                record["external_ref"],
                record["airport_code"],
                record["title"],
                record["summary"],
                record["content"],
                json_dumps(record.get("metadata", {})),
                json_dumps(record.get("tags", [])),
                record["record_date"],
                content_hash,
                now,
                sync_batch,
            ),
        )
        rec_id = int(cur.lastrowid)
        return True, rec_id

    if conn is not None:
        return _run(conn)
    with db_session() as new_conn:
        inserted, rec_id = _run(new_conn)
        if inserted:
            record_event(
                conn=new_conn,
                actor=actor,
                role=role,
                action_type="SOURCE_RECORD_INGESTED",
                entity_type="SOURCE_RECORD",
                entity_id=rec_id,
                project_code=None,
                summary=f"Ingested {record['source_type']} record {record['external_ref']} ({record['airport_code']})",
                payload={
                    "source_type": record["source_type"],
                    "external_ref": record["external_ref"],
                    "airport_code": record["airport_code"],
                    "content_hash": content_hash,
                    "sync_batch": sync_batch,
                },
                timestamp=now,
            )
        return inserted, rec_id


def sync_all_connectors(*, actor: str, role: str) -> dict[str, Any]:
    """Pull incremental updates across all 5 enterprise connectors, anchor on chain, and auto-link."""
    batch_id = f"SYNC-{utc_now_iso().replace(':', '').replace('-', '')}"
    newly_ingested: list[dict[str, Any]] = []
    now = utc_now_iso()

    with db_session() as conn:
        for rec in INCREMENTAL_SYNC_FEED:
            inserted, rec_id = ingest_source_record(rec, actor=actor, role=role, sync_batch=batch_id, conn=conn)
            if inserted:
                newly_ingested.append({
                    "id": rec_id,
                    "source_type": rec["source_type"],
                    "external_ref": rec["external_ref"],
                    "airport_code": rec["airport_code"],
                    "title": rec["title"],
                })

        for src_type, display, endpoint in CONNECTOR_DEFS:
            cnt = int(
                conn.execute("SELECT COUNT(*) AS cnt FROM source_records WHERE source_type = ?", (src_type,)).fetchone()["cnt"]
            )
            added_for_src = sum(1 for x in newly_ingested if x["source_type"] == src_type)
            note = (
                f"Synced {added_for_src} new record(s) in batch {batch_id}"
                if added_for_src
                else "Up to date (no new delta records)"
            )
            conn.execute(
                """
                UPDATE connector_status
                SET status = 'CONNECTED', last_sync_at = ?, records_count = ?, sync_notes = ?
                WHERE source_type = ?
                """,
                (now, cnt, note, src_type),
            )

        record_event(
            conn=conn,
            actor=actor,
            role=role,
            action_type="CONNECTOR_SYNC",
            entity_type="CONNECTOR_POOL",
            entity_id=batch_id,
            project_code="GLOBAL",
            summary=f"Synchronized 5 data source connectors ({len(newly_ingested)} new records ingested)",
            payload={
                "batch_id": batch_id,
                "new_records": len(newly_ingested),
                "refs": [r["external_ref"] for r in newly_ingested],
            },
            timestamp=now,
        )

    new_links = auto_link_all_projects(actor=actor, role=role)
    return {
        "batch_id": batch_id,
        "synced_at": now,
        "new_records_count": len(newly_ingested),
        "new_records": newly_ingested,
        "new_links_created": new_links,
    }
