// Expiry Radar: a floating panel showing time-sensitive documents.
//
// Data sources (all in localStorage, populated by other pages):
//   ki-check:uploaded-docs   -mirror of successful uploads (app.js writes these)
//   ki-check:tracked-docs    -manually added or "track this" items
//   ki-check:roadmap         -the generated roadmap (read for planned docs)
//
// Math is pure frontend: days_until_stale = max_age_days - (today - issue_date).
// Urgency color tiers:
//   green  -≥60 days remaining (or "done", or not yet ordered)
//   yellow -30-59 days remaining
//   orange -14-29 days remaining
//   red    -<14 days remaining
//   grey   -no issue date yet (planned / ordered but not received)

(function () {
  "use strict";

  const STORAGE_KEYS = {
    uploads: "ki-check:uploaded-docs",
    tracked: "ki-check:tracked-docs",
    roadmap: "ki-check:roadmap",
  };

  const DOC_LABELS = {
    ANTRAG_APPROBATION: "Antrag auf Approbation",
    NACHWEIS_ZUSTAENDIGKEIT: "Nachweis der Zuständigkeit",
    CV_SIGNED: "Signed CV (Lebenslauf)",
    DIPLOMA: "Medical diploma",
    CURRICULUM: "Curriculum / study plan",
    ARBEITSZEUGNIS: "Arbeitszeugnis",
    LICENSE: "Home-country license",
    PASSPORT: "Passport (Reisepass)",
    MELDEBESCHEINIGUNG: "Meldebescheinigung",
    BIRTH_CERT: "Birth certificate",
    NAME_CHANGE: "Name change / marriage",
    EU_FUEHRUNGSZEUGNIS: "European Führungszeugnis",
    HEIMAT_FUEHRUNGSZEUGNIS: "Home Führungszeugnis",
    GOOD_STANDING: "Good Standing",
    AERZTLICHE_BESCHEINIGUNG: "Ärztliche Bescheinigung",
    B2_CERT: "B2 German cert",
    FSP_CERT: "FSP certificate",
    PROMOTIONSURKUNDE: "Promotionsurkunde",
  };

  // Universal max-age rules -kept in sync with config/doc_classes.yaml.
  const MAX_AGE_DAYS = {
    EU_FUEHRUNGSZEUGNIS: 90,
    HEIMAT_FUEHRUNGSZEUGNIS: 90,
    GOOD_STANDING: 90,
    AERZTLICHE_BESCHEINIGUNG: 90,
    B2_CERT: 1095,
  };

  let elements = null;
  let state = {
    open: false,
  };
  const PANEL_ID = "radar";
  const panelStore = window.__KI_CHECK_PANEL_STORE__ || null;

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }

  function init() {
    buildUi();
    refresh();
    // React to changes made on other tabs/pages.
    window.addEventListener("storage", (ev) => {
      if (Object.values(STORAGE_KEYS).includes(ev.key)) refresh();
    });
  }

  function buildUi() {
    const bubble = el("button", {
      type: "button",
      className: "radar-bubble",
      title: "Expiry radar",
      "aria-label": "Open document expiry radar",
    });
    bubble.innerHTML =
      '<span aria-hidden="true" class="material-symbols-outlined">radar</span>' +
      '<span class="radar-badge" id="radarBadge" hidden>0</span>' +
      '<span class="radar-bubble-tooltip" aria-hidden="true">Expiry radar</span>';

    const panel = el("aside", {
      className: "radar-panel",
      role: "dialog",
      "aria-label": "Document expiry radar",
      hidden: true,
    });

    panel.innerHTML = `
      <header class="radar-header">
        <div>
          <h2>Document Radar</h2>
          <p class="radar-subtitle">Time-sensitive documents at a glance</p>
        </div>
        <div class="radar-header-actions">
          <button type="button" class="radar-icon-button" id="radarAddButton" title="Add a tracked document" aria-label="Add">+</button>
          <button type="button" class="radar-icon-button" id="radarCloseButton" title="Close" aria-label="Close">×</button>
        </div>
      </header>

      <section class="radar-body" id="radarBody"></section>

      <form class="radar-add-form" id="radarAddForm" hidden>
        <p class="radar-add-title">Track a document</p>
        <label class="field-label">Document type</label>
        <select id="radarAddType">
          ${Object.entries(DOC_LABELS)
            .map(([code, label]) => `<option value="${code}">${label}</option>`)
            .join("")}
        </select>
        <label class="field-label">Issue date (if already received)</label>
        <input type="date" id="radarAddIssue" />
        <div class="radar-add-actions">
          <button type="button" class="action-button tertiary" id="radarAddCancel">Cancel</button>
          <button type="submit" class="action-button primary">Add</button>
        </div>
      </form>
    `;

    document.body.appendChild(bubble);
    document.body.appendChild(panel);

    elements = {
      bubble,
      panel,
      body: panel.querySelector("#radarBody"),
      badge: bubble.querySelector("#radarBadge"),
      addForm: panel.querySelector("#radarAddForm"),
      addType: panel.querySelector("#radarAddType"),
      addIssue: panel.querySelector("#radarAddIssue"),
      addCancel: panel.querySelector("#radarAddCancel"),
      addButton: panel.querySelector("#radarAddButton"),
      closeButton: panel.querySelector("#radarCloseButton"),
    };

    if (panelStore && typeof panelStore.register === "function") {
      panelStore.register(PANEL_ID, {
        onForceClose: () => {
          setOpen(false, { fromPanelStore: true });
        },
        isEventInside: (target) =>
          Boolean(
            target &&
              (elements.panel.contains(target) || elements.bubble.contains(target)),
          ),
      });
    }

    bubble.addEventListener("click", () => setOpen(!state.open));
    elements.closeButton.addEventListener("click", () => setOpen(false));
    elements.addButton.addEventListener("click", () => setAddVisible(true));
    elements.addCancel.addEventListener("click", () => setAddVisible(false));
    elements.addForm.addEventListener("submit", onAddSubmit);

    // Global Esc: close the radar panel when open. Returns focus to the
    // bubble so keyboard users don't lose their place.
    document.addEventListener("keydown", (event) => {
      if (event.key === "Escape" && state.open) {
        setOpen(false);
        elements.bubble.focus();
      }
    });
  }

  function setOpen(open, options = {}) {
    const { fromPanelStore = false } = options;
    state.open = open;
    elements.panel.hidden = !open;
    elements.bubble.setAttribute("aria-expanded", String(open));

    if (panelStore && !fromPanelStore) {
      if (open) {
        panelStore.requestOpen(PANEL_ID);
      } else {
        panelStore.requestClose(PANEL_ID);
      }
    }

    if (open) refresh();
  }

  function setAddVisible(visible) {
    elements.addForm.hidden = !visible;
    if (visible) elements.addType.focus();
  }

  function readJSON(key) {
    try {
      const raw = localStorage.getItem(key);
      return raw ? JSON.parse(raw) : null;
    } catch {
      return null;
    }
  }

  function writeJSON(key, value) {
    try {
      localStorage.setItem(key, JSON.stringify(value));
    } catch {
      /* ignore storage errors */
    }
  }

  // Collects all time-sensitive entries from the three sources into a single list.
  function collectEntries() {
    const entries = [];
    const uploads = readJSON(STORAGE_KEYS.uploads) || [];
    const tracked = readJSON(STORAGE_KEYS.tracked) || [];
    const roadmap = readJSON(STORAGE_KEYS.roadmap);

    for (const u of uploads) {
      const max = MAX_AGE_DAYS[u.doc_class];
      if (!max && !u.expiry_date) continue;
      entries.push({
        source: "uploaded",
        doc_class: u.doc_class,
        label: DOC_LABELS[u.doc_class] || u.doc_class,
        file_name: u.file_name || "",
        issue_date: u.issue_date || null,
        expiry_date: u.expiry_date || null,
        max_age_days: max || null,
        authority: null,
        authority_url: null,
        optimal_order_date: null,
      });
    }

    for (const t of tracked) {
      entries.push({
        source: t.source || "manual",
        doc_class: t.doc_class,
        label: DOC_LABELS[t.doc_class] || t.doc_class,
        file_name: null,
        issue_date: t.issue_date || null,
        expiry_date: null,
        max_age_days: t.max_age_days || MAX_AGE_DAYS[t.doc_class] || null,
        authority: t.authority || null,
        authority_url: t.authority_url || null,
        optimal_order_date: t.optimal_order_date || null,
      });
    }

    // Planned steps from the latest roadmap that haven't been tracked yet.
    if (roadmap && Array.isArray(roadmap.steps)) {
      const trackedKeys = new Set(
        tracked.map((t) => `${t.source || "manual"}:${t.doc_class}`),
      );
      for (const step of roadmap.steps) {
        if (!step.is_time_limited || step.status !== "todo") continue;
        const key = `roadmap:${step.doc_class}`;
        if (trackedKeys.has(key)) continue;
        entries.push({
          source: "planned",
          doc_class: step.doc_class,
          label: DOC_LABELS[step.doc_class] || step.title,
          file_name: null,
          issue_date: null,
          expiry_date: null,
          max_age_days: step.max_age_days || null,
          authority: step.authority,
          authority_url: step.authority_url,
          optimal_order_date: step.optimal_order_date,
        });
      }
    }

    return entries;
  }

  function computeUrgency(entry, today) {
    // If the document has an explicit expiry date (e.g. passport), use that.
    if (entry.expiry_date) {
      const exp = parseISO(entry.expiry_date);
      if (!exp) return { days: null, tier: "grey", label: "Unknown" };
      const days = Math.floor((exp - today) / 86400000);
      return {
        days,
        tier: tierFor(days),
        label: days < 0 ? `Expired ${-days}d ago` : `${days}d until expiry`,
      };
    }

    // Max-age rule based on issue date.
    if (entry.max_age_days && entry.issue_date) {
      const issued = parseISO(entry.issue_date);
      if (!issued) return { days: null, tier: "grey", label: "Unknown date" };
      const age = Math.floor((today - issued) / 86400000);
      const remaining = entry.max_age_days - age;
      return {
        days: remaining,
        tier: tierFor(remaining),
        label:
          remaining < 0
            ? `Stale ${-remaining}d ago`
            : `${remaining}d until stale`,
      };
    }

    // Planned / ordered but no issue date yet.
    if (entry.optimal_order_date) {
      const target = parseISO(entry.optimal_order_date);
      if (target) {
        const days = Math.floor((target - today) / 86400000);
        if (days <= 0) {
          return { days, tier: "red", label: "Order now" };
        }
        if (days <= 14)
          return { days, tier: "orange", label: `Order within ${days}d` };
        if (days <= 30)
          return { days, tier: "yellow", label: `Order within ${days}d` };
        return {
          days,
          tier: "green",
          label: `Order by ${entry.optimal_order_date}`,
        };
      }
    }

    return { days: null, tier: "grey", label: "No date yet" };
  }

  function tierFor(days) {
    if (days < 14) return "red";
    if (days < 30) return "orange";
    if (days < 60) return "yellow";
    return "green";
  }

  function refresh() {
    const entries = collectEntries();
    const today = stripTime(new Date());

    const enriched = entries.map((e) => ({
      ...e,
      urgency: computeUrgency(e, today),
    }));
    // Sort: lowest days-remaining first, then by tier order.
    enriched.sort((a, b) => {
      const rank = { red: 0, orange: 1, yellow: 2, green: 3, grey: 4 };
      if (rank[a.urgency.tier] !== rank[b.urgency.tier]) {
        return rank[a.urgency.tier] - rank[b.urgency.tier];
      }
      const ad = a.urgency.days == null ? Infinity : a.urgency.days;
      const bd = b.urgency.days == null ? Infinity : b.urgency.days;
      return ad - bd;
    });

    renderEntries(enriched);
    updateBadge(enriched);
  }

  function renderEntries(entries) {
    const body = elements.body;
    body.innerHTML = "";

    if (!entries.length) {
      const empty = el("p", { className: "radar-empty" });
      empty.textContent =
        "No time-sensitive documents tracked yet. Upload a document or generate a roadmap to populate your radar, or use the + button to add one manually.";
      body.appendChild(empty);
      return;
    }

    for (const entry of entries) {
      const row = el("div", {
        className: `radar-row radar-tier-${entry.urgency.tier}`,
      });

      const dot = el("span", {
        className: `radar-dot tier-${entry.urgency.tier}`,
        "aria-hidden": "true",
      });
      row.appendChild(dot);

      const main = el("div", { className: "radar-row-main" });

      const title = el("div", { className: "radar-row-title" });
      title.textContent = entry.label;
      main.appendChild(title);

      const sub = el("div", { className: "radar-row-sub" });
      sub.textContent = `${entry.urgency.label} · ${sourceLabel(entry.source)}`;
      main.appendChild(sub);

      if (entry.authority_url) {
        const link = el("a", {
          href: entry.authority_url,
          target: "_blank",
          rel: "noopener noreferrer",
          className: "radar-row-link",
        });
        link.textContent = entry.authority
          ? `Open: ${entry.authority}`
          : "Order document →";
        main.appendChild(link);
      } else if (entry.authority) {
        const auth = el("div", { className: "radar-row-auth" });
        auth.textContent = entry.authority;
        main.appendChild(auth);
      }

      row.appendChild(main);
      body.appendChild(row);
    }
  }

  function sourceLabel(source) {
    switch (source) {
      case "uploaded":
        return "Uploaded";
      case "manual":
        return "Manually added";
      case "roadmap":
        return "From roadmap";
      case "planned":
        return "Planned";
      case "ordered":
        return "Ordered";
      default:
        return source;
    }
  }

  function updateBadge(entries) {
    const urgent = entries.filter(
      (e) => e.urgency.tier === "red" || e.urgency.tier === "orange",
    ).length;
    if (urgent > 0) {
      elements.badge.hidden = false;
      elements.badge.textContent = String(urgent);
    } else {
      elements.badge.hidden = true;
    }
  }

  function onAddSubmit(event) {
    event.preventDefault();
    const docClass = elements.addType.value;
    const issue = elements.addIssue.value || null;
    const tracked = readJSON(STORAGE_KEYS.tracked) || [];
    tracked.push({
      source: "manual",
      doc_class: docClass,
      title: DOC_LABELS[docClass] || docClass,
      issue_date: issue,
      max_age_days: MAX_AGE_DAYS[docClass] || null,
      added_at: new Date().toISOString(),
    });
    writeJSON(STORAGE_KEYS.tracked, tracked);
    elements.addIssue.value = "";
    setAddVisible(false);
    refresh();
  }

  function parseISO(value) {
    if (!value) return null;
    const d = new Date(value);
    return isNaN(d.getTime()) ? null : stripTime(d);
  }

  function stripTime(d) {
    const copy = new Date(d);
    copy.setHours(0, 0, 0, 0);
    return copy;
  }

  function el(tag, attrs) {
    const node = document.createElement(tag);
    for (const [k, v] of Object.entries(attrs || {})) {
      if (k === "className") node.className = v;
      else if (v === true) node.setAttribute(k, "");
      else if (v !== false && v != null) node.setAttribute(k, v);
    }
    return node;
  }
})();
