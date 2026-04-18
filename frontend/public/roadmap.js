// Roadmap page logic: intake form + rendering + PDF export.
// Persists last inputs and generated roadmap in localStorage so users can
// revisit without re-entering data.

(function () {
  "use strict";

  const STORAGE_KEYS = {
    intake: "ki-check:intake",
    roadmap: "ki-check:roadmap",
    trackedDocs: "ki-check:tracked-docs",
  };

  const DOC_TYPES = [
    { code: "ANTRAG_APPROBATION", label: "Antrag (application form)" },
    { code: "CV_SIGNED", label: "Signed CV (Lebenslauf)" },
    { code: "DIPLOMA", label: "Medical diploma" },
    { code: "CURRICULUM", label: "Curriculum / study plan" },
    {
      code: "ARBEITSZEUGNIS",
      label: "Employment certificate (Arbeitszeugnis)",
    },
    { code: "LICENSE", label: "Professional license (home country)" },
    { code: "PASSPORT", label: "Passport" },
    {
      code: "MELDEBESCHEINIGUNG",
      label: "Residence registration (Meldebescheinigung)",
    },
    { code: "BIRTH_CERT", label: "Birth certificate" },
    { code: "NAME_CHANGE", label: "Name change / marriage certificate" },
    { code: "EU_FUEHRUNGSZEUGNIS", label: "European Führungszeugnis" },
    { code: "HEIMAT_FUEHRUNGSZEUGNIS", label: "Home country Führungszeugnis" },
    { code: "GOOD_STANDING", label: "Certificate of Good Standing" },
    {
      code: "AERZTLICHE_BESCHEINIGUNG",
      label: "Medical fitness certificate (Ärztliche Bescheinigung)",
    },
    { code: "B2_CERT", label: "B2 German language certificate" },
    { code: "FSP_CERT", label: "Fachsprachprüfung (FSP) pass" },
    { code: "PROMOTIONSURKUNDE", label: "Promotionsurkunde (doctoral degree)" },
  ];

  // Minimal list of additional countries for the dropdown. Users can pick any
  // country -those without dedicated data fall back to a generic template
  // on the backend. Keep this list reasonable rather than 200 entries long.
  const EXTRA_COUNTRIES = [
    ["AL", "Albania"],
    ["DZ", "Algeria"],
    ["AR", "Argentina"],
    ["AM", "Armenia"],
    ["AU", "Australia"],
    ["AZ", "Azerbaijan"],
    ["BD", "Bangladesh"],
    ["BY", "Belarus"],
    ["BR", "Brazil"],
    ["CA", "Canada"],
    ["CN", "China"],
    ["CO", "Colombia"],
    ["HR", "Croatia"],
    ["CU", "Cuba"],
    ["CZ", "Czech Republic"],
    ["ET", "Ethiopia"],
    ["FR", "France"],
    ["GE", "Georgia"],
    ["DE", "Germany"],
    ["GR", "Greece"],
    ["HU", "Hungary"],
    ["ID", "Indonesia"],
    ["IQ", "Iraq"],
    ["IE", "Ireland"],
    ["IL", "Israel"],
    ["IT", "Italy"],
    ["JP", "Japan"],
    ["JO", "Jordan"],
    ["KZ", "Kazakhstan"],
    ["KE", "Kenya"],
    ["KR", "South Korea"],
    ["KW", "Kuwait"],
    ["LB", "Lebanon"],
    ["MY", "Malaysia"],
    ["MX", "Mexico"],
    ["MA", "Morocco"],
    ["NP", "Nepal"],
    ["NL", "Netherlands"],
    ["NG", "Nigeria"],
    ["PK", "Pakistan"],
    ["PS", "Palestine"],
    ["PH", "Philippines"],
    ["PL", "Poland"],
    ["PT", "Portugal"],
    ["RO", "Romania"],
    ["RU", "Russia"],
    ["SA", "Saudi Arabia"],
    ["SN", "Senegal"],
    ["ZA", "South Africa"],
    ["ES", "Spain"],
    ["LK", "Sri Lanka"],
    ["SD", "Sudan"],
    ["CH", "Switzerland"],
    ["TH", "Thailand"],
    ["TN", "Tunisia"],
    ["TR", "Turkey"],
    ["UA", "Ukraine"],
    ["AE", "UAE"],
    ["GB", "United Kingdom"],
    ["US", "United States"],
    ["UZ", "Uzbekistan"],
    ["VE", "Venezuela"],
    ["VN", "Vietnam"],
    ["YE", "Yemen"],
  ];

  const form = document.getElementById("roadmapForm");
  const countryInput = document.getElementById("countryInput");
  const bundeslandInput = document.getElementById("bundeslandInput");
  const germanLevelInput = document.getElementById("germanLevelInput");
  const isEuInput = document.getElementById("isEuInput");
  const isEuToggle = document.getElementById("isEuToggle");
  const isEuIcon = document.getElementById("isEuIcon");

  if (isEuToggle) {
    isEuToggle.addEventListener("click", () => {
      const checked = isEuToggle.getAttribute("aria-checked") === "true";
      const next = !checked;
      isEuToggle.setAttribute("aria-checked", String(next));
      isEuInput.checked = next;
      isEuIcon.textContent = next ? "check_box" : "check_box_outline_blank";
      isEuIcon.style.fontVariationSettings = next ? "'FILL' 1,'wght' 400" : "'FILL' 0,'wght' 400";
      isEuIcon.classList.toggle("text-primary", next);
      isEuIcon.classList.toggle("text-outline", !next);
    });
  }

  const submissionDateInput = document.getElementById("submissionDateInput");
  const languageInput = document.getElementById("languageInput");
  const alreadyHaveList = document.getElementById("alreadyHaveList");
  const generateButton = document.getElementById("generateButton");
  const formError = document.getElementById("formError");

  const formCard = document.getElementById("roadmapFormCard");
  const resultCard = document.getElementById("roadmapResultCard");
  const titleEl = document.getElementById("roadmapTitle");
  const subtitleEl = document.getElementById("roadmapSubtitle");
  const notesEl = document.getElementById("roadmapNotes");
  const summaryRow = document.getElementById("roadmapSummaryRow");
  const stepsEl = document.getElementById("roadmapSteps");
  const editButton = document.getElementById("editRoadmapButton");
  const exportButton = document.getElementById("exportPdfButton");
  const themeToggle = document.getElementById("themeToggle");

  init();

  function init() {
    hydrateCountryList();
    hydrateAlreadyHaveCheckboxes();
    hydrateThemeToggle();
    restoreIntake();
    form.addEventListener("submit", onSubmit);
    editButton.addEventListener("click", showForm);
    exportButton.addEventListener("click", () => window.print());

    // Restore whichever view the user was last on.
    const stored = readJSON(STORAGE_KEYS.roadmap);
    const lastView = sessionStorage.getItem("roadmap_view");
    if (stored && stored.steps && stored.steps.length && lastView !== "form") {
      renderRoadmap(stored);
    }
  }

  function hydrateCountryList() {
    // Keep the "detailed data" entries at the top (already in HTML), then
    // append the full country list alphabetically.
    const sorted = EXTRA_COUNTRIES.slice().sort((a, b) =>
      a[1].localeCompare(b[1]),
    );
    for (const [code, name] of sorted) {
      const opt = document.createElement("option");
      opt.value = code;
      opt.textContent = name;
      countryInput.appendChild(opt);
    }
  }

  function hydrateAlreadyHaveCheckboxes() {
    alreadyHaveList.innerHTML = "";
    for (const doc of DOC_TYPES) {
      const label = document.createElement("label");
      label.className = "already-have-item";
      const cb = document.createElement("input");
      cb.type = "checkbox";
      cb.value = doc.code;
      label.appendChild(cb);
      label.appendChild(document.createTextNode(" " + doc.label));
      alreadyHaveList.appendChild(label);
    }
  }

  function hydrateThemeToggle() {
    const saved =
      localStorage.getItem("ki-check-theme") ||
      localStorage.getItem("g2g-theme");
    if (saved) document.documentElement.setAttribute("data-theme", saved);
    if (!themeToggle) return;
    const icon =
      themeToggle.querySelector(".material-symbols-outlined") || themeToggle;
    icon.textContent = saved === "dark" ? "light_mode" : "dark_mode";
    themeToggle.addEventListener("click", () => {
      const current =
        document.documentElement.getAttribute("data-theme") || "light";
      const next = current === "dark" ? "light" : "dark";
      document.documentElement.setAttribute("data-theme", next);
      localStorage.setItem("ki-check-theme", next);
      localStorage.setItem("g2g-theme", next);
      icon.textContent = next === "dark" ? "light_mode" : "dark_mode";
    });
  }

  function restoreIntake() {
    const intake = readJSON(STORAGE_KEYS.intake);
    if (!intake) return;
    if (intake.country_of_training)
      countryInput.value = intake.country_of_training;
    if (intake.bundesland) bundeslandInput.value = intake.bundesland;
    if (intake.current_german_level)
      germanLevelInput.value = intake.current_german_level;
    if (intake.is_eu_citizen) {
      isEuInput.checked = true;
      if (isEuToggle) {
        isEuToggle.setAttribute("aria-checked", "true");
        isEuIcon.textContent = "check_box";
        isEuIcon.style.fontVariationSettings = "'FILL' 1,'wght' 400";
        isEuIcon.classList.replace("text-outline", "text-primary");
      }
    }
    if (intake.target_submission_date)
      submissionDateInput.value = intake.target_submission_date;
    if (intake.language) languageInput.value = intake.language;
    if (Array.isArray(intake.already_have)) {
      for (const cb of alreadyHaveList.querySelectorAll(
        "input[type=checkbox]",
      )) {
        cb.checked = intake.already_have.includes(cb.value);
      }
    }
  }

  function collectIntake() {
    const already = Array.from(
      alreadyHaveList.querySelectorAll("input[type=checkbox]"),
    )
      .filter((cb) => cb.checked)
      .map((cb) => cb.value);

    return {
      country_of_training: countryInput.value,
      bundesland: bundeslandInput.value || null,
      current_german_level: germanLevelInput.value,
      is_eu_citizen: isEuInput.checked,
      target_submission_date: submissionDateInput.value || null,
      language: languageInput.value,
      already_have: already,
    };
  }

  async function onSubmit(event) {
    event.preventDefault();
    formError.hidden = true;
    formError.textContent = "";
    generateButton.disabled = true;
    generateButton.textContent = "Generating…";

    const intake = collectIntake();
    try {
      const response = await fetch("/api/roadmap", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(intake),
      });
      if (!response.ok) {
        const text = await response.text();
        throw new Error(
          `Server responded ${response.status}: ${text || response.statusText}`,
        );
      }
      const roadmap = await response.json();
      writeJSON(STORAGE_KEYS.intake, intake);
      writeJSON(STORAGE_KEYS.roadmap, roadmap);
      renderRoadmap(roadmap);
    } catch (err) {
      formError.hidden = false;
      formError.textContent = err.message || "Failed to generate roadmap.";
    } finally {
      generateButton.disabled = false;
      generateButton.textContent = "Generate my roadmap";
    }
  }

  function showForm() {
    resultCard.hidden = true;
    formCard.hidden = false;
    sessionStorage.setItem("roadmap_view", "form");
    window.scrollTo({ top: 0, behavior: "smooth" });
  }

  function renderRoadmap(roadmap) {
    formCard.hidden = true;
    resultCard.hidden = false;
    sessionStorage.setItem("roadmap_view", "result");

    const countryDisplay = roadmap.country_name
      ? `${roadmap.country_name} (${roadmap.country_code})`
      : roadmap.country_code;
    titleEl.textContent = `${countryDisplay} → ${roadmap.bundesland_name}`;
    subtitleEl.textContent = [
      roadmap.authority,
      roadmap.target_submission_date
        ? `Submission target: ${roadmap.target_submission_date}`
        : null,
    ]
      .filter(Boolean)
      .join(" · ");

    notesEl.innerHTML = "";
    if (Array.isArray(roadmap.notes) && roadmap.notes.length) {
      for (const n of roadmap.notes) {
        const p = document.createElement("p");
        p.className = "roadmap-note";
        p.textContent = n;
        notesEl.appendChild(p);
      }
    }

    renderSummaryRow(roadmap);
    renderSteps(roadmap);

    window.scrollTo({ top: 0, behavior: "smooth" });
  }

  function renderSummaryRow(roadmap) {
    summaryRow.innerHTML = "";
    const items = [
      {
        label: "Estimated cost",
        value: `€${roadmap.total_cost_eur_min} - €${roadmap.total_cost_eur_max}`,
      },
      {
        label: "Processing time (after full submission)",
        value: `${roadmap.estimated_processing_months_min}-${roadmap.estimated_processing_months_max} months`,
      },
      {
        label: "Steps to complete",
        value: `${roadmap.steps.filter((s) => s.status === "todo").length} remaining`,
      },
      {
        label: "Legalization path",
        value: formatLegalization(roadmap.legalization_path),
      },
    ];
    for (const it of items) {
      const block = document.createElement("div");
      block.className = "summary-card";
      const label = document.createElement("p");
      label.className = "field-label";
      label.textContent = it.label;
      const val = document.createElement("p");
      val.className = "summary-value";
      val.textContent = it.value;
      block.appendChild(label);
      block.appendChild(val);
      summaryRow.appendChild(block);
    }
  }

  function formatLegalization(path) {
    switch (path) {
      case "none":
        return "None (EU automatic recognition)";
      case "apostille":
        return "Apostille (Hague Convention)";
      case "consular":
        return "Consular legalization";
      default:
        return path;
    }
  }

  function renderSteps(roadmap) {
    stepsEl.innerHTML = "";
    let number = 0;
    for (const step of roadmap.steps) {
      number += 1;
      const card = document.createElement("article");
      card.className = `step-card step-${step.status}`;
      if (step.is_time_limited) card.classList.add("step-time-limited");
      if (step.urgency_note) card.classList.add("step-urgent");

      const header = document.createElement("header");
      header.className = "step-header";

      const numberEl = document.createElement("span");
      numberEl.className = "step-number";
      numberEl.textContent = String(number);

      const titleGroup = document.createElement("div");
      titleGroup.className = "step-title-group";

      const title = document.createElement("h3");
      title.className = "step-title";
      title.textContent = step.title;
      titleGroup.appendChild(title);

      const statusBadge = document.createElement("span");
      statusBadge.className = `step-status-badge status-${step.status}`;
      statusBadge.textContent = step.status === "done" ? "✓ Done" : "To do";
      titleGroup.appendChild(statusBadge);

      if (step.is_time_limited) {
        const badge = document.createElement("span");
        badge.className = "step-time-badge";
        badge.textContent = `Time-limited · max ${step.max_age_days} days`;
        titleGroup.appendChild(badge);
      }

      header.appendChild(numberEl);
      header.appendChild(titleGroup);
      card.appendChild(header);

      const desc = document.createElement("p");
      desc.className = "step-description";
      desc.textContent = step.description || "";
      card.appendChild(desc);

      const meta = document.createElement("div");
      meta.className = "step-meta";
      meta.appendChild(
        metaItem(
          "Time",
          `${step.estimated_days_min}-${step.estimated_days_max} days`,
        ),
      );
      meta.appendChild(
        metaItem(
          "Cost",
          `€${step.estimated_cost_eur_min}-${step.estimated_cost_eur_max}`,
        ),
      );
      if (step.authority) {
        if (step.authority_url) {
          const link = document.createElement("a");
          link.href = step.authority_url;
          link.target = "_blank";
          link.rel = "noopener noreferrer";
          link.textContent = step.authority;
          meta.appendChild(metaItem("Authority", link));
        } else {
          meta.appendChild(metaItem("Authority", step.authority));
        }
      }
      card.appendChild(meta);

      if (step.optimal_order_date) {
        const order = document.createElement("p");
        order.className = "step-order-hint";
        const prefix = step.urgency_note ? "⚠ " : "📅 ";
        order.textContent = `${prefix}Order by ${step.optimal_order_date}${step.urgency_note ? " -" + step.urgency_note : ""}`;
        card.appendChild(order);
      }

      if (step.is_time_limited && step.status === "todo") {
        const trackBtn = document.createElement("button");
        trackBtn.type = "button";
        trackBtn.className = "step-track-button";
        trackBtn.textContent = "Track this in my radar";
        trackBtn.addEventListener("click", () => {
          trackStep(step);
          trackBtn.textContent = "✓ Tracked";
          trackBtn.disabled = true;
        });
        card.appendChild(trackBtn);
      }

      stepsEl.appendChild(card);
    }
  }

  function metaItem(label, value) {
    const item = document.createElement("div");
    item.className = "step-meta-item";
    const lbl = document.createElement("span");
    lbl.className = "step-meta-label";
    lbl.textContent = label;
    const val = document.createElement("span");
    val.className = "step-meta-value";
    if (value instanceof HTMLElement) val.appendChild(value);
    else val.textContent = String(value);
    item.appendChild(lbl);
    item.appendChild(val);
    return item;
  }

  function trackStep(step) {
    const tracked = readJSON(STORAGE_KEYS.trackedDocs) || [];
    tracked.push({
      source: "roadmap",
      doc_class: step.doc_class,
      title: step.title,
      authority: step.authority || null,
      authority_url: step.authority_url || null,
      max_age_days: step.max_age_days || null,
      optimal_order_date: step.optimal_order_date || null,
      issue_date: null, // user will fill in when they receive it
      added_at: new Date().toISOString(),
    });
    writeJSON(STORAGE_KEYS.trackedDocs, tracked);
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
      /* storage full or disabled -silently ignore */
    }
  }
})();
