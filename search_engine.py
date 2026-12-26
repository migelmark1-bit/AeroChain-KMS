"""Cross-source relevance search engine & automatic project-to-source linker.

Designed for "hour of need" rapid retrieval across SAP, E-mail, E-office,
Scan Documents, Legacy Database, and Officer Uploads.
"""

from __future__ import annotations

import math
import re
from collections import Counter
from typing import Any

from .blockchain import record_event
from .database import db_session, json_dumps, json_loads, utc_now_iso

STOP_WORDS = {
    "a", "an", "and", "are", "as", "at", "be", "by", "for", "from", "has", "have",
    "in", "is", "it", "of", "on", "or", "that", "the", "to", "was", "were", "will",
    "with", "this", "all", "not", "been", "being", "into", "under", "per", "via",
    "project", "airport", "licensing", "license", "document", "record", "data",
}

TOKEN_RE = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9\-/]{1,}")


def tokenize(text: str, remove_stop: bool = True) -> list[str]:
    tokens = [t.lower() for t in TOKEN_RE.findall(text or "")]
    if remove_stop:
        return [t for t in tokens if t not in STOP_WORDS]
    return tokens


def _project_profile_tokens(project: dict[str, Any]) -> tuple[set[str], set[str]]:
    tags = json_loads(project.get("tags"), []) if isinstance(project.get("tags"), str) else (project.get("tags") or [])
    high_weight = set(tokenize(f"{project['project_code']} {project['airport_code']} {' '.join(tags)}", remove_stop=True))
    high_weight.add(project["airport_code"].lower())
    high_weight.add(project["project_code"].lower())
    body_tokens = set(tokenize(f"{project['title']} {project['license_type']} {project['description']}", remove_stop=True))
    return high_weight, body_tokens


def score_source_for_project(project: dict[str, Any], record: dict[str, Any]) -> tuple[float, list[str]]:
    """Compute a 0..1 confidence score and matched terms linking a source record to a project."""
    if record["airport_code"] != project["airport_code"]:
        return 0.0, []

    high_terms, body_terms = _project_profile_tokens(project)
    rec_tags = json_loads(record.get("tags"), []) if isinstance(record.get("tags"), str) else (record.get("tags") or [])
    rec_text = f"{record['external_ref']} {record['title']} {record['summary']} {record['content']} {' '.join(rec_tags)}"
    rec_text_low = rec_text.lower()
    rec_tokens = set(tokenize(rec_text, remove_stop=True))

    matched: list[str] = []
    score = 0.28  # Base match for same aerodrome ICAO code

    # Direct project code citation is a definitive match
    if project["project_code"].lower() in rec_text_low:
        score += 0.55
        matched.append(project["project_code"])

    # High-weight tag matches
    tag_overlap = sorted((high_terms - {project["airport_code"].lower(), project["project_code"].lower()}) & rec_tokens)
    for term in tag_overlap[:5]:
        score += 0.14
        matched.append(term)

    # Title / license type / description overlap
    body_overlap = sorted((body_terms - high_terms) & rec_tokens)
    for term in body_overlap[:6]:
        score += 0.07
        matched.append(term)

    return round(min(score, 0.99), 2), list(dict.fromkeys(matched))[:8]


def auto_link_project(project_id: int, actor: str = "AUTO_LINKER", role: str = "admin", threshold: float = 0.42) -> list[dict[str, Any]]:
    """Automatically link matching source records to a project and log new links on blockchain."""
    created_links: list[dict[str, Any]] = []
    now = utc_now_iso()

    with db_session() as conn:
        proj_row = conn.execute("SELECT * FROM projects WHERE id = ?", (project_id,)).fetchone()
        if not proj_row:
            return []
        project = dict(proj_row)

        sources = conn.execute(
            "SELECT * FROM source_records WHERE airport_code = ?",
            (project["airport_code"],),
        ).fetchall()

        for s in sources:
            rec = dict(s)
            score, matched_terms = score_source_for_project(project, rec)
            if score < threshold:
                continue
            existing = conn.execute(
                "SELECT id FROM project_source_links WHERE project_id = ? AND source_record_id = ?",
                (project_id, rec["id"]),
            ).fetchone()
            if existing:
                continue
            conn.execute(
                """
                INSERT INTO project_source_links (
                    project_id, source_record_id, link_type, confidence, matched_terms, linked_by, linked_at
                ) VALUES (?, ?, 'AUTO', ?, ?, ?, ?)
                """,
                (project_id, rec["id"], score, json_dumps(matched_terms), actor, now),
            )
            created_links.append({
                "project_code": project["project_code"],
                "external_ref": rec["external_ref"],
                "source_type": rec["source_type"],
                "title": rec["title"],
                "confidence": score,
                "matched_terms": matched_terms,
            })

        if created_links:
            record_event(
                conn=conn,
                actor=actor,
                role=role,
                action_type="SOURCE_AUTO_LINKED",
                entity_type="PROJECT",
                entity_id=project_id,
                project_code=project["project_code"],
                summary=f"Auto-linked {len(created_links)} source records to {project['project_code']}",
                payload={
                    "project_code": project["project_code"],
                    "linked_count": len(created_links),
                    "links": [
                        {"ref": c["external_ref"], "source": c["source_type"], "confidence": c["confidence"]}
                        for c in created_links
                    ],
                },
                timestamp=now,
            )

    return created_links


def auto_link_all_projects(actor: str = "AUTO_LINKER", role: str = "admin") -> int:
    with db_session() as conn:
        ids = [int(r["id"]) for r in conn.execute("SELECT id FROM projects").fetchall()]
    total = 0
    for pid in ids:
        total += len(auto_link_project(pid, actor=actor, role=role))
    return total


def _make_snippet(text: str, terms: list[str], max_len: int = 220) -> str:
    clean = " ".join((text or "").split())
    if len(clean) <= max_len:
        return clean
    low = clean.lower()
    first_pos = len(clean)
    for t in terms:
        pos = low.find(t.lower())
        if pos != -1 and pos < first_pos:
            first_pos = pos
    if first_pos == len(clean):
        return clean[:max_len].rstrip() + "..."
    start = max(0, first_pos - 70)
    end = min(len(clean), start + max_len)
    prefix = "..." if start > 0 else ""
    suffix = "..." if end < len(clean) else ""
    return f"{prefix}{clean[start:end].strip()}{suffix}"


def unified_search(
    query: str,
    *,
    source_types: list[str] | None = None,
    airport_code: str | None = None,
    project_id: int | None = None,
    limit: int = 40,
) -> dict[str, Any]:
    """Weighted cross-source retrieval across all 5 sources, officer uploads, and projects."""
    raw_q = (query or "").strip()
    q_terms = tokenize(raw_q, remove_stop=True) or tokenize(raw_q, remove_stop=False)
    q_low = raw_q.lower()
    allowed_sources = set(s.upper() for s in source_types) if source_types else None

    corpus: list[dict[str, Any]] = []

    with db_session() as conn:
        # Lookup map for projects
        projects_rows = conn.execute("SELECT id, project_code, title, airport_code, status FROM projects").fetchall()
        proj_map = {int(p["id"]): dict(p) for p in projects_rows}

        # 1. Pool of 5 data sources
        if not allowed_sources or any(s in allowed_sources for s in {"SAP", "EMAIL", "EOFFICE", "SCAN_DOC", "DATABASE"}):
            clauses = []
            params: list[Any] = []
            if airport_code:
                clauses.append("sr.airport_code = ?")
                params.append(airport_code)
            if allowed_sources:
                src_subset = [s for s in allowed_sources if s in {"SAP", "EMAIL", "EOFFICE", "SCAN_DOC", "DATABASE"}]
                if src_subset:
                    placeholders = ",".join("?" for _ in src_subset)
                    clauses.append(f"sr.source_type IN ({placeholders})")
                    params.extend(src_subset)
            where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
            rows = conn.execute(f"SELECT sr.* FROM source_records sr {where}", params).fetchall()

            links_rows = conn.execute(
                "SELECT source_record_id, project_id, confidence, link_type FROM project_source_links"
            ).fetchall()
            links_by_src: dict[int, list[dict[str, Any]]] = {}
            for lr in links_rows:
                pid = int(lr["project_id"])
                pinfo = proj_map.get(pid)
                if pinfo:
                    links_by_src.setdefault(int(lr["source_record_id"]), []).append({
                        "project_id": pid,
                        "project_code": pinfo["project_code"],
                        "project_title": pinfo["title"],
                        "confidence": lr["confidence"],
                        "link_type": lr["link_type"],
                    })

            for r in rows:
                d = dict(r)
                linked = links_by_src.get(int(d["id"]), [])
                if project_id and not any(l["project_id"] == project_id for l in linked):
                    continue
                tags = json_loads(d["tags"], [])
                corpus.append({
                    "result_type": "SOURCE_RECORD",
                    "source_type": d["source_type"],
                    "id": d["id"],
                    "ref_code": d["external_ref"],
                    "airport_code": d["airport_code"],
                    "title": d["title"],
                    "summary": d["summary"],
                    "full_text": f"{d['external_ref']} {d['title']} {d['summary']} {d['content']} {' '.join(tags)}",
                    "title_text": f"{d['external_ref']} {d['title']} {' '.join(tags)}",
                    "date": d["record_date"],
                    "tags": tags,
                    "hash": d["content_hash"],
                    "metadata": json_loads(d["metadata_json"], {}),
                    "linked_projects": linked,
                })

        # 2. Officer Uploads / Documents
        if not allowed_sources or "OFFICER_UPLOAD" in allowed_sources:
            clauses = []
            params = []
            if airport_code:
                clauses.append("airport_code = ?")
                params.append(airport_code)
            if project_id:
                clauses.append("project_id = ?")
                params.append(project_id)
            where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
            docs = conn.execute(f"SELECT * FROM documents {where}", params).fetchall()
            for r in docs:
                d = dict(r)
                tags = json_loads(d["tags"], [])
                linked = []
                if d["project_id"] and int(d["project_id"]) in proj_map:
                    pinfo = proj_map[int(d["project_id"])]
                    linked.append({
                        "project_id": pinfo["id"],
                        "project_code": pinfo["project_code"],
                        "project_title": pinfo["title"],
                        "confidence": 1.0,
                        "link_type": "DIRECT",
                    })
                corpus.append({
                    "result_type": "DOCUMENT",
                    "source_type": "OFFICER_UPLOAD",
                    "id": d["id"],
                    "ref_code": d["doc_code"],
                    "airport_code": d["airport_code"],
                    "title": d["title"],
                    "summary": d["description"],
                    "full_text": f"{d['doc_code']} {d['title']} {d['category']} {d['description']} {d['extracted_text']} {d['file_name']} {' '.join(tags)}",
                    "title_text": f"{d['doc_code']} {d['title']} {d['category']} {' '.join(tags)}",
                    "date": d["created_at"][:10],
                    "tags": tags,
                    "hash": d["sha256_hash"],
                    "metadata": {
                        "category": d["category"],
                        "file_name": d["file_name"],
                        "status": d["status"],
                        "uploaded_by": d["uploaded_by_name"],
                        "expiry_date": d["expiry_date"],
                    },
                    "linked_projects": linked,
                })

        # 3. Projects themselves (when no restrictive source filter)
        if not allowed_sources or "PROJECT" in allowed_sources:
            clauses = []
            params = []
            if airport_code:
                clauses.append("airport_code = ?")
                params.append(airport_code)
            if project_id:
                clauses.append("id = ?")
                params.append(project_id)
            where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
            projs = conn.execute(f"SELECT * FROM projects {where}", params).fetchall()
            for r in projs:
                p = dict(r)
                tags = json_loads(p["tags"], [])
                corpus.append({
                    "result_type": "PROJECT",
                    "source_type": "PROJECT",
                    "id": p["id"],
                    "ref_code": p["project_code"],
                    "airport_code": p["airport_code"],
                    "title": p["title"],
                    "summary": p["description"],
                    "full_text": f"{p['project_code']} {p['title']} {p['license_type']} {p['airport_code']} {p['description']} {' '.join(tags)}",
                    "title_text": f"{p['project_code']} {p['title']} {p['license_type']} {' '.join(tags)}",
                    "date": p["updated_at"][:10],
                    "tags": tags,
                    "hash": None,
                    "metadata": {
                        "status": p["status"],
                        "license_type": p["license_type"],
                        "priority": p["priority"],
                        "compliance_score": p["compliance_score"],
                        "license_expiry_date": p["license_expiry_date"],
                    },
                    "linked_projects": [{
                        "project_id": p["id"],
                        "project_code": p["project_code"],
                        "project_title": p["title"],
                        "confidence": 1.0,
                        "link_type": "SELF",
                    }],
                })

    if not raw_q:
        # Return most recent items when query is empty (filter browse mode)
        corpus.sort(key=lambda x: x["date"], reverse=True)
        results = []
        for item in corpus[:limit]:
            results.append({
                "result_type": item["result_type"],
                "source_type": item["source_type"],
                "id": item["id"],
                "ref_code": item["ref_code"],
                "airport_code": item["airport_code"],
                "title": item["title"],
                "snippet": _make_snippet(item["summary"], []),
                "date": item["date"],
                "tags": item["tags"],
                "score": 1.0,
                "matched_terms": [],
                "hash": item["hash"],
                "metadata": item["metadata"],
                "linked_projects": item["linked_projects"],
            })
        breakdown = Counter(r["source_type"] for r in results)
        return {"query": raw_q, "total": len(corpus), "returned": len(results), "source_breakdown": dict(breakdown), "items": results}

    # Compute IDF for crisp BM25-inspired ranking
    total_docs = max(len(corpus), 1)
    df: Counter[str] = Counter()
    doc_tokens_list: list[Counter[str]] = []
    for item in corpus:
        toks = tokenize(item["full_text"], remove_stop=False)
        counts = Counter(toks)
        doc_tokens_list.append(counts)
        for term in set(q_terms):
            if term in item["full_text"].lower():
                df[term] += 1

    scored: list[dict[str, Any]] = []
    for item, counts in zip(corpus, doc_tokens_list):
        full_low = item["full_text"].lower()
        title_low = item["title_text"].lower()
        score = 0.0
        matched_terms: list[str] = []

        if q_low and q_low in full_low:
            score += 4.5
        if q_low and q_low in title_low:
            score += 3.0

        for term in q_terms:
            if term not in full_low:
                continue
            matched_terms.append(term)
            idf = math.log((total_docs + 1) / (df[term] + 0.5)) + 1.0
            tf = counts.get(term, 1)
            tf_norm = (tf * 2.2) / (tf + 1.2)
            score += idf * tf_norm
            if term in title_low:
                score += idf * 1.4
            if term == item["airport_code"].lower():
                score += 1.6

        if score <= 0:
            continue

        # Slight boost for items already linked to a licensing project
        if item["linked_projects"]:
            score += 0.4

        scored.append({
            "result_type": item["result_type"],
            "source_type": item["source_type"],
            "id": item["id"],
            "ref_code": item["ref_code"],
            "airport_code": item["airport_code"],
            "title": item["title"],
            "snippet": _make_snippet(f"{item['summary']} {item['full_text']}", matched_terms),
            "date": item["date"],
            "tags": item["tags"],
            "score": round(score, 2),
            "matched_terms": list(dict.fromkeys(matched_terms)),
            "hash": item["hash"],
            "metadata": item["metadata"],
            "linked_projects": item["linked_projects"],
        })

    scored.sort(key=lambda x: (x["score"], x["date"]), reverse=True)
    top_items = scored[:limit]
    breakdown = Counter(r["source_type"] for r in scored)
    return {
        "query": raw_q,
        "total": len(scored),
        "returned": len(top_items),
        "source_breakdown": dict(breakdown),
        "items": top_items,
    }
