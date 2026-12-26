/* AeroChain KMS — Single-Page Application Logic */
(() => {
  "use strict";

  const TOKEN_KEY = "aerochain_kms_token";
  const STATE = {
    token: localStorage.getItem(TOKEN_KEY) || null,
    user: null,
    meta: { airports: [], data_sources: [], document_categories: [], roles: {}, suggestion_statuses: [] },
    activeView: "dashboard",
    projectsCache: [],
    searchState: { query: "", sourceTypes: [], airport: "", projectId: "" },
  };

  const VIEW_META = {
    dashboard: ["Monitoring Dashboard", "Centralized overview across airports, data sources & blockchain proofs"],
    search: ["Hour-of-Need Search", "Instant cross-source retrieval across SAP, E-mail, E-office, Scan Docs, DB & Uploads"],
    projects: ["Licensing Projects", "360° project workspaces linking evidence, approvals, suggestions & ledger proofs"],
    uploads: ["Officer Uploads Vault", "Submit airport licensing evidence with automatic SHA-256 blockchain anchoring"],
    approvals: ["Approval Workflow", "Seamless multi-stage RBAC approvals from Airport Officer to Executive Director"],
    sources: ["Data Sources Pool", "Live connector status & manual ingestion for SAP, E-mail, E-office, Scan Docs & DB"],
    suggestions: ["Suggestions Hub", "Collaborative improvement proposals, discussions & status tracking"],
    blockchain: ["Blockchain Ledger", "Permissioned SHA-256 hash-chain explorer, live integrity audit & tamper detection"],
  };

  const SOURCE_BADGE = {
    SAP: ["SAP ERP", "badge-indigo", "#4338ca"],
    EMAIL: ["E-mail", "badge-blue", "#0284c7"],
    EOFFICE: ["E-office", "badge-violet", "#6d28d9"],
    SCAN_DOC: ["Scan Doc", "badge-amber", "#d97706"],
    DATABASE: ["Database", "badge-teal", "#0f766e"],
    OFFICER_UPLOAD: ["Officer Upload", "badge-emerald", "#059669"],
    PROJECT: ["Project", "badge-slate", "#475569"],
  };

  const STATUS_BADGE = {
    DRAFT: "badge-slate",
    SUBMITTED: "badge-blue",
    UNDER_REVIEW: "badge-indigo",
    PENDING_FINAL: "badge-amber",
    APPROVED: "badge-emerald",
    CHANGES_REQUESTED: "badge-red",
    REJECTED: "badge-red",
    OPEN: "badge-blue",
    UNDER_CONSIDERATION: "badge-amber",
    IMPLEMENTED: "badge-emerald",
    CLOSED: "badge-slate",
    VERIFIED: "badge-emerald",
    TAMPERED: "badge-red",
    MISSING: "badge-red",
  };

  const PRIORITY_BADGE = {
    CRITICAL: "badge-red",
    HIGH: "badge-amber",
    MEDIUM: "badge-blue",
    LOW: "badge-slate",
  };

  // ================= UTILS =================
  const $ = (sel, root = document) => root.querySelector(sel);
  const $$ = (sel, root = document) => Array.from(root.querySelectorAll(sel));

  function esc(val) {
    return String(val ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function fmtStatus(s) {
    return String(s || "").replace(/_/g, " ");
  }

  function fmtBytes(bytes) {
    const n = Number(bytes || 0);
    if (n < 1024) return `${n} B`;
    if (n < 1024 * 1024) return `${(n / 1024).toFixed(1)} KB`;
    return `${(n / (1024 * 1024)).toFixed(2)} MB`;
  }

  function fmtDate(iso) {
    if (!iso) return "—";
    return String(iso).slice(0, 19).replace("T", " ");
  }

  function shortHash(h, len = 14) {
    if (!h) return "—";
    return `${h.slice(0, len)}…${h.slice(-6)}`;
  }

  function initials(name) {
    return String(name || "U")
      .split(/\s+/)
      .filter(Boolean)
      .slice(0, 2)
      .map((p) => p[0].toUpperCase())
      .join("");
  }

  function highlightTerms(text, terms) {
    let safe = esc(text);
    const unique = [...new Set((terms || []).filter((t) => t && t.length >= 2))].sort((a, b) => b.length - a.length);
    for (const t of unique) {
      const escapedTerm = t.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
      safe = safe.replace(new RegExp(`(${escapedTerm})`, "gi"), "<mark>$1</mark>");
    }
    return safe;
  }

  function toast(message, type = "info") {
    const el = document.createElement("div");
    el.className = `toast ${type}`;
    el.textContent = message;
    $("#toast-stack").appendChild(el);
    setTimeout(() => el.remove(), 4200);
  }

  function openModal(title, htmlContent, wide = false) {
    $("#modal-title").textContent = title;
    $("#modal-body").innerHTML = htmlContent;
    $("#modal-box").classList.toggle("wide", Boolean(wide));
    $("#modal-backdrop").classList.remove("hidden");
  }

  function closeModal() {
    $("#modal-backdrop").classList.add("hidden");
    $("#modal-body").innerHTML = "";
  }

  async function api(path, options = {}) {
    const headers = new Headers(options.headers || {});
    if (STATE.token) headers.set("Authorization", `Bearer ${STATE.token}`);
    if (options.body && !(options.body instanceof FormData) && !headers.has("Content-Type")) {
      headers.set("Content-Type", "application/json");
    }
    const res = await fetch(path, { ...options, headers });
    if (res.status === 401 && !path.includes("/api/auth/login")) {
      doLogout(true);
      throw new Error("Session expired. Please sign in again.");
    }
    if (!res.ok) {
      let msg = `Request failed (${res.status})`;
      try {
        const data = await res.json();
        msg = data.detail || msg;
      } catch (_) {}
      throw new Error(msg);
    }
    const ct = res.headers.get("content-type") || "";
    if (ct.includes("application/json")) return res.json();
    return res.text();
  }

  function canReview() {
    return ["reviewer", "director", "admin"].includes(STATE.user?.role);
  }

  function canFinalApprove() {
    return ["director", "admin"].includes(STATE.user?.role);
  }

  // ================= AUTH =================
  async function loadDemoAccounts() {
    try {
      const accounts = await api("/api/auth/demo-accounts");
      $("#demo-accounts-list").innerHTML = accounts
        .map(
          (a) => `
        <button type="button" class="demo-btn" data-user="${esc(a.username)}" data-pass="${esc(a.hint)}">
          <div>
            <strong>${esc(a.label)}</strong>
            <span>${esc(a.role_label)} · <code>${esc(a.username)}</code></span>
          </div>
          <span class="demo-role-tag">${esc(a.role.replace("_", " "))}</span>
        </button>`
        )
        .join("");

      $$(".demo-btn").forEach((btn) => {
        btn.addEventListener("click", () => {
          $("#login-username").value = btn.dataset.user;
          $("#login-password").value = btn.dataset.pass;
          performLogin(btn.dataset.user, btn.dataset.pass);
        });
      });
    } catch (_) {}
  }

  async function performLogin(username, password) {
    const errBox = $("#login-error");
    errBox.classList.add("hidden");
    try {
      const data = await api("/api/auth/login", {
        method: "POST",
        body: JSON.stringify({ username, password }),
      });
      STATE.token = data.access_token;
      STATE.user = data.user;
      localStorage.setItem(TOKEN_KEY, data.access_token);
      await enterApp();
      toast(`Welcome, ${data.user.full_name}`, "success");
    } catch (err) {
      errBox.textContent = err.message;
      errBox.classList.remove("hidden");
    }
  }

  function doLogout(silent = false) {
    STATE.token = null;
    STATE.user = null;
    localStorage.removeItem(TOKEN_KEY);
    $("#app-shell").classList.add("hidden");
    $("#login-view").classList.remove("hidden");
    if (!silent) toast("Signed out safely.", "info");
  }

  async function enterApp() {
    if (!STATE.user) {
      STATE.user = await api("/api/auth/me");
    }
    STATE.meta = await api("/api/meta");
    STATE.projectsCache = await api("/api/projects");

    $("#login-view").classList.add("hidden");
    $("#app-shell").classList.remove("hidden");
    $("#user-name").textContent = STATE.user.full_name;
    $("#user-role").textContent = STATE.meta.roles[STATE.user.role] || STATE.user.role;
    $("#user-avatar").textContent = initials(STATE.user.full_name);

    await refreshSidebarHealth();
    await loadNotifications();
    switchView(STATE.activeView || "dashboard");
  }

  async function refreshSidebarHealth() {
    try {
      const summary = await api("/api/dashboard/summary");
      const k = summary.kpis;
      const widget = $("#sidebar-chain-btn");
      widget.classList.toggle("invalid", !k.blockchain_valid);
      $("#sidebar-chain-label").textContent = k.blockchain_valid ? "Chain Verified" : "Integrity Alert";
      $("#sidebar-chain-height").textContent = `${k.blockchain_height} blocks · ${k.tampered_files} alerts`;

      const apBadge = $("#nav-approval-badge");
      if (k.pending_approvals > 0) {
        apBadge.textContent = k.pending_approvals;
        apBadge.classList.remove("hidden");
      } else {
        apBadge.classList.add("hidden");
      }
      const nBadge = $("#notif-badge");
      if (k.unread_notifications > 0) {
        nBadge.textContent = k.unread_notifications;
        nBadge.classList.remove("hidden");
      } else {
        nBadge.classList.add("hidden");
      }
      return summary;
    } catch (_) {
      return null;
    }
  }

  async function loadNotifications() {
    try {
      const items = await api("/api/notifications");
      const list = $("#notif-list");
      if (!items.length) {
        list.innerHTML = `<div class="notif-item"><span class="muted">No notifications yet.</span></div>`;
        return;
      }
      list.innerHTML = items
        .map(
          (n) => `
        <div class="notif-item ${n.is_read ? "" : "unread"}">
          <strong>${esc(n.title)}</strong>
          <div>${esc(n.message)}</div>
          <small>${esc(fmtDate(n.created_at))}</small>
        </div>`
        )
        .join("");
    } catch (_) {}
  }

  function switchView(view) {
    STATE.activeView = view;
    $$("#sidebar-nav .nav-item").forEach((el) => el.classList.toggle("active", el.dataset.view === view));
    const [title, subtitle] = VIEW_META[view] || VIEW_META.dashboard;
    $("#page-title").textContent = title;
    $("#page-subtitle").textContent = subtitle;

    const loaders = {
      dashboard: renderDashboard,
      search: renderSearchView,
      projects: renderProjectsView,
      uploads: renderUploadsView,
      approvals: renderApprovalsView,
      sources: renderSourcesView,
      suggestions: renderSuggestionsView,
      blockchain: renderBlockchainView,
    };
    (loaders[view] || renderDashboard)();
  }

  // ================= VIEW: DASHBOARD =================
  async function renderDashboard() {
    const mc = $("#main-content");
    mc.innerHTML = `<div class="empty-state">Loading monitoring telemetry…</div>`;
    const data = await refreshSidebarHealth();
    if (!data) {
      mc.innerHTML = `<div class="empty-state">Unable to load dashboard summary.</div>`;
      return;
    }
    const k = data.kpis;
    const srcEntries = ["SAP", "EMAIL", "EOFFICE", "SCAN_DOC", "DATABASE", "OFFICER_UPLOAD"].map((key) => ({
      key,
      label: SOURCE_BADGE[key][0],
      color: SOURCE_BADGE[key][2],
      count: data.source_breakdown[key] || 0,
    }));
    const maxSrc = Math.max(1, ...srcEntries.map((s) => s.count));

    const stageOrder = ["DRAFT", "SUBMITTED", "UNDER_REVIEW", "PENDING_FINAL", "APPROVED", "CHANGES_REQUESTED"];
    const stageColors = {
      DRAFT: "#64748b",
      SUBMITTED: "#0284c7",
      UNDER_REVIEW: "#4338ca",
      PENDING_FINAL: "#d97706",
      APPROVED: "#059669",
      CHANGES_REQUESTED: "#dc2626",
    };
    const maxStage = Math.max(1, ...stageOrder.map((st) => data.status_breakdown[st] || 0));

    mc.innerHTML = `
      <div class="kpi-grid">
        <div class="kpi-card">
          <div class="kpi-label">Active Projects</div>
          <div class="kpi-value">${k.total_projects}</div>
          <div class="kpi-foot">Across 6 airports</div>
        </div>
        <div class="kpi-card">
          <div class="kpi-label">Pending Approvals</div>
          <div class="kpi-value" style="color:${k.pending_approvals ? "var(--amber)" : "var(--emerald)"}">${k.pending_approvals}</div>
          <div class="kpi-foot">In workflow pipeline</div>
        </div>
        <div class="kpi-card">
          <div class="kpi-label">Verified Uploads</div>
          <div class="kpi-value">${k.verified_documents}</div>
          <div class="kpi-foot">SHA-256 anchored</div>
        </div>
        <div class="kpi-card">
          <div class="kpi-label">Source Pool Records</div>
          <div class="kpi-value">${k.source_records}</div>
          <div class="kpi-foot">${k.linked_records} linked to projects</div>
        </div>
        <div class="kpi-card">
          <div class="kpi-label">Open Suggestions</div>
          <div class="kpi-value">${k.open_suggestions}</div>
          <div class="kpi-foot">Collaborative queue</div>
        </div>
        <div class="kpi-card highlight" style="cursor:pointer" id="kpi-chain-card">
          <div class="kpi-label">Blockchain Ledger</div>
          <div class="kpi-value">${k.blockchain_height}</div>
          <div class="kpi-foot">${k.blockchain_valid ? "● All Blocks & Files Valid" : "● Integrity Issue Detected"}</div>
        </div>
      </div>

      <div class="grid-even">
        <div class="card">
          <div class="card-head">
            <h3>Data Source Ingestion Distribution</h3>
            <button class="btn btn-outline btn-xs" id="dash-sync-btn">Sync All 5 Sources</button>
          </div>
          <div class="card-body">
            <div class="bar-list">
              ${srcEntries
                .map(
                  (s) => `
                <div class="bar-row">
                  <strong>${esc(s.label)}</strong>
                  <div class="bar-track"><div class="bar-fill" style="width:${(s.count / maxSrc) * 100}%;background:${s.color}"></div></div>
                  <div class="bar-count">${s.count}</div>
                </div>`
                )
                .join("")}
            </div>
          </div>
        </div>

        <div class="card">
          <div class="card-head">
            <h3>Approval Pipeline Breakdown</h3>
            <button class="link-btn" id="dash-open-approvals">Open Queue →</button>
          </div>
          <div class="card-body">
            <div class="bar-list">
              ${stageOrder
                .map((st) => {
                  const cnt = data.status_breakdown[st] || 0;
                  return `
                <div class="bar-row">
                  <span>${esc(fmtStatus(st))}</span>
                  <div class="bar-track"><div class="bar-fill" style="width:${(cnt / maxStage) * 100}%;background:${stageColors[st]}"></div></div>
                  <div class="bar-count">${cnt}</div>
                </div>`;
                })
                .join("")}
            </div>
          </div>
        </div>
      </div>

      <div class="grid-2">
        <div class="card">
          <div class="card-head">
            <h3>Airport-wise Compliance Overview</h3>
            <button class="link-btn" id="dash-open-projects">View Projects →</button>
          </div>
          <div class="table-wrap">
            <table>
              <thead><tr><th>ICAO</th><th>Airport</th><th>Cat</th><th>Projects</th><th>Avg Compliance</th></tr></thead>
              <tbody>
                ${data.airports_overview
                  .map((a) => {
                    const col = a.avg_compliance >= 85 ? "var(--emerald)" : a.avg_compliance >= 70 ? "var(--amber)" : "var(--red)";
                    return `
                  <tr>
                    <td><strong class="mono">${esc(a.code)}</strong> <span class="tag-pill">${esc(a.iata)}</span></td>
                    <td>${esc(a.name)}<br><small style="color:var(--text-muted)">${esc(a.city)}</small></td>
                    <td><span class="badge badge-slate">${esc(a.category)}</span></td>
                    <td>${a.project_count}</td>
                    <td>
                      <div style="display:flex;align-items:center;gap:8px">
                        <div class="progress-bar" style="flex:1"><div class="progress-fill" style="width:${a.avg_compliance}%;background:${col}"></div></div>
                        <strong class="mono" style="font-size:12px">${a.avg_compliance}%</strong>
                      </div>
                    </td>
                  </tr>`;
                  })
                  .join("")}
              </tbody>
            </table>
          </div>
        </div>

        <div class="card">
          <div class="card-head">
            <h3>Upcoming License Expiries</h3>
            <span class="badge badge-amber">Watchlist</span>
          </div>
          <div class="table-wrap">
            <table>
              <thead><tr><th>Project</th><th>Airport</th><th>Expiry</th><th>Status</th></tr></thead>
              <tbody>
                ${data.expiring_licenses
                  .map(
                    (p) => `
                  <tr style="cursor:pointer" data-open-project="${p.id}">
                    <td><strong class="mono">${esc(p.project_code)}</strong><br><small style="color:var(--text-muted)">${esc(p.title.slice(0, 38))}${p.title.length > 38 ? "…" : ""}</small></td>
                    <td class="mono">${esc(p.airport_code)}</td>
                    <td class="mono">${esc(p.license_expiry_date)}</td>
                    <td><span class="badge ${STATUS_BADGE[p.status] || "badge-slate"}">${esc(fmtStatus(p.status))}</span></td>
                  </tr>`
                  )
                  .join("")}
              </tbody>
            </table>
          </div>
        </div>
      </div>

      <div class="card">
        <div class="card-head">
          <h3>Latest Anchored Blockchain Events</h3>
          <button class="link-btn" id="dash-open-chain">Explore Ledger →</button>
        </div>
        <div class="table-wrap">
          <table>
            <thead><tr><th>Block</th><th>Action</th><th>Actor</th><th>Summary</th><th>Project</th><th>Block Hash</th></tr></thead>
            <tbody>
              ${data.recent_blocks
                .map(
                  (b) => `
                <tr>
                  <td><strong class="mono">#${b.block_index}</strong></td>
                  <td><span class="badge badge-emerald">${esc(b.action_type)}</span></td>
                  <td>${esc(b.actor)}</td>
                  <td>${esc(b.summary)}</td>
                  <td class="mono">${esc(b.project_code || "GLOBAL")}</td>
                  <td class="mono" style="font-size:11px">${esc(shortHash(b.block_hash, 12))}</td>
                </tr>`
                )
                .join("")}
            </tbody>
          </table>
        </div>
      </div>
    `;

    $("#kpi-chain-card").onclick = () => switchView("blockchain");
    $("#dash-open-approvals").onclick = () => switchView("approvals");
    $("#dash-open-projects").onclick = () => switchView("projects");
    $("#dash-open-chain").onclick = () => switchView("blockchain");
    $("#dash-sync-btn").onclick = async () => {
      await runConnectorSync();
      renderDashboard();
    };
    $$("[data-open-project]", mc).forEach((el) => {
      el.onclick = () => openProjectDrawer(Number(el.dataset.openProject));
    });
  }

  // ================= VIEW: HOUR-OF-NEED SEARCH =================
  async function renderSearchView() {
    const mc = $("#main-content");
    const projects = await api("/api/projects");
    STATE.projectsCache = projects;
    const allSources = ["SAP", "EMAIL", "EOFFICE", "SCAN_DOC", "DATABASE", "OFFICER_UPLOAD"];

    mc.innerHTML = `
      <div class="search-hero">
        <h2>Hour-of-Need Unified Retrieval</h2>
        <p>Search simultaneously across SAP ERP, E-mail threads, E-office notings, OCR Scan Documents, Legacy DB &amp; Officer Uploads — ranked by relevance and linked to licensing projects.</p>
        <form id="search-form" class="search-box">
          <input type="text" id="search-query-input" placeholder="Try: runway friction VABB, fire category VIDP, ILS calibration, environmental NOC..." value="${esc(STATE.searchState.query)}" />
          <button type="submit" class="btn btn-primary" style="padding:0 22px">Retrieve Now</button>
        </form>
        <div class="preset-row">
          <span>Quick Recall:</span>
          ${["runway friction VABB", "fire category VIDP", "ILS calibration", "environmental NOC VOMM", "SAP PO lighting", "RFFS response time"]
            .map((p) => `<button type="button" class="preset-chip" data-preset="${esc(p)}">${esc(p)}</button>`)
            .join("")}
        </div>
      </div>

      <div class="section-bar">
        <div class="filter-group" id="search-source-pills">
          ${allSources
            .map((s) => {
              const active = STATE.searchState.sourceTypes.includes(s);
              return `<button type="button" class="source-filter-pill ${active ? "active" : ""}" data-src="${s}">${esc(SOURCE_BADGE[s][0])}</button>`;
            })
            .join("")}
        </div>
        <div class="filter-group">
          <select id="search-airport">
            <option value="">All Airports</option>
            ${STATE.meta.airports.map((a) => `<option value="${esc(a.code)}" ${STATE.searchState.airport === a.code ? "selected" : ""}>${esc(a.code)} — ${esc(a.city)}</option>`).join("")}
          </select>
          <select id="search-project">
            <option value="">All Projects</option>
            ${projects.map((p) => `<option value="${p.id}" ${String(STATE.searchState.projectId) === String(p.id) ? "selected" : ""}>${esc(p.project_code)} (${esc(p.airport_code)})</option>`).join("")}
          </select>
        </div>
      </div>

      <div id="search-meta" style="font-size:12.5px;color:var(--text-muted);margin-bottom:12px"></div>
      <div id="search-results"></div>
    `;

    const runSearch = async () => {
      STATE.searchState.query = $("#search-query-input").value.trim();
      STATE.searchState.airport = $("#search-airport").value;
      STATE.searchState.projectId = $("#search-project").value;

      const payload = {
        query: STATE.searchState.query,
        source_types: STATE.searchState.sourceTypes.length ? STATE.searchState.sourceTypes : null,
        airport_code: STATE.searchState.airport || null,
        project_id: STATE.searchState.projectId ? Number(STATE.searchState.projectId) : null,
        limit: 50,
      };
      const res = await api("/api/search", { method: "POST", body: JSON.stringify(payload) });
      const breakdownText = Object.entries(res.source_breakdown || {})
        .map(([k, v]) => `${SOURCE_BADGE[k]?.[0] || k}: ${v}`)
        .join(" · ");
      $("#search-meta").textContent = res.query
        ? `Found ${res.total} matching item(s) for "${res.query}"${breakdownText ? ` (${breakdownText})` : ""}`
        : `Showing ${res.returned} of ${res.total} indexed record(s)${breakdownText ? ` · ${breakdownText}` : ""}`;

      if (!res.items.length) {
        $("#search-results").innerHTML = `<div class="empty-state">No matching records found. Try broader keywords or clear source filters.</div>`;
        return;
      }

      $("#search-results").innerHTML = res.items
        .map((item) => {
          const [sLabel, sCls] = SOURCE_BADGE[item.source_type] || [item.source_type, "badge-slate"];
          return `
          <div class="search-result-card">
            <div style="display:flex;justify-content:space-between;align-items:flex-start;gap:12px;flex-wrap:wrap">
              <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap">
                <span class="badge ${sCls}">${esc(sLabel)}</span>
                <code style="font-size:12px;font-weight:700;color:var(--navy)">${esc(item.ref_code)}</code>
                <span class="badge badge-slate mono">${esc(item.airport_code)}</span>
                <span style="font-size:11.5px;color:var(--text-muted)">${esc(item.date)}</span>
              </div>
              <span class="badge badge-emerald">Score: ${esc(item.score)}</span>
            </div>
            <h4 style="margin:8px 0 5px;font-size:15px">${highlightTerms(item.title, item.matched_terms)}</h4>
            <p style="margin:0 0 9px;font-size:13px;color:var(--text-soft)">${highlightTerms(item.snippet, item.matched_terms)}</p>
            <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px">
              <div style="display:flex;gap:6px;flex-wrap:wrap;align-items:center">
                ${(item.linked_projects || [])
                  .map(
                    (lp) =>
                      `<button type="button" class="btn btn-outline btn-xs" data-open-proj="${lp.project_id}">Project: ${esc(lp.project_code)} (${Math.round(lp.confidence * 100)}%)</button>`
                  )
                  .join("")}
                ${(item.tags || []).slice(0, 4).map((t) => `<span class="tag-pill">#${esc(t)}</span>`).join("")}
              </div>
              ${item.hash ? `<code style="font-size:10.5px;color:var(--text-muted)">SHA-256: ${esc(shortHash(item.hash, 10))}</code>` : ""}
            </div>
          </div>`;
        })
        .join("");

      $$("[data-open-proj]", $("#search-results")).forEach((b) => {
        b.onclick = () => openProjectDrawer(Number(b.dataset.openProj));
      });
    };

    $("#search-form").onsubmit = (e) => {
      e.preventDefault();
      runSearch();
    };
    $("#search-airport").onchange = runSearch;
    $("#search-project").onchange = runSearch;
    $$(".preset-chip", mc).forEach((btn) => {
      btn.onclick = () => {
        $("#search-query-input").value = btn.dataset.preset;
        runSearch();
      };
    });
    $$(".source-filter-pill", mc).forEach((btn) => {
      btn.onclick = () => {
        const src = btn.dataset.src;
        const idx = STATE.searchState.sourceTypes.indexOf(src);
        if (idx >= 0) STATE.searchState.sourceTypes.splice(idx, 1);
        else STATE.searchState.sourceTypes.push(src);
        btn.classList.toggle("active");
        runSearch();
      };
    });

    runSearch();
  }

  // ================= VIEW: PROJECTS =================
  async function renderProjectsView() {
    const mc = $("#main-content");
    const projects = await api("/api/projects");
    STATE.projectsCache = projects;

    mc.innerHTML = `
      <div class="section-bar">
        <div class="filter-group">
          <input type="text" id="proj-search" placeholder="Filter by code, title or airport..." style="width:260px" />
          <select id="proj-airport">
            <option value="">All Airports</option>
            ${STATE.meta.airports.map((a) => `<option value="${esc(a.code)}">${esc(a.code)} — ${esc(a.city)}</option>`).join("")}
          </select>
          <select id="proj-status">
            <option value="">All Statuses</option>
            ${["DRAFT", "SUBMITTED", "UNDER_REVIEW", "PENDING_FINAL", "APPROVED", "CHANGES_REQUESTED", "REJECTED"]
              .map((s) => `<option value="${s}">${esc(fmtStatus(s))}</option>`)
              .join("")}
          </select>
        </div>
        <button class="btn btn-primary" id="new-project-btn">+ New Licensing Project</button>
      </div>
      <div id="projects-grid" class="grid-3"></div>
    `;

    const drawGrid = () => {
      const q = $("#proj-search").value.trim().toLowerCase();
      const ap = $("#proj-airport").value;
      const st = $("#proj-status").value;
      const filtered = projects.filter((p) => {
        if (ap && p.airport_code !== ap) return false;
        if (st && p.status !== st) return false;
        if (q && !`${p.project_code} ${p.title} ${p.airport_code} ${p.description}`.toLowerCase().includes(q)) return false;
        return true;
      });
      if (!filtered.length) {
        $("#projects-grid").innerHTML = `<div class="empty-state" style="grid-column:1/-1">No licensing projects match these filters.</div>`;
        return;
      }
      $("#projects-grid").innerHTML = filtered
        .map(
          (p) => `
        <div class="project-card" data-pid="${p.id}">
          <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap">
            <code style="font-weight:800;font-size:12px;color:var(--navy)">${esc(p.project_code)}</code>
            <span class="badge ${STATUS_BADGE[p.status] || "badge-slate"}">${esc(fmtStatus(p.status))}</span>
          </div>
          <h4>${esc(p.title)}</h4>
          <p>${esc(p.description)}</p>
          <div style="display:flex;gap:6px;flex-wrap:wrap">
            <span class="badge badge-slate mono">${esc(p.airport_code)} · ${esc(p.airport_city)}</span>
            <span class="badge ${PRIORITY_BADGE[p.priority] || "badge-slate"}">${esc(p.priority)}</span>
          </div>
          <div style="display:flex;align-items:center;gap:8px;font-size:11.5px">
            <span style="color:var(--text-muted)">Compliance</span>
            <div class="progress-bar" style="flex:1"><div class="progress-fill" style="width:${p.compliance_score}%;background:${p.compliance_score >= 85 ? "var(--emerald)" : p.compliance_score >= 70 ? "var(--amber)" : "var(--red)"}"></div></div>
            <strong class="mono">${p.compliance_score}%</strong>
          </div>
          <div class="project-stats">
            <span>📄 ${p.doc_count} uploads</span>
            <span>🔗 ${p.linked_source_count} linked sources</span>
            <span>💬 ${p.open_suggestion_count} open sug.</span>
          </div>
        </div>`
        )
        .join("");

      $$(".project-card", $("#projects-grid")).forEach((card) => {
        card.onclick = () => openProjectDrawer(Number(card.dataset.pid));
      });
    };

    $("#proj-search").oninput = drawGrid;
    $("#proj-airport").onchange = drawGrid;
    $("#proj-status").onchange = drawGrid;
    $("#new-project-btn").onclick = openNewProjectModal;
    drawGrid();
  }

  function openNewProjectModal() {
    openModal(
      "Create New Airport Licensing Project",
      `
      <form id="create-proj-form" class="form-stack">
        <div class="form-grid">
          <label><span>Project Code *</span><input name="project_code" placeholder="e.g. LIC-DEL-2026-07" required /></label>
          <label><span>Airport (ICAO) *</span>
            <select name="airport_code" required>
              ${STATE.meta.airports.map((a) => `<option value="${esc(a.code)}">${esc(a.code)} — ${esc(a.name)}</option>`).join("")}
            </select>
          </label>
          <label class="col-span-2"><span>Project Title *</span><input name="title" placeholder="e.g. Terminal 3 Apron Safety License Amendment" required /></label>
          <label><span>License Type *</span><input name="license_type" placeholder="Aerodrome License Renewal" required /></label>
          <label><span>Priority</span>
            <select name="priority">
              <option value="LOW">LOW</option>
              <option value="MEDIUM" selected>MEDIUM</option>
              <option value="HIGH">HIGH</option>
              <option value="CRITICAL">CRITICAL</option>
            </select>
          </label>
          <label><span>Target Completion Date</span><input type="date" name="target_date" /></label>
          <label><span>Current License Expiry</span><input type="date" name="license_expiry_date" /></label>
          <label class="col-span-2"><span>Tags (comma-separated for auto-linking)</span><input name="tags" placeholder="runway, rffs, friction, lighting, noc" /></label>
          <label class="col-span-2"><span>Description *</span><textarea name="description" required placeholder="Scope, regulatory requirements, and key licensing objectives..."></textarea></label>
        </div>
        <div class="form-error hidden" id="create-proj-err"></div>
        <div style="display:flex;justify-content:flex-end;gap:10px">
          <button type="button" class="btn btn-outline" id="cancel-proj-btn">Cancel</button>
          <button type="submit" class="btn btn-primary">Create &amp; Auto-Link Sources</button>
        </div>
      </form>`
    );
    $("#cancel-proj-btn").onclick = closeModal;
    $("#create-proj-form").onsubmit = async (e) => {
      e.preventDefault();
      const fd = new FormData(e.target);
      const err = $("#create-proj-err");
      err.classList.add("hidden");
      try {
        const res = await api("/api/projects", {
          method: "POST",
          body: JSON.stringify({
            project_code: fd.get("project_code"),
            title: fd.get("title"),
            airport_code: fd.get("airport_code"),
            license_type: fd.get("license_type"),
            priority: fd.get("priority"),
            target_date: fd.get("target_date") || null,
            license_expiry_date: fd.get("license_expiry_date") || null,
            description: fd.get("description"),
            tags: String(fd.get("tags") || "").split(",").map((s) => s.trim()).filter(Boolean),
          }),
        });
        closeModal();
        toast(`Created ${res.project_code} and auto-linked ${res.auto_linked_count || 0} source record(s).`, "success");
        await refreshSidebarHealth();
        if (STATE.activeView === "projects") renderProjectsView();
        openProjectDrawer(res.id);
      } catch (ex) {
        err.textContent = ex.message;
        err.classList.remove("hidden");
      }
    };
  }

  async function openProjectDrawer(projectId, activeTab = "sources") {
    const detail = await api(`/api/projects/${projectId}`);
    const p = detail.project;
    const steps = ["DRAFT", "SUBMITTED", "UNDER_REVIEW", "PENDING_FINAL", "APPROVED"];
    const currIdx = steps.indexOf(p.status);
    const isReturned = p.status === "CHANGES_REQUESTED" || p.status === "REJECTED";

    const actions = [];
    if (["DRAFT", "CHANGES_REQUESTED"].includes(p.status)) {
      actions.push({ action: "SUBMIT", label: "Submit for Review", cls: "btn-primary" });
    }
    if (p.status === "SUBMITTED" && canReview()) {
      actions.push({ action: "PICK_UP", label: "Pick Up Review", cls: "btn-outline" });
      actions.push({ action: "APPROVE", label: "Approve Stage 1", cls: "btn-emerald" });
      actions.push({ action: "REQUEST_CHANGES", label: "Request Changes", cls: "btn-amber" });
    }
    if (p.status === "UNDER_REVIEW" && canReview()) {
      actions.push({ action: "APPROVE", label: "Approve Stage 1 → Final", cls: "btn-emerald" });
      actions.push({ action: "REQUEST_CHANGES", label: "Request Changes", cls: "btn-amber" });
    }
    if (p.status === "PENDING_FINAL" && canFinalApprove()) {
      actions.push({ action: "APPROVE", label: "Grant Final Approval", cls: "btn-emerald" });
      actions.push({ action: "REQUEST_CHANGES", label: "Request Changes", cls: "btn-amber" });
      actions.push({ action: "REJECT", label: "Reject", cls: "btn-danger" });
    }

    const renderTabBody = (tab) => {
      if (tab === "sources") {
        if (!detail.linked_sources.length) return `<div class="empty-state">No linked records yet. Click "Auto-Link Sources" above.</div>`;
        return `
          <div class="table-wrap"><table>
            <thead><tr><th>Source</th><th>Ref</th><th>Title &amp; Summary</th><th>Date</th><th>Match</th><th></th></tr></thead>
            <tbody>
              ${detail.linked_sources
                .map((s) => {
                  const [lbl, cls] = SOURCE_BADGE[s.source_type] || [s.source_type, "badge-slate"];
                  return `<tr>
                    <td><span class="badge ${cls}">${esc(lbl)}</span></td>
                    <td><code style="font-size:11.5px">${esc(s.external_ref)}</code></td>
                    <td><strong>${esc(s.title)}</strong><br><small style="color:var(--text-muted)">${esc(s.summary)}</small></td>
                    <td class="mono" style="font-size:11.5px">${esc(s.record_date)}</td>
                    <td><span class="badge badge-emerald">${Math.round(Number(s.confidence) * 100)}% ${esc(s.link_type)}</span></td>
                    <td><button class="btn btn-outline btn-xs" data-unlink="${s.id}">Unlink</button></td>
                  </tr>`;
                })
                .join("")}
            </tbody>
          </table></div>`;
      }
      if (tab === "documents") {
        if (!detail.documents.length) return `<div class="empty-state">No documents uploaded for this project yet.</div>`;
        return `
          <div class="table-wrap"><table>
            <thead><tr><th>Doc Code</th><th>Title &amp; File</th><th>Category</th><th>Integrity</th><th>Actions</th></tr></thead>
            <tbody>
              ${detail.documents
                .map(
                  (d) => `<tr>
                  <td><code style="font-size:11.5px">${esc(d.doc_code)}</code></td>
                  <td><strong>${esc(d.title)}</strong><br><small style="color:var(--text-muted)">${esc(d.file_name)} · ${fmtBytes(d.file_size)}</small></td>
                  <td>${esc(d.category)}</td>
                  <td><span class="badge ${STATUS_BADGE[d.integrity_status] || "badge-slate"}">${esc(d.integrity_status)}</span></td>
                  <td><a class="btn btn-outline btn-xs" href="/api/documents/${d.id}/download?token=${encodeURIComponent(STATE.token)}">Download</a></td>
                </tr>`
                )
                .join("")}
            </tbody>
          </table></div>`;
      }
      if (tab === "approvals") {
        if (!detail.approvals.length) return `<div class="empty-state">No approval events recorded yet.</div>`;
        return `
          <div class="table-wrap"><table>
            <thead><tr><th>Stage</th><th>Transition</th><th>Actor</th><th>Remarks</th><th>Timestamp</th></tr></thead>
            <tbody>
              ${detail.approvals
                .map(
                  (a) => `<tr>
                  <td><strong>${esc(a.stage)}</strong></td>
                  <td>${esc(fmtStatus(a.from_status))} → <strong>${esc(fmtStatus(a.to_status))}</strong></td>
                  <td>${esc(a.actor_name)}</td>
                  <td>${esc(a.remarks || "—")}</td>
                  <td class="mono" style="font-size:11px">${esc(fmtDate(a.created_at))}</td>
                </tr>`
                )
                .join("")}
            </tbody>
          </table></div>`;
      }
      if (tab === "suggestions") {
        if (!detail.suggestions.length) return `<div class="empty-state">No suggestions attached to this project yet.</div>`;
        return detail.suggestions
          .map(
            (s) => `
          <div class="comment-item" style="margin-bottom:8px">
            <div style="display:flex;justify-content:space-between;gap:8px">
              <strong>${esc(s.suggestion_code)}: ${esc(s.title)}</strong>
              <span class="badge ${STATUS_BADGE[s.status] || "badge-slate"}">${esc(fmtStatus(s.status))}</span>
            </div>
            <div style="margin:4px 0;color:var(--text-soft)">${esc(s.body)}</div>
            <small style="color:var(--text-muted)">By ${esc(s.author_name)} · 👍 ${s.upvotes}</small>
          </div>`
          )
          .join("");
      }
      return detail.blockchain_proofs
        .map(
          (b) => `
        <div class="block-card ${b.block_index === 0 ? "genesis" : ""}" style="padding:10px 13px">
          <div class="block-head">
            <div><strong class="mono">#${b.block_index}</strong> <span class="badge badge-emerald">${esc(b.action_type)}</span> ${esc(b.summary)}</div>
            <small class="mono" style="color:var(--text-muted)">${esc(fmtDate(b.timestamp))}</small>
          </div>
          <div style="font-size:10.5px;font-family:var(--mono);color:var(--text-muted);margin-top:4px">
            Hash: ${esc(b.block_hash)} · Merkle: ${esc(shortHash(b.merkle_root, 14))}
          </div>
        </div>`
        )
        .join("") || `<div class="empty-state">No blockchain records yet.</div>`;
    };

    openModal(
      `${p.project_code} — ${p.title}`,
      `
      <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:10px;margin-bottom:12px">
        <div style="display:flex;gap:7px;flex-wrap:wrap;align-items:center">
          <span class="badge ${STATUS_BADGE[p.status] || "badge-slate"}">${esc(fmtStatus(p.status))}</span>
          <span class="badge badge-slate mono">${esc(p.airport_code)} · ${esc(p.airport_name)}</span>
          <span class="badge ${PRIORITY_BADGE[p.priority] || "badge-slate"}">${esc(p.priority)}</span>
          <span class="badge badge-emerald">Compliance: ${p.compliance_score}%</span>
        </div>
        <div style="display:flex;gap:8px;flex-wrap:wrap">
          <button class="btn btn-outline btn-sm" id="drawer-autolink">⚡ Auto-Link Sources</button>
          <a class="btn btn-navy btn-sm" target="_blank" href="/api/projects/${p.id}/dossier?token=${encodeURIComponent(STATE.token)}">🖨 Export Dossier</a>
        </div>
      </div>

      <p style="margin:0 0 8px;color:var(--text-soft);font-size:13px">${esc(p.description)}</p>
      <div style="font-size:12px;color:var(--text-muted);margin-bottom:6px">
        License: <strong>${esc(p.license_type)}</strong> · Owner: <strong>${esc(p.owner_name)}</strong> · Expiry: <strong class="mono">${esc(p.license_expiry_date || "N/A")}</strong>
      </div>

      <div class="stepper">
        ${steps
          .map((st, idx) => {
            let cls = "step";
            if (isReturned && idx === 1) cls += " alert";
            else if (currIdx > idx) cls += " done";
            else if (currIdx === idx) cls += " current";
            return `<div class="${cls}">${esc(fmtStatus(st))}</div>`;
          })
          .join("")}
      </div>

      ${
        actions.length
          ? `
      <div style="background:var(--surface-alt);border:1px solid var(--border);border-radius:10px;padding:12px;margin-bottom:14px">
        <div style="font-size:12px;font-weight:700;color:var(--navy);margin-bottom:6px">Approval Decision (Anchored on Blockchain)</div>
        <div style="display:flex;gap:8px;flex-wrap:wrap;align-items:center">
          <input type="text" id="drawer-remarks" placeholder="Enter approval remarks or review notes..." style="flex:1;min-width:220px" />
          ${actions.map((a) => `<button type="button" class="btn ${a.cls} btn-sm" data-wf="${a.action}">${esc(a.label)}</button>`).join("")}
        </div>
      </div>`
          : ""
      }

      <div class="tabs" id="drawer-tabs">
        <button class="tab-btn ${activeTab === "sources" ? "active" : ""}" data-tab="sources">Linked Sources (${detail.linked_sources.length})</button>
        <button class="tab-btn ${activeTab === "documents" ? "active" : ""}" data-tab="documents">Officer Uploads (${detail.documents.length})</button>
        <button class="tab-btn ${activeTab === "approvals" ? "active" : ""}" data-tab="approvals">Approvals (${detail.approvals.length})</button>
        <button class="tab-btn ${activeTab === "suggestions" ? "active" : ""}" data-tab="suggestions">Suggestions (${detail.suggestions.length})</button>
        <button class="tab-btn ${activeTab === "chain" ? "active" : ""}" data-tab="chain">Blockchain Proof (${detail.blockchain_proofs.length})</button>
      </div>
      <div id="drawer-tab-content">${renderTabBody(activeTab)}</div>
      `,
      true
    );

    const bindUnlink = () => {
      $$("[data-unlink]", $("#drawer-tab-content")).forEach((btn) => {
        btn.onclick = async () => {
          await api(`/api/projects/${p.id}/link-source/${btn.dataset.unlink}`, { method: "DELETE" });
          toast("Source link removed & logged on blockchain.", "info");
          openProjectDrawer(p.id, "sources");
        };
      });
    };
    bindUnlink();

    $$("#drawer-tabs .tab-btn").forEach((tb) => {
      tb.onclick = () => {
        $$("#drawer-tabs .tab-btn").forEach((x) => x.classList.remove("active"));
        tb.classList.add("active");
        $("#drawer-tab-content").innerHTML = renderTabBody(tb.dataset.tab);
        bindUnlink();
      };
    });

    $("#drawer-autolink").onclick = async () => {
      const res = await api(`/api/projects/${p.id}/auto-link`, { method: "POST" });
      toast(
        res.new_links_created
          ? `Auto-linked ${res.new_links_created} new source record(s)!`
          : "All matching source records are already linked.",
        res.new_links_created ? "success" : "info"
      );
      await refreshSidebarHealth();
      openProjectDrawer(p.id, "sources");
    };

    $$("[data-wf]", $("#modal-body")).forEach((btn) => {
      btn.onclick = async () => {
        const remarks = $("#drawer-remarks")?.value || "";
        try {
          const res = await api(`/api/projects/${p.id}/transition`, {
            method: "POST",
            body: JSON.stringify({ action: btn.dataset.wf, remarks }),
          });
          toast(`${res.project_code} → ${fmtStatus(res.to_status)} (Block #${res.block.block_index})`, "success");
          await refreshSidebarHealth();
          await loadNotifications();
          openProjectDrawer(p.id, "approvals");
          if (STATE.activeView === "projects") renderProjectsView();
          if (STATE.activeView === "approvals") renderApprovalsView();
          if (STATE.activeView === "dashboard") renderDashboard();
        } catch (ex) {
          toast(ex.message, "error");
        }
      };
    });
  }

  // ================= VIEW: OFFICER UPLOADS =================
  async function renderUploadsView() {
    const mc = $("#main-content");
    const [docs, projects] = await Promise.all([api("/api/documents"), api("/api/projects")]);
    STATE.projectsCache = projects;

    mc.innerHTML = `
      <div class="grid-2" style="grid-template-columns: 0.95fr 1.25fr">
        <div class="card">
          <div class="card-head">
            <h3>Upload Airport Licensing Data</h3>
            <span class="badge badge-emerald">SHA-256 Anchored</span>
          </div>
          <div class="card-body">
            <form id="upload-form" class="form-stack">
              <div class="dropzone" id="dropzone">
                <strong id="dropzone-label">Drop file here or click to browse</strong>
                <span>PDF, Images, TXT, CSV, DOCX, XLSX, JSON (max 20 MB)</span>
                <input type="file" id="upload-file" class="hidden" required />
              </div>
              <label><span>Document Title *</span><input name="title" required placeholder="e.g. Runway 29/11 Lighting Audit Report" /></label>
              <div class="form-grid">
                <label><span>Airport (ICAO) *</span>
                  <select name="airport_code" required>
                    ${STATE.meta.airports
                      .map(
                        (a) =>
                          `<option value="${esc(a.code)}" ${STATE.user.airport_code === a.code ? "selected" : ""}>${esc(a.code)} — ${esc(a.city)}</option>`
                      )
                      .join("")}
                  </select>
                </label>
                <label><span>Linked Project</span>
                  <select name="project_id">
                    <option value="">(Unassigned)</option>
                    ${projects.map((p) => `<option value="${p.id}">${esc(p.project_code)} (${esc(p.airport_code)})</option>`).join("")}
                  </select>
                </label>
              </div>
              <div class="form-grid">
                <label><span>Category *</span>
                  <select name="category" required>
                    ${STATE.meta.document_categories.map((c) => `<option value="${esc(c)}">${esc(c)}</option>`).join("")}
                  </select>
                </label>
                <label><span>Document Expiry Date</span><input type="date" name="expiry_date" /></label>
              </div>
              <label><span>Tags (comma-separated)</span><input name="tags" placeholder="runway, lighting, dgca, renewal" /></label>
              <label><span>Description / Summary</span><textarea name="description" rows="2" placeholder="Concise context for reviewers & hour-of-need search..."></textarea></label>
              <label><span>OCR / Extracted Text (Optional — auto-extracted for .txt/.csv/.json)</span><textarea name="extracted_text" rows="2" placeholder="Paste transcript from scanned PDF/certificate if applicable..."></textarea></label>
              <div class="form-error hidden" id="upload-err"></div>
              <button type="submit" class="btn btn-primary btn-block" id="upload-submit">Upload &amp; Anchor on Blockchain</button>
            </form>
          </div>
        </div>

        <div class="card">
          <div class="card-head">
            <h3>Uploaded Evidence Vault (${docs.length})</h3>
            <span class="badge badge-blue">Live Hash Verification</span>
          </div>
          <div class="table-wrap">
            <table>
              <thead><tr><th>Doc</th><th>Airport / Project</th><th>File &amp; SHA-256</th><th>Integrity</th><th>Actions</th></tr></thead>
              <tbody>
                ${docs
                  .map(
                    (d) => `
                  <tr>
                    <td>
                      <code style="font-weight:700;font-size:11.5px">${esc(d.doc_code)}</code>
                      <div style="font-weight:600;margin-top:2px">${esc(d.title)}</div>
                      <small style="color:var(--text-muted)">${esc(d.category)} · ${esc(d.uploaded_by_name)}</small>
                    </td>
                    <td>
                      <span class="badge badge-slate mono">${esc(d.airport_code)}</span>
                      <div style="font-size:11.5px;margin-top:3px" class="mono">${esc(d.project_code || "—")}</div>
                    </td>
                    <td>
                      <div style="font-size:12px">${esc(d.file_name)} (${fmtBytes(d.file_size)})</div>
                      <code style="font-size:10.5px;color:var(--text-muted)">${esc(shortHash(d.sha256_hash, 10))}</code>
                    </td>
                    <td><span class="badge ${STATUS_BADGE[d.integrity_status] || "badge-slate"}">${esc(d.integrity_status)}</span></td>
                    <td style="white-space:nowrap">
                      <button class="btn btn-outline btn-xs" data-verify-doc="${d.id}">Proof</button>
                      <a class="btn btn-outline btn-xs" href="/api/documents/${d.id}/download?token=${encodeURIComponent(STATE.token)}">Get</a>
                    </td>
                  </tr>`
                  )
                  .join("")}
              </tbody>
            </table>
          </div>
        </div>
      </div>
    `;

    const dz = $("#dropzone");
    const fileInput = $("#upload-file");
    dz.onclick = () => fileInput.click();
    fileInput.onchange = () => {
      if (fileInput.files[0]) $("#dropzone-label").textContent = `Selected: ${fileInput.files[0].name} (${fmtBytes(fileInput.files[0].size)})`;
    };
    dz.ondragover = (e) => {
      e.preventDefault();
      dz.classList.add("drag");
    };
    dz.ondragleave = () => dz.classList.remove("drag");
    dz.ondrop = (e) => {
      e.preventDefault();
      dz.classList.remove("drag");
      if (e.dataTransfer.files[0]) {
        fileInput.files = e.dataTransfer.files;
        $("#dropzone-label").textContent = `Selected: ${e.dataTransfer.files[0].name} (${fmtBytes(e.dataTransfer.files[0].size)})`;
      }
    };

    $("#upload-form").onsubmit = async (e) => {
      e.preventDefault();
      const err = $("#upload-err");
      err.classList.add("hidden");
      if (!fileInput.files[0]) {
        err.textContent = "Please choose a file to upload.";
        err.classList.remove("hidden");
        return;
      }
      const fd = new FormData(e.target);
      fd.set("file", fileInput.files[0]);
      if (!fd.get("project_id")) fd.delete("project_id");
      const btn = $("#upload-submit");
      btn.disabled = true;
      btn.textContent = "Hashing & Mining Block…";
      try {
        const res = await api("/api/documents/upload", { method: "POST", body: fd });
        toast(`Uploaded ${res.doc_code} · Anchored in Block #${res.block.block_index}`, "success");
        await refreshSidebarHealth();
        await loadNotifications();
        renderUploadsView();
      } catch (ex) {
        err.textContent = ex.message;
        err.classList.remove("hidden");
        btn.disabled = false;
        btn.textContent = "Upload & Anchor on Blockchain";
      }
    };

    $$("[data-verify-doc]", mc).forEach((b) => {
      b.onclick = async () => {
        const proof = await api(`/api/documents/${b.dataset.verifyDoc}/verify`);
        openModal(
          `Document Hash & Blockchain Proof — ${proof.doc_code}`,
          `
          <div class="integrity-banner ${proof.integrity_status === "VERIFIED" ? "" : "invalid"}">
            <strong>Status: ${esc(proof.integrity_status)}</strong>
            <span>${esc(proof.file_name)}</span>
          </div>
          <div class="block-hashes" style="grid-template-columns:1fr">
            <span><strong>Ledger SHA-256:</strong> ${esc(proof.expected_sha256)}</span>
            <span><strong>Live Disk SHA-256:</strong> ${esc(proof.actual_sha256 || "MISSING")}</span>
          </div>
          <h4 style="margin:14px 0 8px">Blockchain Records</h4>
          ${(proof.blockchain_proofs || [])
            .map(
              (blk) => `
            <div class="block-card" style="padding:10px 13px">
              <strong class="mono">Block #${blk.block_index}</strong> · <span class="badge badge-emerald">${esc(blk.action_type)}</span>
              <div style="font-size:12px;margin-top:3px">${esc(blk.summary)}</div>
              <code style="font-size:10.5px;color:var(--text-muted)">${esc(blk.block_hash)}</code>
            </div>`
            )
            .join("")}`
        );
      };
    });
  }

  // ================= VIEW: APPROVALS =================
  async function renderApprovalsView() {
    const mc = $("#main-content");
    const data = await api("/api/approvals");

    mc.innerHTML = `
      <div class="card" style="margin-bottom:18px">
        <div class="card-head">
          <h3>Active Approval Queue (${data.queue.length})</h3>
          <span class="badge badge-blue">Your Role: ${esc(STATE.meta.roles[STATE.user.role] || STATE.user.role)}</span>
        </div>
        <div class="table-wrap">
          <table>
            <thead><tr><th>Project</th><th>Airport</th><th>Priority</th><th>Stage</th><th>Compliance</th><th>Action</th></tr></thead>
            <tbody>
              ${
                data.queue.length
                  ? data.queue
                      .map(
                        (p) => `
                <tr>
                  <td><strong class="mono">${esc(p.project_code)}</strong><br><small style="color:var(--text-muted)">${esc(p.title)}</small></td>
                  <td class="mono">${esc(p.airport_code)}</td>
                  <td><span class="badge ${PRIORITY_BADGE[p.priority] || "badge-slate"}">${esc(p.priority)}</span></td>
                  <td><span class="badge ${STATUS_BADGE[p.status] || "badge-slate"}">${esc(fmtStatus(p.status))}</span></td>
                  <td class="mono"><strong>${p.compliance_score}%</strong></td>
                  <td><button class="btn btn-primary btn-xs" data-review-proj="${p.id}">Open Review</button></td>
                </tr>`
                      )
                      .join("")
                  : `<tr><td colspan="6" style="text-align:center;color:var(--text-muted);padding:24px">No items awaiting action.</td></tr>`
              }
            </tbody>
          </table>
        </div>
      </div>

      <div class="card">
        <div class="card-head">
          <h3>Complete Approval Audit History</h3>
          <span class="badge badge-emerald">Immutable on Chain</span>
        </div>
        <div class="table-wrap">
          <table>
            <thead><tr><th>Project</th><th>Stage</th><th>Decision</th><th>Transition</th><th>Actor</th><th>Remarks</th><th>Time</th></tr></thead>
            <tbody>
              ${data.history
                .map(
                  (a) => `
                <tr>
                  <td><strong class="mono">${esc(a.project_code || "—")}</strong></td>
                  <td>${esc(a.stage)}</td>
                  <td><span class="badge badge-slate">${esc(a.decision)}</span></td>
                  <td style="font-size:12px">${esc(fmtStatus(a.from_status))} → <strong>${esc(fmtStatus(a.to_status))}</strong></td>
                  <td>${esc(a.actor_name)}</td>
                  <td>${esc(a.remarks || "—")}</td>
                  <td class="mono" style="font-size:11px">${esc(fmtDate(a.created_at))}</td>
                </tr>`
                )
                .join("")}
            </tbody>
          </table>
        </div>
      </div>
    `;

    $$("[data-review-proj]", mc).forEach((b) => {
      b.onclick = () => openProjectDrawer(Number(b.dataset.reviewProj), "approvals");
    });
  }

  // ================= VIEW: DATA SOURCES POOL =================
  async function runConnectorSync() {
    const res = await api("/api/sources/sync", { method: "POST" });
    toast(
      res.new_records_count
        ? `Synced 5 connectors: ${res.new_records_count} new record(s) ingested & ${res.new_links_created} project link(s) created!`
        : `All 5 connectors verified up to date (${res.new_links_created} new link(s)).`,
      res.new_records_count ? "success" : "info"
    );
    await refreshSidebarHealth();
    return res;
  }

  async function renderSourcesView() {
    const mc = $("#main-content");
    const [srcData, projects] = await Promise.all([api("/api/sources"), api("/api/projects")]);
    STATE.projectsCache = projects;

    mc.innerHTML = `
      <div class="section-bar">
        <div class="filter-group">
          <select id="src-filter-type">
            <option value="">All 5 Sources</option>
            ${["SAP", "EMAIL", "EOFFICE", "SCAN_DOC", "DATABASE"].map((s) => `<option value="${s}">${esc(SOURCE_BADGE[s][0])}</option>`).join("")}
          </select>
          <select id="src-filter-airport">
            <option value="">All Airports</option>
            ${STATE.meta.airports.map((a) => `<option value="${esc(a.code)}">${esc(a.code)} — ${esc(a.city)}</option>`).join("")}
          </select>
        </div>
        <div class="filter-group">
          <button class="btn btn-outline" id="btn-ingest-source">+ Ingest Record</button>
          <button class="btn btn-primary" id="btn-sync-sources">↻ Sync All 5 Sources</button>
        </div>
      </div>

      <div class="grid-5">
        ${srcData.connectors
          .map((c) => {
            const [, cls] = SOURCE_BADGE[c.source_type] || [c.source_type, "badge-slate"];
            return `
          <div class="connector-card">
            <div class="conn-top">
              <span class="badge ${cls}">${esc(c.source_type)}</span>
              <span class="badge badge-emerald">● ${esc(c.status)}</span>
            </div>
            <div class="conn-count">${c.records_count}</div>
            <div style="font-size:12px;font-weight:600">${esc(c.display_name)}</div>
            <div class="conn-end" title="${esc(c.endpoint_label)}">${esc(c.endpoint_label)}</div>
            <div style="font-size:10.5px;color:var(--text-muted)">${esc(c.sync_notes)}</div>
          </div>`;
          })
          .join("")}
      </div>

      <div class="card">
        <div class="card-head">
          <h3>Enterprise Source Records Pool</h3>
          <span class="badge badge-slate" id="src-count-label">${srcData.records.length} records</span>
        </div>
        <div class="table-wrap">
          <table>
            <thead><tr><th>Source</th><th>Ref Code</th><th>Airport</th><th>Title &amp; Summary</th><th>Linked Project(s)</th><th>Link</th></tr></thead>
            <tbody id="src-tbody"></tbody>
          </table>
        </div>
      </div>
    `;

    const drawRows = () => {
      const st = $("#src-filter-type").value;
      const ap = $("#src-filter-airport").value;
      const rows = srcData.records.filter((r) => (!st || r.source_type === st) && (!ap || r.airport_code === ap));
      $("#src-count-label").textContent = `${rows.length} records`;
      $("#src-tbody").innerHTML = rows
        .map((r) => {
          const [lbl, cls] = SOURCE_BADGE[r.source_type] || [r.source_type, "badge-slate"];
          return `
          <tr>
            <td><span class="badge ${cls}">${esc(lbl)}</span></td>
            <td><code style="font-size:11.5px;font-weight:700">${esc(r.external_ref)}</code><br><small style="color:var(--text-muted)">${esc(r.record_date)}</small></td>
            <td class="mono">${esc(r.airport_code)}</td>
            <td><strong>${esc(r.title)}</strong><br><small style="color:var(--text-muted)">${esc(r.summary)}</small></td>
            <td>${r.linked_project_codes ? `<span class="badge badge-emerald mono">${esc(r.linked_project_codes)}</span>` : `<span class="badge badge-slate">Unlinked</span>`}</td>
            <td><button class="btn btn-outline btn-xs" data-manual-link="${r.id}" data-ref="${esc(r.external_ref)}">Link Project</button></td>
          </tr>`;
        })
        .join("");

      $$("[data-manual-link]", $("#src-tbody")).forEach((b) => {
        b.onclick = () => {
          openModal(
            `Link ${b.dataset.ref} to a Licensing Project`,
            `
            <form id="manual-link-form" class="form-stack">
              <label><span>Select Project</span>
                <select name="project_id" required>
                  ${projects.map((p) => `<option value="${p.id}">${esc(p.project_code)} — ${esc(p.title)} (${esc(p.airport_code)})</option>`).join("")}
                </select>
              </label>
              <div style="display:flex;justify-content:flex-end;gap:8px">
                <button type="button" class="btn btn-outline" id="cancel-ml">Cancel</button>
                <button type="submit" class="btn btn-primary">Link &amp; Anchor on Chain</button>
              </div>
            </form>`
          );
          $("#cancel-ml").onclick = closeModal;
          $("#manual-link-form").onsubmit = async (e) => {
            e.preventDefault();
            const pid = Number(new FormData(e.target).get("project_id"));
            const res = await api(`/api/projects/${pid}/link-source`, {
              method: "POST",
              body: JSON.stringify({ source_record_id: Number(b.dataset.manualLink) }),
            });
            closeModal();
            toast(`Linked ${res.external_ref} → ${res.project_code}`, "success");
            renderSourcesView();
          };
        };
      });
    };

    $("#src-filter-type").onchange = drawRows;
    $("#src-filter-airport").onchange = drawRows;
    $("#btn-sync-sources").onclick = async () => {
      await runConnectorSync();
      renderSourcesView();
    };
    $("#btn-ingest-source").onclick = () => openIngestSourceModal();
    drawRows();
  }

  function openIngestSourceModal() {
    openModal(
      "Ingest New Enterprise Source Record",
      `
      <form id="ingest-form" class="form-stack">
        <div class="form-grid">
          <label><span>Source System *</span>
            <select name="source_type" required>
              ${["SAP", "EMAIL", "EOFFICE", "SCAN_DOC", "DATABASE"].map((s) => `<option value="${s}">${esc(SOURCE_BADGE[s][0])}</option>`).join("")}
            </select>
          </label>
          <label><span>External Reference ID *</span><input name="external_ref" required placeholder="e.g. SAP-PO-2026-9950" /></label>
          <label><span>Airport (ICAO) *</span>
            <select name="airport_code" required>
              ${STATE.meta.airports.map((a) => `<option value="${esc(a.code)}">${esc(a.code)} — ${esc(a.city)}</option>`).join("")}
            </select>
          </label>
          <label><span>Record Date</span><input type="date" name="record_date" /></label>
          <label class="col-span-2"><span>Title *</span><input name="title" required placeholder="Concise record headline" /></label>
          <label class="col-span-2"><span>Summary *</span><input name="summary" required placeholder="One-line executive summary" /></label>
          <label class="col-span-2"><span>Tags (comma-separated)</span><input name="tags" placeholder="runway, friction, dgca, LIC-DEL-2026-01" /></label>
          <label class="col-span-2"><span>Full Content / OCR Text *</span><textarea name="content" required placeholder="Full message body, SAP PO notes, file noting, or scanned certificate transcript..."></textarea></label>
        </div>
        <div class="form-error hidden" id="ingest-err"></div>
        <div style="display:flex;justify-content:flex-end;gap:8px">
          <button type="button" class="btn btn-outline" id="cancel-ingest">Cancel</button>
          <button type="submit" class="btn btn-primary">Ingest &amp; Anchor on Chain</button>
        </div>
      </form>`
    );
    $("#cancel-ingest").onclick = closeModal;
    $("#ingest-form").onsubmit = async (e) => {
      e.preventDefault();
      const fd = new FormData(e.target);
      const err = $("#ingest-err");
      err.classList.add("hidden");
      try {
        const res = await api("/api/sources/ingest", {
          method: "POST",
          body: JSON.stringify({
            source_type: fd.get("source_type"),
            external_ref: fd.get("external_ref"),
            airport_code: fd.get("airport_code"),
            record_date: fd.get("record_date") || null,
            title: fd.get("title"),
            summary: fd.get("summary"),
            content: fd.get("content"),
            tags: String(fd.get("tags") || "").split(",").map((t) => t.trim()).filter(Boolean),
          }),
        });
        closeModal();
        toast(`Ingested ${res.external_ref} & anchored on blockchain.`, "success");
        await refreshSidebarHealth();
        renderSourcesView();
      } catch (ex) {
        err.textContent = ex.message;
        err.classList.remove("hidden");
      }
    };
  }

  // ================= VIEW: SUGGESTIONS HUB =================
  async function renderSuggestionsView() {
    const mc = $("#main-content");
    const [items, projects] = await Promise.all([api("/api/suggestions"), api("/api/projects")]);
    STATE.projectsCache = projects;

    mc.innerHTML = `
      <div class="section-bar">
        <div style="color:var(--text-soft);font-size:13px">Collaborative mechanism for officers, reviewers, and directors to propose licensing, safety &amp; process improvements.</div>
        <button class="btn btn-primary" id="new-sug-btn">+ Submit Suggestion</button>
      </div>
      <div id="sug-list">
        ${items
          .map(
            (s) => `
          <div class="suggestion-card">
            <div style="display:flex;justify-content:space-between;align-items:flex-start;gap:12px;flex-wrap:wrap">
              <div>
                <div style="display:flex;gap:7px;align-items:center;flex-wrap:wrap;margin-bottom:4px">
                  <code style="font-size:11.5px;font-weight:700;color:var(--navy)">${esc(s.suggestion_code)}</code>
                  <span class="badge ${STATUS_BADGE[s.status] || "badge-slate"}">${esc(fmtStatus(s.status))}</span>
                  <span class="badge ${PRIORITY_BADGE[s.priority] || "badge-slate"}">${esc(s.priority)}</span>
                  <span class="badge badge-violet">${esc(s.category)}</span>
                  ${s.project_code ? `<span class="badge badge-slate mono">${esc(s.project_code)}</span>` : ""}
                </div>
                <h4 style="margin:3px 0 5px;font-size:15px">${esc(s.title)}</h4>
              </div>
              <div style="display:flex;gap:8px;align-items:center">
                <button class="btn btn-outline btn-xs" data-upvote="${s.id}">▲ ${s.upvotes}</button>
                ${
                  canReview()
                    ? `<select data-sug-status="${s.id}" style="padding:4px 8px;font-size:11.5px">
                        ${STATE.meta.suggestion_statuses.map((st) => `<option value="${st}" ${s.status === st ? "selected" : ""}>${esc(fmtStatus(st))}</option>`).join("")}
                      </select>`
                    : ""
                }
              </div>
            </div>
            <p style="margin:0 0 8px;color:var(--text-soft);font-size:13px">${esc(s.body)}</p>
            <div style="font-size:11.5px;color:var(--text-muted)">Proposed by <strong>${esc(s.author_name)}</strong> (${esc(fmtStatus(s.author_role))}) · ${esc(fmtDate(s.created_at))}</div>
            <div class="comment-box">
              ${(s.comments || [])
                .map(
                  (c) => `<div class="comment-item"><strong>${esc(c.author_name)}</strong> <small style="color:var(--text-muted)">· ${esc(fmtDate(c.created_at))}</small><div>${esc(c.body)}</div></div>`
                )
                .join("")}
              <form class="comment-form" data-sug-id="${s.id}" style="display:flex;gap:8px">
                <input type="text" placeholder="Add discussion comment or officer response..." style="flex:1;padding:7px 10px;font-size:12.5px" required />
                <button type="submit" class="btn btn-outline btn-sm">Reply</button>
              </form>
            </div>
          </div>`
          )
          .join("")}
      </div>
    `;

    $("#new-sug-btn").onclick = () => {
      openModal(
        "Submit Improvement Suggestion",
        `
        <form id="create-sug-form" class="form-stack">
          <label><span>Title *</span><input name="title" required placeholder="Brief actionable suggestion title" /></label>
          <div class="form-grid-3">
            <label><span>Category</span>
              <select name="category">
                <option value="COMPLIANCE">Compliance</option>
                <option value="SAFETY">Safety</option>
                <option value="DOCUMENTATION">Documentation</option>
                <option value="PROCESS" selected>Process</option>
                <option value="COST">Cost Optimization</option>
              </select>
            </label>
            <label><span>Priority</span>
              <select name="priority">
                <option value="LOW">LOW</option>
                <option value="MEDIUM" selected>MEDIUM</option>
                <option value="HIGH">HIGH</option>
                <option value="CRITICAL">CRITICAL</option>
              </select>
            </label>
            <label><span>Related Project</span>
              <select name="project_id">
                <option value="">General System</option>
                ${projects.map((p) => `<option value="${p.id}">${esc(p.project_code)}</option>`).join("")}
              </select>
            </label>
          </div>
          <label><span>Suggestion Details *</span><textarea name="body" required placeholder="Explain the issue, recommended change, and expected benefit..."></textarea></label>
          <div style="display:flex;justify-content:flex-end;gap:8px">
            <button type="button" class="btn btn-outline" id="cancel-sug">Cancel</button>
            <button type="submit" class="btn btn-primary">Submit &amp; Log on Chain</button>
          </div>
        </form>`
      );
      $("#cancel-sug").onclick = closeModal;
      $("#create-sug-form").onsubmit = async (e) => {
        e.preventDefault();
        const fd = new FormData(e.target);
        await api("/api/suggestions", {
          method: "POST",
          body: JSON.stringify({
            title: fd.get("title"),
            category: fd.get("category"),
            priority: fd.get("priority"),
            project_id: fd.get("project_id") ? Number(fd.get("project_id")) : null,
            body: fd.get("body"),
          }),
        });
        closeModal();
        toast("Suggestion submitted & anchored on blockchain.", "success");
        await refreshSidebarHealth();
        renderSuggestionsView();
      };
    };

    $$("[data-upvote]", mc).forEach((b) => {
      b.onclick = async () => {
        await api(`/api/suggestions/${b.dataset.upvote}/upvote`, { method: "POST" });
        renderSuggestionsView();
      };
    });
    $$("[data-sug-status]", mc).forEach((sel) => {
      sel.onchange = async () => {
        await api(`/api/suggestions/${sel.dataset.sugStatus}/status`, {
          method: "PATCH",
          body: JSON.stringify({ status: sel.value }),
        });
        toast(`Suggestion updated to ${fmtStatus(sel.value)}.`, "success");
        await refreshSidebarHealth();
        renderSuggestionsView();
      };
    });
    $$(".comment-form", mc).forEach((form) => {
      form.onsubmit = async (e) => {
        e.preventDefault();
        const input = form.querySelector("input");
        await api(`/api/suggestions/${form.dataset.sugId}/comments`, {
          method: "POST",
          body: JSON.stringify({ body: input.value.trim() }),
        });
        toast("Reply added.", "success");
        renderSuggestionsView();
      };
    });
  }

  // ================= VIEW: BLOCKCHAIN LEDGER =================
  async function renderBlockchainView() {
    const mc = $("#main-content");
    const [chainRes, verifyRes] = await Promise.all([
      api("/api/blockchain/blocks?limit=60"),
      api("/api/blockchain/verify"),
    ]);

    mc.innerHTML = `
      <div class="integrity-banner ${verifyRes.valid ? "" : "invalid"}" id="chain-banner">
        <div>
          <strong style="font-size:15px">${verifyRes.valid ? "✓ Blockchain & Vault Integrity Verified" : "⚠ Integrity Tamper Detected!"}</strong>
          <div style="font-size:12.5px;margin-top:2px">
            Checked <strong>${verifyRes.blocks_checked}</strong> chained blocks (PoW difficulty ${verifyRes.difficulty}) and <strong>${verifyRes.files_checked}</strong> disk files · Tampered files: <strong>${verifyRes.tampered_files}</strong> · Last verified: ${esc(fmtDate(verifyRes.verified_at))}
          </div>
        </div>
        <div style="display:flex;gap:8px;flex-wrap:wrap">
          <button class="btn btn-emerald btn-sm" id="btn-verify-chain">Re-Verify Chain</button>
          <button class="btn btn-amber btn-sm" id="btn-sim-tamper">Simulate Tamper Test</button>
          <a class="btn btn-navy btn-sm" href="/api/blockchain/certificate?token=${encodeURIComponent(STATE.token)}" download="aerochain_audit_certificate.json">Export Certificate</a>
        </div>
      </div>

      <div id="tamper-report"></div>

      <div class="section-bar">
        <div style="font-size:13px;color:var(--text-soft)">Showing <strong>${chainRes.items.length}</strong> of <strong>${chainRes.total}</strong> immutable ledger blocks (newest first)</div>
        <input type="text" id="blk-filter" placeholder="Filter by project code, action or actor..." style="width:280px" />
      </div>

      <div id="blocks-container"></div>
    `;

    const drawBlocks = () => {
      const q = $("#blk-filter").value.trim().toLowerCase();
      const filtered = chainRes.items.filter(
        (b) => !q || `${b.block_index} ${b.action_type} ${b.actor} ${b.project_code} ${b.summary}`.toLowerCase().includes(q)
      );
      $("#blocks-container").innerHTML = filtered
        .map(
          (b) => `
        <div class="block-card ${b.block_index === 0 ? "genesis" : ""}">
          <div class="block-head">
            <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap">
              <strong class="mono" style="font-size:14px;color:var(--navy)">Block #${b.block_index}</strong>
              <span class="badge ${b.block_index === 0 ? "badge-indigo" : "badge-emerald"}">${esc(b.action_type)}</span>
              <span class="badge badge-slate mono">${esc(b.project_code || "GLOBAL")}</span>
              <span style="font-size:13px">${esc(b.summary)}</span>
            </div>
            <div style="font-size:11.5px;color:var(--text-muted)">
              ${esc(b.actor)} (${esc(b.role)}) · <span class="mono">${esc(fmtDate(b.timestamp))}</span>
            </div>
          </div>
          <div class="block-hashes">
            <span><strong>Block Hash:</strong> ${esc(b.block_hash)}</span>
            <span><strong>Prev Hash:</strong> ${esc(b.previous_hash)}</span>
            <span><strong>Merkle Root:</strong> ${esc(b.merkle_root)}</span>
            <span><strong>Payload Hash:</strong> ${esc(b.payload_hash)} · <strong>Nonce:</strong> ${b.nonce}</span>
          </div>
          <details style="margin-top:8px">
            <summary style="cursor:pointer;font-size:11.5px;font-weight:600;color:var(--primary)">Inspect Canonical Payload &amp; Authority Signature</summary>
            <div class="block-payload">${esc(JSON.stringify({ payload: b.payload, authority_signature: b.authority_signature }, null, 2))}</div>
          </details>
        </div>`
        )
        .join("");
    };

    $("#blk-filter").oninput = drawBlocks;
    $("#btn-verify-chain").onclick = async () => {
      toast("Running full cryptographic audit across all blocks & files…", "info");
      await refreshSidebarHealth();
      renderBlockchainView();
    };
    $("#btn-sim-tamper").onclick = async () => {
      const sim = await api("/api/blockchain/simulate-tamper", { method: "POST" });
      $("#tamper-report").innerHTML = `
        <div class="integrity-banner warning" style="display:block">
          <div style="display:flex;justify-content:space-between;align-items:center;gap:10px;margin-bottom:8px">
            <strong>🛡 Non-Destructive Tamper Simulation — ${sim.detected ? "TAMPERING IMMEDIATELY CAUGHT" : "NO BLOCK"}</strong>
            <button class="btn btn-outline btn-xs" onclick="this.closest('#tamper-report').innerHTML=''">Dismiss</button>
          </div>
          <div style="font-size:12.5px;margin-bottom:8px">${esc(sim.message)}</div>
          <div class="block-hashes" style="background:#fff">
            <span><strong>Original Block Hash:</strong> ${esc(sim.original_block_hash)}</span>
            <span style="color:var(--red)"><strong>Tampered Block Hash:</strong> ${esc(sim.tampered_block_hash)}</span>
            <span><strong>Original Merkle Root:</strong> ${esc(sim.original_merkle_root)}</span>
            <span style="color:var(--red)"><strong>Tampered Merkle Root:</strong> ${esc(sim.tampered_merkle_root)}</span>
          </div>
        </div>`;
      toast(`Tamper test caught divergence on Block #${sim.block_index}! Live DB untouched.`, "warning");
    };

    drawBlocks();
  }

  // ================= BOOTSTRAP & EVENTS =================
  function bindGlobalEvents() {
    $("#login-form").onsubmit = (e) => {
      e.preventDefault();
      performLogin($("#login-username").value.trim(), $("#login-password").value);
    };
    $("#logout-btn").onclick = () => doLogout(false);
    $("#modal-close").onclick = closeModal;
    $("#modal-backdrop").onclick = (e) => {
      if (e.target === $("#modal-backdrop")) closeModal();
    };
    $("#quick-search-btn").onclick = () => {
      switchView("search");
      setTimeout(() => $("#search-query-input")?.focus(), 80);
    };
    $("#sidebar-chain-btn").onclick = () => switchView("blockchain");

    $$("#sidebar-nav .nav-item").forEach((btn) => {
      btn.onclick = () => switchView(btn.dataset.view);
    });

    $("#notif-btn").onclick = (e) => {
      e.stopPropagation();
      $("#notif-popover").classList.toggle("hidden");
    };
    $("#notif-mark-read").onclick = async () => {
      await api("/api/notifications/mark-read", { method: "POST" });
      await loadNotifications();
      await refreshSidebarHealth();
    };
    document.addEventListener("click", (e) => {
      const wrap = $(".notif-wrap");
      if (wrap && !wrap.contains(e.target)) $("#notif-popover").classList.add("hidden");
    });

    document.addEventListener("keydown", (e) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
        if (!STATE.token) return;
        e.preventDefault();
        switchView("search");
        setTimeout(() => $("#search-query-input")?.focus(), 80);
      }
      if (e.key === "Escape") closeModal();
    });
  }

  async function init() {
    bindGlobalEvents();
    await loadDemoAccounts();
    if (STATE.token) {
      try {
        await enterApp();
      } catch (_) {
        doLogout(true);
      }
    }
  }

  init();
})();
