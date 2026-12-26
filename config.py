"""Configuration constants for the Airport Licensing Blockchain KMS."""

from __future__ import annotations

import os
import secrets
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
UPLOADS_DIR = DATA_DIR / "uploads"
DB_PATH = DATA_DIR / "kms.db"
SECRET_FILE = DATA_DIR / ".secret_key"

FRONTEND_DIR = BASE_DIR / "frontend"

DATA_DIR.mkdir(parents=True, exist_ok=True)
UPLOADS_DIR.mkdir(parents=True, exist_ok=True)


def _load_or_create_secret() -> str:
    env_secret = os.environ.get("KMS_SECRET_KEY")
    if env_secret:
        return env_secret
    if SECRET_FILE.exists():
        stored = SECRET_FILE.read_text(encoding="utf-8").strip()
        if stored:
            return stored
    generated = secrets.token_hex(32)
    SECRET_FILE.write_text(generated, encoding="utf-8")
    return generated


JWT_SECRET = _load_or_create_secret()
JWT_ALGORITHM = "HS256"
JWT_EXPIRE_HOURS = 12
CHAIN_HMAC_KEY = os.environ.get("KMS_CHAIN_KEY", JWT_SECRET)
BLOCKCHAIN_DIFFICULTY = 2  # Fast PoW ("00..." prefix) for instant local demo responsiveness

MAX_UPLOAD_BYTES = 20 * 1024 * 1024  # 20 MB
ALLOWED_EXTENSIONS = {
    ".pdf", ".png", ".jpg", ".jpeg", ".gif", ".webp",
    ".txt", ".md", ".csv", ".json", ".xml",
    ".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx",
}

DATA_SOURCES = [
    {"id": "SAP", "label": "SAP ERP", "description": "POs, CAPEX, WBS elements, contracts & asset finance"},
    {"id": "EMAIL", "label": "E-mail", "description": "DGCA, HQ & Airport Director correspondence threads"},
    {"id": "EOFFICE", "label": "E-office", "description": "File notings, circulars, diary numbers & memos"},
    {"id": "SCAN_DOC", "label": "Scan Documents", "description": "Digitized certificates, NOCs, maps & OCR transcripts"},
    {"id": "DATABASE", "label": "Legacy Database", "description": "Aerodrome ops, RFFS, ILS calibration & compliance DB"},
]

DOCUMENT_CATEGORIES = [
    "Aerodrome Manual",
    "Safety Certificate",
    "NOC / Environmental Clearance",
    "Fire & Rescue Compliance (RFFS)",
    "Runway & Friction Inspection",
    "CNS / ATM Calibration",
    "Financial / SAP Proof",
    "Legal Undertaking",
    "License Application / Renewal",
    "Emergency Response Plan",
]

AIRPORTS = [
    {"code": "VIDP", "iata": "DEL", "name": "Indira Gandhi International Airport", "city": "New Delhi", "region": "Northern", "category": "4F"},
    {"code": "VABB", "iata": "BOM", "name": "Chhatrapati Shivaji Maharaj International Airport", "city": "Mumbai", "region": "Western", "category": "4E"},
    {"code": "VOBL", "iata": "BLR", "name": "Kempegowda International Airport", "city": "Bengaluru", "region": "Southern", "category": "4F"},
    {"code": "VOMM", "iata": "MAA", "name": "Chennai International Airport", "city": "Chennai", "region": "Southern", "category": "4E"},
    {"code": "VECC", "iata": "CCU", "name": "Netaji Subhas Chandra Bose International Airport", "city": "Kolkata", "region": "Eastern", "category": "4E"},
    {"code": "VOGO", "iata": "GOI", "name": "Goa International Airport (Dabolim)", "city": "Goa", "region": "Western", "category": "4D"},
]

ROLES = {
    "airport_officer": "Airport Licensing Officer",
    "reviewer": "Regional Licensing Reviewer",
    "director": "Executive Director (Final Approver)",
    "admin": "System & Blockchain Admin",
}

PROJECT_STATUSES = [
    "DRAFT",
    "SUBMITTED",
    "UNDER_REVIEW",
    "PENDING_FINAL",
    "APPROVED",
    "CHANGES_REQUESTED",
    "REJECTED",
]

SUGGESTION_STATUSES = [
    "OPEN",
    "UNDER_CONSIDERATION",
    "IMPLEMENTED",
    "CLOSED",
]
