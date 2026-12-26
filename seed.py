"""Realistic seed dataset for the Airport Licensing Blockchain KMS."""

from __future__ import annotations

from .blockchain import ensure_genesis_block, record_event, sha256_file
from .config import AIRPORTS, UPLOADS_DIR
from .connectors import ensure_connector_rows, ingest_source_record
from .database import db_session, json_dumps, utc_now_iso
from .search_engine import auto_link_all_projects
from .security import hash_password

DEMO_USERS = [
    ("officer.delhi", "Rajesh Sharma", "rajesh.sharma@aai.aero", "Airport@123", "airport_officer", "VIDP", "Airport Licensing Officer (DEL)"),
    ("officer.mumbai", "Priya Nair", "priya.nair@aai.aero", "Airport@123", "airport_officer", "VABB", "Airport Licensing Officer (BOM)"),
    ("reviewer.west", "Capt. Arjun Mehta", "arjun.mehta@dgca.gov.in", "Review@123", "reviewer", None, "Regional Licensing Reviewer"),
    ("director.hq", "Dr. Sunita Rao", "sunita.rao@aai.aero", "Director@123", "director", None, "Executive Director — Licensing"),
    ("admin.chain", "Vikram Kulkarni", "vikram.admin@aai.aero", "Admin@123", "admin", None, "System & Blockchain Administrator"),
]

PROJECTS = [
    {
        "project_code": "LIC-DEL-2026-01",
        "title": "Runway 29/11 CAT-III-B Aerodrome License Renewal",
        "airport_code": "VIDP",
        "license_type": "Aerodrome License Renewal (4F)",
        "status": "PENDING_FINAL",
        "priority": "CRITICAL",
        "description": "Biennial renewal package covering CAT-III-B low visibility lighting, RFFS Cat 10 readiness, obstacle limitation surfaces survey, and updated Aerodrome Manual Rev 8.4.",
        "owner_username": "officer.delhi",
        "target_date": "2027-01-15",
        "license_expiry_date": "2027-02-28",
        "compliance_score": 92,
        "tags": ["runway", "cat-iii", "lighting", "aerodrome-manual", "rffs", "renewal"],
    },
    {
        "project_code": "LIC-BOM-2026-02",
        "title": "Runway 09/27 Resurfacing & Friction Compliance Certification",
        "airport_code": "VABB",
        "license_type": "Safety & Runway Amendment",
        "status": "UNDER_REVIEW",
        "priority": "HIGH",
        "description": "Post-overlay Mu-meter friction verification, runway marking retro-reflectivity audit, and DGCA joint safety assessment for main runway operations.",
        "owner_username": "officer.mumbai",
        "target_date": "2027-01-22",
        "license_expiry_date": "2027-03-15",
        "compliance_score": 84,
        "tags": ["runway", "friction", "resurfacing", "marking", "dgca", "safety"],
    },
    {
        "project_code": "LIC-BLR-2026-03",
        "title": "South Runway RFFS Category 10 Upgrade Licensing",
        "airport_code": "VOBL",
        "license_type": "Facility Upgrade License",
        "status": "SUBMITTED",
        "priority": "HIGH",
        "description": "Licensing clearance for upgraded Crash Fire Tender fleet, secondary fire station commissioning, and 3-minute threshold response time drills.",
        "owner_username": "officer.delhi",
        "target_date": "2027-02-10",
        "license_expiry_date": "2027-06-30",
        "compliance_score": 78,
        "tags": ["rffs", "fire", "category-10", "south-runway", "emergency", "arff"],
    },
    {
        "project_code": "LIC-MAA-2026-04",
        "title": "Parallel Taxiway & Apron Bay 31-38 Environmental NOC & Expansion",
        "airport_code": "VOMM",
        "license_type": "Expansion & NOC Clearance",
        "status": "CHANGES_REQUESTED",
        "priority": "MEDIUM",
        "description": "Licensing amendment for eight new Code-E parking bays, parallel taxiway fillets, stormwater drainage assessment, and MoEFCC environmental clearance addendum.",
        "owner_username": "officer.mumbai",
        "target_date": "2027-03-01",
        "license_expiry_date": "2027-05-20",
        "compliance_score": 68,
        "tags": ["apron", "taxiway", "noc", "environmental", "drainage", "expansion"],
    },
    {
        "project_code": "LIC-CCU-2026-05",
        "title": "Runway 19L ILS & CNS/ATM Periodic Calibration Certification",
        "airport_code": "VECC",
        "license_type": "CNS/ATM Compliance",
        "status": "APPROVED",
        "priority": "MEDIUM",
        "description": "Flight inspection validation for Localizer, Glide Path, DME, and AWOS sensors supporting precision approach operations on Runway 19L.",
        "owner_username": "officer.delhi",
        "target_date": "2026-12-10",
        "license_expiry_date": "2027-09-30",
        "compliance_score": 97,
        "tags": ["ils", "calibration", "cns", "atm", "navaids", "precision-approach"],
    },
    {
        "project_code": "LIC-GOI-2026-06",
        "title": "Dabolim Emergency Response Plan & Wildlife Hazard Renewal",
        "airport_code": "VOGO",
        "license_type": "Safety Management Renewal",
        "status": "DRAFT",
        "priority": "LOW",
        "description": "Updated Aerodrome Emergency Plan (AEP), coastal bird-strike mitigation SOP, and mutual-aid MoU renewal with state fire and naval stations.",
        "owner_username": "officer.mumbai",
        "target_date": "2027-04-05",
        "license_expiry_date": "2027-07-15",
        "compliance_score": 55,
        "tags": ["emergency", "wildlife", "bird-strike", "aep", "safety", "mou"],
    },
]

SOURCE_RECORDS = [
    # --- SAP ---
    {
        "source_type": "SAP", "external_ref": "SAP-PO-2026-4410", "airport_code": "VIDP",
        "title": "CAPEX Approval: Runway 29/11 AGL Regulator & UPS Backup",
        "summary": "SAP WBS order INR 4.80 Cr for airfield ground lighting redundancy supporting CAT-III-B renewal.",
        "content": "SAP WBS Element WBS-DEL-AGL-2026 under project LIC-DEL-2026-01. Approved PO INR 4,80,00,000 for 8 Constant Current Regulators and dual UPS switchover panels at Substation-2, Indira Gandhi International Airport (VIDP). Vendor: Siemens Aviation India. Status: Goods Receipt Completed.",
        "metadata": {"vendor": "Siemens Aviation India", "wbs": "WBS-DEL-AGL-2026", "amount_inr": 48000000, "po_status": "GR_COMPLETED"},
        "tags": ["runway", "lighting", "cat-iii", "capex", "po", "LIC-DEL-2026-01"], "record_date": "2026-10-14",
    },
    {
        "source_type": "SAP", "external_ref": "SAP-PO-2026-5208", "airport_code": "VABB",
        "title": "Asphalt Polymer Overlay & Rubber Removal Service Contract",
        "summary": "Contract INR 3.12 Cr for Runway 09/27 friction restoration and thermoplastic marking.",
        "content": "SAP Service Order SAP-PO-2026-5208 linked to LIC-BOM-2026-02. Covers high-pressure water blasting rubber removal, polymer modified bitumen patching, and high-visibility runway marking at VABB. Amount INR 3,12,00,000. Vendor: InfraAero Works Ltd.",
        "metadata": {"vendor": "InfraAero Works Ltd", "wbs": "WBS-BOM-RWY-09", "amount_inr": 31200000, "po_status": "IN_PROGRESS"},
        "tags": ["runway", "friction", "resurfacing", "marking", "contract", "LIC-BOM-2026-02"], "record_date": "2026-11-02",
    },
    {
        "source_type": "SAP", "external_ref": "SAP-AST-2026-6031", "airport_code": "VOBL",
        "title": "Asset Master: Crash Fire Tender Fleet Depreciation & Readiness",
        "summary": "SAP Asset Register entry for 4 existing ARFF tenders + budget allocation for 2 new Cat-10 units.",
        "content": "SAP Asset Class 4200-ARFF at VOBL. Total fleet readiness verified at 98.4%. Capital budget allocation INR 18.20 Cr reserved for RFFS Category 10 upgrade under project LIC-BLR-2026-03.",
        "metadata": {"asset_class": "4200-ARFF", "budget_inr": 182000000, "readiness_pct": 98.4},
        "tags": ["rffs", "fire", "category-10", "arff", "asset", "LIC-BLR-2026-03"], "record_date": "2026-10-28",
    },
    {
        "source_type": "SAP", "external_ref": "SAP-PO-2026-7112", "airport_code": "VOMM",
        "title": "Civil Works Package: Apron Bay 31-38 Pavement & Culverts",
        "summary": "SAP payment milestone released for rigid pavement slabs and stormwater box culverts.",
        "content": "SAP PO SAP-PO-2026-7112 for Chennai International Airport (VOMM) parallel taxiway and apron expansion bays 31-38. Includes drainage box culverts and oil-water separator tanks required for MoEFCC environmental compliance under LIC-MAA-2026-04.",
        "metadata": {"vendor": "Southern Civil Infra", "amount_inr": 265000000, "milestone": "M3-65%"},
        "tags": ["apron", "taxiway", "drainage", "expansion", "LIC-MAA-2026-04"], "record_date": "2026-11-18",
    },
    {
        "source_type": "SAP", "external_ref": "SAP-PO-2026-3994", "airport_code": "VECC",
        "title": "Flight Calibration Service Invoice — FIU Runway 19L ILS",
        "summary": "Processed invoice for periodic flight inspection of ILS, DME and AWOS at Kolkata.",
        "content": "SAP Invoice verified under LIC-CCU-2026-05 for FIU-02 calibration flight hours covering VECC Runway 19L Localizer, Glide Path, and Marker Beacons. Amount INR 24,50,000 settled.",
        "metadata": {"cost_center": "CCU-CNS-110", "amount_inr": 2450000, "po_status": "SETTLED"},
        "tags": ["ils", "calibration", "cns", "atm", "navaids", "LIC-CCU-2026-05"], "record_date": "2026-11-29",
    },

    # --- EMAIL ---
    {
        "source_type": "EMAIL", "external_ref": "MAIL-DGCA-2026-1104", "airport_code": "VIDP",
        "title": "DGCA Audit Observation Closure — Aerodrome Manual Rev 8.4",
        "summary": "HQ confirms closure of all 4 minor observations from Oct 2026 ramp and lighting audit.",
        "content": "From: dir.aerodrome@dgca.gov.in | To: apd.delhi@aai.aero | Subject: LIC-DEL-2026-01 Audit Closure Confirmation. All four minor non-conformities regarding signage luminance and LVP holding point markings at VIDP have been verified closed. Proceed with final executive sign-off for CAT-III-B aerodrome license renewal.",
        "metadata": {"from": "dir.aerodrome@dgca.gov.in", "to": "apd.delhi@aai.aero", "attachments": 1},
        "tags": ["dgca", "audit", "aerodrome-manual", "cat-iii", "renewal", "LIC-DEL-2026-01"], "record_date": "2026-12-08",
    },
    {
        "source_type": "EMAIL", "external_ref": "MAIL-OPS-2026-2291", "airport_code": "VABB",
        "title": "Airline Consultative Committee Feedback on RWY 09/27 Resurfacing",
        "summary": "AOC airlines confirm night closure window readiness and wet-runway braking reports.",
        "content": "From: chair.aoc@mumbai-airlines.org | To: priya.nair@aai.aero | Subject: Runway 09/27 Overlay & Friction Reports. Participating carriers noted improved braking action on RWY 09/27 following rubber removal. Request final Mu-meter friction coefficient certificate under LIC-BOM-2026-02 before monsoon schedule filing.",
        "metadata": {"from": "chair.aoc@mumbai-airlines.org", "to": "priya.nair@aai.aero", "attachments": 0},
        "tags": ["runway", "friction", "resurfacing", "safety", "LIC-BOM-2026-02"], "record_date": "2026-12-11",
    },
    {
        "source_type": "EMAIL", "external_ref": "MAIL-FIRE-2026-1884", "airport_code": "VOBL",
        "title": "Joint Drill Notice: South Runway 3-Minute ARFF Response Test",
        "summary": "Fire Chief schedules full-scale foam discharge and threshold response time drill.",
        "content": "From: cfo.vobl@aai.aero | To: arjun.mehta@dgca.gov.in | Subject: South Runway Cat-10 Drill Confirmation. Mock emergency response drill for LIC-BLR-2026-03 achieved 2m 24s response time to Runway 27L threshold with 24,000L foam discharge rate verified.",
        "metadata": {"from": "cfo.vobl@aai.aero", "to": "arjun.mehta@dgca.gov.in", "attachments": 3},
        "tags": ["rffs", "fire", "category-10", "emergency", "arff", "LIC-BLR-2026-03"], "record_date": "2026-12-03",
    },
    {
        "source_type": "EMAIL", "external_ref": "MAIL-ENV-2026-3041", "airport_code": "VOMM",
        "title": "Clarification Required: Stormwater Runoff Sampling for Bays 31-38",
        "summary": "Regional reviewer flags missing Q4 turbidity & oil-grease lab report for apron expansion.",
        "content": "From: env.cell@aai.aero | To: priya.nair@aai.aero | Subject: Action Needed — LIC-MAA-2026-04 Drainage Data. Please upload accredited NABL lab runoff test report and revised apron stormwater contour map before regional review can approve the environmental NOC amendment.",
        "metadata": {"from": "env.cell@aai.aero", "to": "priya.nair@aai.aero", "attachments": 1},
        "tags": ["noc", "environmental", "drainage", "apron", "LIC-MAA-2026-04"], "record_date": "2026-12-14",
    },
    {
        "source_type": "EMAIL", "external_ref": "MAIL-NAV-2026-0982", "airport_code": "VOGO",
        "title": "Mutual-Aid Coordination with INS Hansa Fire Station",
        "summary": "Naval Air Station agrees in principle to extend annual emergency mutual-aid MoU.",
        "content": "From: ops.hansa@navy.gov.in | To: apd.goa@aai.aero | Subject: Annual AEP Mutual-Aid MoU Renewal. Confirms joint crash-rescue standby protocol and VHF communication patch testing scheduled for January 2027 supporting LIC-GOI-2026-06.",
        "metadata": {"from": "ops.hansa@navy.gov.in", "to": "apd.goa@aai.aero", "attachments": 1},
        "tags": ["emergency", "aep", "mou", "safety", "LIC-GOI-2026-06"], "record_date": "2026-12-05",
    },

    # --- EOFFICE ---
    {
        "source_type": "EOFFICE", "external_ref": "EOF-2026-DEL-4102", "airport_code": "VIDP",
        "title": "File Noting: Director Approval Draft — VIDP License Renewal",
        "summary": "eOffice diary noting consolidating compliance checklist, OLS clearance, and RFFS readiness.",
        "content": "File No. AAI/LIC/NR/VIDP/2026/4102 — Diary #8821. Noting Sheet #14 recommends grant of Aerodrome License renewal for Indira Gandhi International Airport (VIDP) valid for 24 months subject to half-yearly LVP lighting audit. Linked to LIC-DEL-2026-01.",
        "metadata": {"file_no": "AAI/LIC/NR/VIDP/2026/4102", "diary_no": "8821", "department": "Aerodrome Licensing Directorate"},
        "tags": ["renewal", "aerodrome-manual", "cat-iii", "rffs", "LIC-DEL-2026-01"], "record_date": "2026-12-16",
    },
    {
        "source_type": "EOFFICE", "external_ref": "EOF-2026-BOM-5189", "airport_code": "VABB",
        "title": "Circular: Updated DGCA CAR Section 4 Friction Thresholds",
        "summary": "Mandatory minimum friction maintenance levels for grooved bituminous runways.",
        "content": "eOffice Circular #2026-CAR4-B. Reaffirms maintenance planning level 0.53 and minimum friction level 0.43 for Mu-meter testing at 65 km/h on wet surfaces. Directly applicable to VABB Runway 09/27 assessment under LIC-BOM-2026-02.",
        "metadata": {"circular_no": "2026-CAR4-B", "diary_no": "9412", "department": "Safety & Standards"},
        "tags": ["friction", "runway", "dgca", "safety", "LIC-BOM-2026-02"], "record_date": "2026-11-21",
    },
    {
        "source_type": "EOFFICE", "external_ref": "EOF-2026-MAA-6601", "airport_code": "VOMM",
        "title": "Inter-Departmental Memo: Apron Bay 31-38 Deficiency Notes",
        "summary": "Lists 2 pending items before environmental clearance concurrence can be issued.",
        "content": "File No. AAI/LIC/SR/VOMM/2026/6601. Reviewer noted two items for LIC-MAA-2026-04: (1) Submit NABL stormwater oil-grease test sheet, (2) Clarify night-time taxiway lighting glare shield orientation near residential boundary.",
        "metadata": {"file_no": "AAI/LIC/SR/VOMM/2026/6601", "diary_no": "10218", "department": "Environmental & Planning"},
        "tags": ["apron", "taxiway", "drainage", "environmental", "noc", "LIC-MAA-2026-04"], "record_date": "2026-12-15",
    },
    {
        "source_type": "EOFFICE", "external_ref": "EOF-2026-CCU-7012", "airport_code": "VECC",
        "title": "Final Sign-Off Memorandum: ILS 19L Certification Approved",
        "summary": "Signed eOffice approval order archiving calibrated flight check dossier.",
        "content": "File No. AAI/CNS/ER/VECC/2026/7012. Approved by Executive Director — Licensing on 10 Dec 2026. Precision approach Cat-I operations authorized on Runway 19L based on FIU-02 calibration pass report. Linked to LIC-CCU-2026-05.",
        "metadata": {"file_no": "AAI/CNS/ER/VECC/2026/7012", "diary_no": "10884", "department": "CNS/ATM Licensing"},
        "tags": ["ils", "calibration", "cns", "atm", "precision-approach", "LIC-CCU-2026-05"], "record_date": "2026-12-10",
    },

    # --- SCAN_DOC ---
    {
        "source_type": "SCAN_DOC", "external_ref": "SCAN-OCR-DEL-2214", "airport_code": "VIDP",
        "title": "Scanned NOC: Obstacle Limitation Surfaces (OLS) Survey Certificate",
        "summary": "OCR-extracted signed survey confirming zero unapproved penetrations in approach funnels.",
        "content": "OCR Transcript (98.2% confidence): Certified WGS-84 OLS Survey for Indira Gandhi International Airport (VIDP), Runway 29/11 & 28/10. No critical obstacle infringements found inside inner horizontal or approach surfaces. Valid through Dec 2028. Signed by Chief Surveyor, AAI. Ref: LIC-DEL-2026-01.",
        "metadata": {"ocr_confidence": 98.2, "pages": 14, "document_type": "SIGNED_PDF_SCAN"},
        "tags": ["runway", "cat-iii", "renewal", "aerodrome-manual", "ols", "LIC-DEL-2026-01"], "record_date": "2026-11-12",
    },
    {
        "source_type": "SCAN_DOC", "external_ref": "SCAN-OCR-BOM-3310", "airport_code": "VABB",
        "title": "Scanned Report: Mu-Meter Wet Runway Friction Graph Sheets",
        "summary": "Digitized friction readings across thirds of Runway 09/27 post rubber-removal cycle.",
        "content": "OCR Transcript (95.8% confidence): CFME Mu-Meter Test Sheet — VABB RWY 09/27. Touchdown Zone: 0.64, Midpoint: 0.61, Rollout: 0.66. All sections exceed DGCA minimum maintenance level 0.53. Equipment Calibration Cert #CAL-CFME-882. Project LIC-BOM-2026-02.",
        "metadata": {"ocr_confidence": 95.8, "pages": 8, "document_type": "CALIBRATION_SCAN"},
        "tags": ["runway", "friction", "resurfacing", "safety", "dgca", "LIC-BOM-2026-02"], "record_date": "2026-11-28",
    },
    {
        "source_type": "SCAN_DOC", "external_ref": "SCAN-OCR-BLR-4091", "airport_code": "VOBL",
        "title": "Scanned Certificate: ARFF Foam Concentrate Lab Analysis",
        "summary": "Signed ISO-17025 lab test confirming ICAO Level-C firefighting foam compliance.",
        "content": "OCR Transcript (96.9% confidence): AFFF Foam Concentrate Batch #BLR-2026-99 tested against ICAO Doc 9137 Airport Services Manual Part 1. Expansion ratio 8.4, 25% drainage time 3m 45s (PASS). Certified for RFFS Category 10 under LIC-BLR-2026-03.",
        "metadata": {"ocr_confidence": 96.9, "pages": 4, "document_type": "LAB_CERT_SCAN"},
        "tags": ["rffs", "fire", "category-10", "arff", "emergency", "LIC-BLR-2026-03"], "record_date": "2026-11-25",
    },
    {
        "source_type": "SCAN_DOC", "external_ref": "SCAN-OCR-GOI-1190", "airport_code": "VOGO",
        "title": "Scanned SOP: Coastal Bird-Strike & Wildlife Management Plan",
        "summary": "Digitized annual wildlife hazard survey identifying migratory raptor zones.",
        "content": "OCR Transcript (94.1% confidence): Wildlife Hazard Management Committee (WHMC) report for Goa Dabolim (VOGO). Maps high-risk coastal wetland sectors, acoustic bird scarer deployment schedule, and carcass log trend (18% reduction YoY). Project LIC-GOI-2026-06.",
        "metadata": {"ocr_confidence": 94.1, "pages": 11, "document_type": "SURVEY_SCAN"},
        "tags": ["wildlife", "bird-strike", "aep", "safety", "LIC-GOI-2026-06"], "record_date": "2026-10-30",
    },

    # --- DATABASE ---
    {
        "source_type": "DATABASE", "external_ref": "DB-OPS-DEL-1011", "airport_code": "VIDP",
        "title": "Legacy DB: Aerodrome Master & License Expiry Tracker (VIDP)",
        "summary": "Operational SQL snapshot: ICAO 4F, RFFS Cat 10, Runway 29/11 4430m x 60m, License active.",
        "content": "Table: AERODROME_REGISTRY | ICAO: VIDP | Ref Code: 4F | RFFS_CAT: 10 | RWY_29_11: 4430x60m Asphalt | Lighting: CAT-III-B | Current License No: AL-DEL-004/2025 | Expiry: 2027-02-28 | Renewal Project: LIC-DEL-2026-01.",
        "metadata": {"table": "AERODROME_REGISTRY", "rffs_cat": 10, "runway_length_m": 4430, "license_no": "AL-DEL-004/2025"},
        "tags": ["runway", "cat-iii", "rffs", "renewal", "LIC-DEL-2026-01"], "record_date": "2026-12-17",
    },
    {
        "source_type": "DATABASE", "external_ref": "DB-OPS-BOM-2044", "airport_code": "VABB",
        "title": "Legacy DB: Runway Surface Friction Log History (Q4 2026)",
        "summary": "Automated SQL log of last 6 friction measurement runs on RWY 09/27.",
        "content": "Table: RWY_FRICTION_LOGS | ICAO: VABB | RWY: 09/27 | Last 6 Runs Avg: 0.63 | Min Recorded: 0.57 (threshold 0.53) | Next Mandatory Check: 2027-01-15 | Linked Project: LIC-BOM-2026-02.",
        "metadata": {"table": "RWY_FRICTION_LOGS", "avg_mu": 0.63, "min_mu": 0.57, "status": "COMPLIANT"},
        "tags": ["runway", "friction", "safety", "resurfacing", "LIC-BOM-2026-02"], "record_date": "2026-12-16",
    },
    {
        "source_type": "DATABASE", "external_ref": "DB-OPS-BLR-3019", "airport_code": "VOBL",
        "title": "Legacy DB: ARFF Vehicle Availability & Staffing Roster",
        "summary": "Real-time crew shift and foam/water tank readiness across Fire Stations 1 & 2.",
        "content": "Table: RFFS_READINESS | ICAO: VOBL | Active Tenders: 6/6 | Water Reserve: 54,000 L | AFFF Reserve: 7,200 L | Certified Crew/Shift: 28 | Upgrade Ref: LIC-BLR-2026-03.",
        "metadata": {"table": "RFFS_READINESS", "active_tenders": "6/6", "water_l": 54000, "foam_l": 7200},
        "tags": ["rffs", "fire", "category-10", "arff", "emergency", "LIC-BLR-2026-03"], "record_date": "2026-12-18",
    },
    {
        "source_type": "DATABASE", "external_ref": "DB-OPS-MAA-4402", "airport_code": "VOMM",
        "title": "Legacy DB: Apron Bay Allocation & Pavement PCN Registry",
        "summary": "Structural PCN ratings for new apron bays 31-38 pending environmental NOC.",
        "content": "Table: APRON_PCN_REGISTRY | ICAO: VOMM | Bays: 31-38 | Surface: Rigid Concrete | PCN: 92/R/B/W/T | Max Aircraft: Code-E (B777/A350) | Clearance Status: PENDING_ENV_NOC | Ref: LIC-MAA-2026-04.",
        "metadata": {"table": "APRON_PCN_REGISTRY", "pcn": "92/R/B/W/T", "aircraft_code": "E"},
        "tags": ["apron", "taxiway", "expansion", "noc", "LIC-MAA-2026-04"], "record_date": "2026-12-12",
    },
    {
        "source_type": "DATABASE", "external_ref": "DB-OPS-CCU-5090", "airport_code": "VECC",
        "title": "Legacy DB: CNS/ATM Equipment Uptime & Calibration History",
        "summary": "99.97% annual availability recorded for Runway 19L ILS, VOR, and DME systems.",
        "content": "Table: CNS_UPTIME_LOG | ICAO: VECC | Facility: ILS-19L / DVOR / DME | YTD Uptime: 99.97% | Last Calibration: PASS (2026-11-28) | Fault Tickets Open: 0 | Ref: LIC-CCU-2026-05.",
        "metadata": {"table": "CNS_UPTIME_LOG", "uptime_pct": 99.97, "open_faults": 0},
        "tags": ["ils", "calibration", "cns", "atm", "navaids", "LIC-CCU-2026-05"], "record_date": "2026-12-10",
    },
]

SAMPLE_DOCUMENTS = [
    {
        "doc_code": "DOC-DEL-2026-001",
        "project_code": "LIC-DEL-2026-01",
        "airport_code": "VIDP",
        "title": "Aerodrome Manual Rev 8.4 — CAT-III-B Procedures Supplement",
        "category": "Aerodrome Manual",
        "description": "Official revision incorporating updated LVP holding points, lighting redundancy switches, and apron safety zones.",
        "file_name": "VIDP_Aerodrome_Manual_Rev8_4.txt",
        "tags": ["aerodrome-manual", "cat-iii", "lighting", "renewal", "VIDP"],
        "status": "PENDING_FINAL",
        "expiry_date": "2028-12-31",
        "uploaded_by_username": "officer.delhi",
        "content": (
            "AIRPORT LICENSING SUBMISSION — AERODROME MANUAL REV 8.4\n"
            "Aerodrome: Indira Gandhi International Airport (VIDP)\n"
            "Project: LIC-DEL-2026-01\n"
            "Runway: 29/11 (4430m x 60m, CAT-III-B Precision Approach)\n"
            "Summary of Changes:\n"
            "1. Updated Low Visibility Procedures (LVP) activation checklist for RVR < 550m.\n"
            "2. Added dual UPS switchover protocol verified under SAP-PO-2026-4410.\n"
            "3. Confirmed RFFS Category 10 compliance and zero OLS infringements.\n"
            "4. Signed by Airport Licensing Officer, Northern Region.\n"
        ),
    },
    {
        "doc_code": "DOC-BOM-2026-002",
        "project_code": "LIC-BOM-2026-02",
        "airport_code": "VABB",
        "title": "Runway 09/27 Friction Test Compliance Summary Sheet",
        "category": "Runway & Friction Inspection",
        "description": "Compiled post-resurfacing friction measurements and marking retro-reflectivity checks for DGCA review.",
        "file_name": "VABB_RWY09_27_Friction_Report.txt",
        "tags": ["runway", "friction", "resurfacing", "dgca", "VABB"],
        "status": "UNDER_REVIEW",
        "expiry_date": "2027-06-30",
        "uploaded_by_username": "officer.mumbai",
        "content": (
            "RUNWAY FRICTION INSPECTION REPORT\n"
            "Aerodrome: Chhatrapati Shivaji Maharaj International Airport (VABB)\n"
            "Project: LIC-BOM-2026-02\n"
            "Equipment: Calibrated CFME Mu-Meter (#CAL-CFME-882)\n"
            "Readings (Wet Surface, 65 km/h):\n"
            "  - Touchdown Zone (09): 0.64 (PASS >= 0.53)\n"
            "  - Midpoint:            0.61 (PASS >= 0.53)\n"
            "  - Rollout Zone (27):   0.66 (PASS >= 0.53)\n"
            "Cross-ref SAP Contract: SAP-PO-2026-5208.\n"
        ),
    },
    {
        "doc_code": "DOC-BLR-2026-003",
        "project_code": "LIC-BLR-2026-03",
        "airport_code": "VOBL",
        "title": "RFFS Category 10 Drill & Fleet Readiness Dossier",
        "category": "Fire & Rescue Compliance (RFFS)",
        "description": "Evidence packet for South Runway fire station commissioning, response times, and foam discharge tests.",
        "file_name": "VOBL_RFFS_Cat10_Readiness.txt",
        "tags": ["rffs", "fire", "category-10", "arff", "VOBL"],
        "status": "SUBMITTED",
        "expiry_date": "2027-11-30",
        "uploaded_by_username": "officer.delhi",
        "content": (
            "RFFS CATEGORY 10 READINESS VERIFICATION\n"
            "Aerodrome: Kempegowda International Airport (VOBL)\n"
            "Project: LIC-BLR-2026-03\n"
            "Threshold Response Time: 2m 24s (ICAO Annex 14 max 3m 00s — COMPLIANT)\n"
            "Water Reserve: 54,000 L | AFFF Foam Concentrate: 7,200 L\n"
            "Linked Lab Cert: SCAN-OCR-BLR-4091 | SAP Asset: SAP-AST-2026-6031\n"
        ),
    },
    {
        "doc_code": "DOC-CCU-2026-004",
        "project_code": "LIC-CCU-2026-05",
        "airport_code": "VECC",
        "title": "ILS Runway 19L Flight Calibration Certificate",
        "category": "CNS / ATM Calibration",
        "description": "Approved flight inspection validation certificate confirming Cat-I precision approach tolerances.",
        "file_name": "VECC_ILS19L_Calibration_Cert.txt",
        "tags": ["ils", "calibration", "cns", "atm", "VECC"],
        "status": "APPROVED",
        "expiry_date": "2027-06-18",
        "uploaded_by_username": "officer.delhi",
        "content": (
            "CNS/ATM FLIGHT CALIBRATION CERTIFICATE\n"
            "Aerodrome: Netaji Subhas Chandra Bose International Airport (VECC)\n"
            "Facility: ILS-19L / Glide Path / DME\n"
            "Result: PASSED ALL TOLERANCES (Alignment +0.02 DDM, GP 3.00 deg)\n"
            "Approved via eOffice Memorandum EOF-2026-CCU-7012.\n"
        ),
    },
]


def seed_if_empty() -> None:
    """Populate database with realistic demo records on first launch."""
    ensure_genesis_block()

    with db_session() as conn:
        user_cnt = int(conn.execute("SELECT COUNT(*) AS cnt FROM users").fetchone()["cnt"])
        if user_cnt > 0:
            ensure_connector_rows()
            return

        now = utc_now_iso()

        # 1. Airports
        for ap in AIRPORTS:
            conn.execute(
                "INSERT OR IGNORE INTO airports (code, iata, name, city, region, category) VALUES (?, ?, ?, ?, ?, ?)",
                (ap["code"], ap["iata"], ap["name"], ap["city"], ap["region"], ap["category"]),
            )

        # 2. Users
        user_map: dict[str, dict] = {}
        for username, full_name, email, password, role, airport_code, designation in DEMO_USERS:
            cur = conn.execute(
                """
                INSERT INTO users (username, full_name, email, password_hash, role, airport_code, designation, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (username, full_name, email, hash_password(password), role, airport_code, designation, now),
            )
            user_map[username] = {
                "id": int(cur.lastrowid),
                "username": username,
                "full_name": full_name,
                "role": role,
            }

        # 3. Projects
        proj_map: dict[str, int] = {}
        for p in PROJECTS:
            owner = user_map[p["owner_username"]]
            cur = conn.execute(
                """
                INSERT INTO projects (
                    project_code, title, airport_code, license_type, status, priority,
                    description, owner_id, owner_name, target_date, license_expiry_date,
                    compliance_score, tags, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    p["project_code"], p["title"], p["airport_code"], p["license_type"],
                    p["status"], p["priority"], p["description"], owner["id"], owner["full_name"],
                    p["target_date"], p["license_expiry_date"], p["compliance_score"],
                    json_dumps(p["tags"]), now, now,
                ),
            )
            pid = int(cur.lastrowid)
            proj_map[p["project_code"]] = pid
            record_event(
                conn=conn,
                actor=owner["full_name"],
                role=owner["role"],
                action_type="PROJECT_CREATED",
                entity_type="PROJECT",
                entity_id=pid,
                project_code=p["project_code"],
                summary=f"Created licensing project {p['project_code']} ({p['airport_code']})",
                payload={
                    "project_code": p["project_code"],
                    "airport_code": p["airport_code"],
                    "license_type": p["license_type"],
                    "status": p["status"],
                },
                timestamp=now,
            )

        # 4. Data Source Pool (SAP, E-mail, E-office, Scan Docs, Database)
        for rec in SOURCE_RECORDS:
            ingest_source_record(rec, actor="CONNECTOR_SEED", role="admin", sync_batch="INITIAL", conn=conn)

        # 5. Officer-uploaded sample documents (real files on disk with verified SHA-256)
        doc_map: dict[str, int] = {}
        for d in SAMPLE_DOCUMENTS:
            owner = user_map[d["uploaded_by_username"]]
            stored_name = f"seed_{d['file_name']}"
            file_path = UPLOADS_DIR / stored_name
            file_path.write_text(d["content"], encoding="utf-8")
            file_hash = sha256_file(file_path)
            file_size = file_path.stat().st_size
            pid = proj_map[d["project_code"]]
            cur = conn.execute(
                """
                INSERT INTO documents (
                    doc_code, project_id, airport_code, title, category, source_type,
                    description, extracted_text, tags, file_name, stored_name, mime_type,
                    file_size, sha256_hash, version, status, expiry_date,
                    uploaded_by, uploaded_by_name, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, 'OFFICER_UPLOAD', ?, ?, ?, ?, ?, 'text/plain', ?, ?, 1, ?, ?, ?, ?, ?, ?)
                """,
                (
                    d["doc_code"], pid, d["airport_code"], d["title"], d["category"],
                    d["description"], d["content"], json_dumps(d["tags"]), d["file_name"],
                    stored_name, file_size, file_hash, d["status"], d["expiry_date"],
                    owner["id"], owner["full_name"], now, now,
                ),
            )
            did = int(cur.lastrowid)
            doc_map[d["doc_code"]] = did
            record_event(
                conn=conn,
                actor=owner["full_name"],
                role=owner["role"],
                action_type="DOCUMENT_UPLOADED",
                entity_type="DOCUMENT",
                entity_id=did,
                project_code=d["project_code"],
                summary=f"Uploaded {d['doc_code']}: {d['title']}",
                payload={
                    "doc_code": d["doc_code"],
                    "file_name": d["file_name"],
                    "sha256_hash": file_hash,
                    "airport_code": d["airport_code"],
                    "category": d["category"],
                },
                timestamp=now,
            )

        # 6. Historical Approvals
        reviewer = user_map["reviewer.west"]
        director = user_map["director.hq"]
        officer_del = user_map["officer.delhi"]
        officer_bom = user_map["officer.mumbai"]
        approval_seeds = [
            (proj_map["LIC-DEL-2026-01"], "LIC-DEL-2026-01", "SUBMISSION", "DRAFT", "SUBMITTED", "SUBMIT", "All CAT-III-B renewal evidence uploaded and cross-linked.", officer_del),
            (proj_map["LIC-DEL-2026-01"], "LIC-DEL-2026-01", "STAGE_1_REVIEW", "SUBMITTED", "PENDING_FINAL", "APPROVE", "OLS survey, SAP UPS proof, and DGCA audit closure verified. Escalated for final director sign-off.", reviewer),
            (proj_map["LIC-BOM-2026-02"], "LIC-BOM-2026-02", "SUBMISSION", "DRAFT", "SUBMITTED", "SUBMIT", "Submitted post-overlay Mu-meter friction test summary.", officer_bom),
            (proj_map["LIC-BOM-2026-02"], "LIC-BOM-2026-02", "STAGE_1_REVIEW", "SUBMITTED", "UNDER_REVIEW", "PICK_UP", "Assigned for technical friction curve validation.", reviewer),
            (proj_map["LIC-MAA-2026-04"], "LIC-MAA-2026-04", "STAGE_1_REVIEW", "SUBMITTED", "CHANGES_REQUESTED", "REQUEST_CHANGES", "Please attach NABL accredited stormwater runoff lab report and taxiway glare shield drawing.", reviewer),
            (proj_map["LIC-CCU-2026-05"], "LIC-CCU-2026-05", "STAGE_1_REVIEW", "SUBMITTED", "PENDING_FINAL", "APPROVE", "ILS flight inspection report passes all ICAO tolerances.", reviewer),
            (proj_map["LIC-CCU-2026-05"], "LIC-CCU-2026-05", "STAGE_2_FINAL", "PENDING_FINAL", "APPROVED", "APPROVE", "Final licensing approval granted. Archived immutably on chain.", director),
        ]
        for pid, pcode, stage, f_st, t_st, dec, remark, actor in approval_seeds:
            conn.execute(
                """
                INSERT INTO approvals (
                    entity_type, entity_id, project_id, stage, from_status, to_status,
                    decision, remarks, actor_id, actor_name, actor_role, created_at
                ) VALUES ('PROJECT', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (pid, pid, stage, f_st, t_st, dec, remark, actor["id"], actor["full_name"], actor["role"], now),
            )
            record_event(
                conn=conn,
                actor=actor["full_name"],
                role=actor["role"],
                action_type=f"APPROVAL_{dec}",
                entity_type="PROJECT",
                entity_id=pid,
                project_code=pcode,
                summary=f"{stage}: {pcode} moved {f_st} → {t_st}",
                payload={"from_status": f_st, "to_status": t_st, "decision": dec, "remarks": remark},
                timestamp=now,
            )

        # 7. Collaborative Suggestions
        sug_seeds = [
            (
                "SUG-2026-001", proj_map["LIC-DEL-2026-01"], doc_map["DOC-DEL-2026-001"],
                "Attach Automated RVR Sensor Drift Trend Chart", "SAFETY", "HIGH",
                "For CAT-III-B renewal audits, attaching a 90-day RVR sensor drift trend exported from the CNS database speeds up final DGCA sign-off.",
                "UNDER_CONSIDERATION", reviewer, 7,
            ),
            (
                "SUG-2026-002", proj_map["LIC-MAA-2026-04"], None,
                "Standardize NABL Stormwater Lab PDF Template Across Airports", "PROCESS", "HIGH",
                "Introducing a uniform OCR-friendly lab report upload template will prevent repeated CHANGES_REQUESTED loops for environmental NOCs.",
                "OPEN", officer_bom, 11,
            ),
            (
                "SUG-2026-003", proj_map["LIC-BOM-2026-02"], doc_map["DOC-BOM-2026-002"],
                "Auto-flag Friction Readings Within 0.05 of DGCA Planning Threshold", "COMPLIANCE", "MEDIUM",
                "Add proactive yellow alert warnings whenever Mu-meter readings dip below 0.58 so maintenance can be scheduled prior to regulatory notices.",
                "IMPLEMENTED", director, 9,
            ),
            (
                "SUG-2026-004", None, None,
                "Integrate Scheduled Weekly Connector Polling for SAP & eOffice", "PROCESS", "LOW",
                "Enable automated nightly delta sync across SAP ERP and eOffice diary APIs so newly issued circulars link to active projects by morning.",
                "OPEN", user_map["admin.chain"], 5,
            ),
        ]
        for code, pid, did, title, cat, prio, body, status, author, upvotes in sug_seeds:
            cur = conn.execute(
                """
                INSERT INTO suggestions (
                    suggestion_code, project_id, document_id, title, category, priority,
                    body, status, author_id, author_name, author_role, upvotes, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (code, pid, did, title, cat, prio, body, status, author["id"], author["full_name"], author["role"], upvotes, now, now),
            )
            sid = int(cur.lastrowid)
            if code == "SUG-2026-001":
                conn.execute(
                    """
                    INSERT INTO suggestion_comments (suggestion_id, author_id, author_name, author_role, body, created_at)
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (sid, officer_del["id"], officer_del["full_name"], officer_del["role"], "Agreed — requesting 90-day export from CNS team and will attach before final approval.", now),
                )
            elif code == "SUG-2026-002":
                conn.execute(
                    """
                    INSERT INTO suggestion_comments (suggestion_id, author_id, author_name, author_role, body, created_at)
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (sid, reviewer["id"], reviewer["full_name"], reviewer["role"], "Strongly endorse. Uniform templates will cut environmental NOC review turnaround by ~40%.", now),
                )
            record_event(
                conn=conn,
                actor=author["full_name"],
                role=author["role"],
                action_type="SUGGESTION_SUBMITTED",
                entity_type="SUGGESTION",
                entity_id=sid,
                project_code=None,
                summary=f"Suggestion {code}: {title}",
                payload={"suggestion_code": code, "category": cat, "priority": prio, "status": status},
                timestamp=now,
            )

        # 8. Notifications
        notif_seeds = [
            ("director", "Final Approval Pending: LIC-DEL-2026-01", "Runway 29/11 CAT-III-B renewal passed Stage 1 review and awaits your final decision.", "WARNING", "PROJECT", proj_map["LIC-DEL-2026-01"]),
            ("reviewer", "Submission Ready: LIC-BLR-2026-03", "South Runway RFFS Category 10 Upgrade Licensing has been submitted for technical review.", "INFO", "PROJECT", proj_map["LIC-BLR-2026-03"]),
            ("airport_officer", "Changes Requested: LIC-MAA-2026-04", "Please upload the NABL stormwater oil-grease lab report and taxiway glare shield note.", "ALERT", "PROJECT", proj_map["LIC-MAA-2026-04"]),
            (None, "Blockchain Integrity Active", "All seeded licensing records, uploads, and approvals are cryptographically anchored on the ledger.", "SUCCESS", "SYSTEM", 0),
        ]
        for role, title, msg, sev, etype, eid in notif_seeds:
            conn.execute(
                """
                INSERT INTO notifications (recipient_role, title, message, severity, entity_type, entity_id, is_read, created_at)
                VALUES (?, ?, ?, ?, ?, ?, 0, ?)
                """,
                (role, title, msg, sev, etype, eid, now),
            )

    ensure_connector_rows()
    auto_link_all_projects(actor="AUTO_LINKER_SEED", role="admin")
