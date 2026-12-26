# AeroChain KMS — Knowledge Management System through Blockchain (Airport Licensing)

A full-stack, tamper-evident web application prototype for **Airport Licensing** built with **FastAPI**, **SQLite**, a built-in **permissioned SHA-256 blockchain ledger**, and an offline-ready modern command-center UI.

## Key Capabilities

1. **Permissioned SHA-256 Blockchain Ledger (`backend/blockchain.py`)**
   - Every critical event (project creation, officer file upload, source ingestion/link, approval decision, suggestion milestone) is sealed into a chained block with canonical payload hash, Merkle root, previous block hash, lightweight Proof-of-Work nonce, and HMAC-SHA256 authority node signature.
   - Live **Chain & File Integrity Verification** recomputes every block and compares every uploaded file's disk SHA-256 against the ledger.
   - Non-destructive **Simulate Tamper Test** demonstrates immediate cryptographic divergence detection without corrupting the live database.
   - Exportable **Blockchain Audit Certificate (JSON)**.

2. **5 Heterogeneous Data Source Connectors (`backend/connectors.py`)**
   - **SAP ERP** (POs, CAPEX, WBS elements, asset registers)
   - **E-mail** (DGCA, HQ & Airport Director correspondence)
   - **E-office** (File notings, diary numbers, circulars, sign-off memos)
   - **Scan Documents** (OCR transcripts, signed NOCs, survey certificates)
   - **Legacy Database** (Aerodrome registry, friction logs, RFFS readiness, CNS/ATM uptime)
   - One-click **Sync All 5 Sources** pulls delta records, anchors them on the blockchain, and auto-links them to matching projects.

3. **Concerned Officer Uploads (`backend/main.py`)**
   - Drag-and-drop real file upload with extension/size validation, automatic SHA-256 fingerprinting, metadata tagging, optional OCR transcript, expiry tracking, live integrity verification badge, and proof modal.

4. **Seamless Multi-Stage Approval Process, Monitoring & Suggestions**
   - RBAC workflow: `DRAFT → SUBMITTED → UNDER_REVIEW → PENDING_FINAL → APPROVED` (plus `CHANGES_REQUESTED` / `REJECTED`).
   - Centralized executive monitoring dashboard with KPI cards, source distribution charts, approval funnel, airport-wise compliance table, expiring license watchlist, and live notifications.
   - Collaborative **Suggestions Hub** with upvotes, threaded comments, and status workflow.

5. **"Hour-of-Need" Retrieval & Project 360° Hub (`backend/search_engine.py`)**
   - Weighted BM25-inspired cross-source search (`Ctrl+K`) with source/airport/project filters, matched-keyword highlighting, relevance scoring, and instant jump to linked projects.
   - Printable **Emergency / Hour-of-Need Project Dossier** compiling all linked cross-source evidence, uploaded documents, approval trail, and blockchain proofs.

## Quick Start

```powershell
cd airport_licensing_kms
py -3.11 run.py
```

Then open **http://127.0.0.1:8080** in your browser.

> If `fastapi`, `uvicorn`, `PyJWT`, or `python-multipart` are missing in another environment, install with:
> `pip install -r requirements.txt`

## Demo Credentials (One-Click Sign-In Available on Login Screen)

| Persona | Username | Password | Role |
|---|---|---|---|
| Rajesh Sharma (DEL) | `officer.delhi` | `Airport@123` | `airport_officer` |
| Priya Nair (BOM) | `officer.mumbai` | `Airport@123` | `airport_officer` |
| Capt. Arjun Mehta (DGCA) | `reviewer.west` | `Review@123` | `reviewer` |
| Dr. Sunita Rao (HQ) | `director.hq` | `Director@123` | `director` |
| Vikram Kulkarni | `admin.chain` | `Admin@123` | `admin` |

## Project Structure

```
airport_licensing_kms/
├── backend/
│   ├── config.py          # Paths, constants, airports, sources, roles
│   ├── database.py        # SQLite schema & session helpers
│   ├── security.py        # PBKDF2-SHA256 passwords, JWT & RBAC guards
│   ├── blockchain.py      # SHA-256 hash-chain ledger, Merkle root & tamper checks
│   ├── search_engine.py   # Weighted cross-source search & auto-linker
│   ├── connectors.py      # SAP, E-mail, E-office, Scan Doc & DB adapters
│   ├── seed.py            # Seeded Indian airport licensing demo dataset
│   └── main.py            # FastAPI REST API + printable dossier + static host
├── frontend/
│   ├── index.html         # Single-page command center UI shell
│   ├── styles.css         # Aviation-grade light/navy design system
│   └── app.js             # Complete interactive SPA logic
├── tests/
│   └── test_api.py        # Automated end-to-end verification tests
├── requirements.txt
└── run.py
```

## Running Automated Tests

```powershell
py -3.11 tests/test_api.py
```
