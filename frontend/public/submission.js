// Submission kit page logic.
//
// 1. Auto-loads applicant data from localStorage (intake, uploads).
// 2. Builds the three-part kit (Antrag PDF / Anschreiben draft / checklist).
// 3. Wires up the review checklist: user must tick every item before the
//    Anschreiben download button becomes enabled.
// 4. Downloads go through the browser's print dialog (Anschreiben, checklist)
//    or as a binary attachment from the backend (Antrag PDF).
//
// No AI generation happens on this page. The Anschreiben is pure template.

(function () {
  "use strict";

  const STORAGE_KEYS = {
    intake: "ki-check:intake",
    uploads: "ki-check:uploaded-docs",
    applicant: "ki-check:submission-applicant", // persists form edits
  };

  // DOM refs ----------------------------------------------------------------
  const form = document.getElementById("submissionForm");
  const themeToggle = document.getElementById("themeToggle");

  const fields = {
    firstNames: document.getElementById("firstNames"),
    lastName: document.getElementById("lastName"),
    birthName: document.getElementById("birthName"),
    nameSuffix: document.getElementById("nameSuffix"),
    gender: document.getElementById("gender"),
    dateOfBirth: document.getElementById("dateOfBirth"),
    placeOfBirth: document.getElementById("placeOfBirth"),
    nationality: document.getElementById("nationality"),
    street: document.getElementById("street"),
    postalCode: document.getElementById("postalCode"),
    city: document.getElementById("city"),
    phone: document.getElementById("phone"),
    email: document.getElementById("email"),
    countryOfTraining: document.getElementById("countryOfTraining"),
    bundesland: document.getElementById("bundesland"),
    isEuCitizen: document.getElementById("isEuCitizen"),
    aktenzeichen: document.getElementById("aktenzeichen"),
    applicationDate: document.getElementById("applicationDate"),
    language: document.getElementById("language"),
    enclosures: document.getElementById("enclosures"),
  };

  const formCard = document.getElementById("submissionFormCard");
  const resultSection = document.getElementById("submissionResult");
  const errorEl = document.getElementById("submissionError");

  const antragAvailabilityEl = document.getElementById("antragAvailability");
  const antragPreviewEl = document.getElementById("antragPreview");
  const antragNoteEl = document.getElementById("antragNote");
  const downloadAntragBtn = document.getElementById("downloadAntragButton");

  const anschreibenWarnings = document.getElementById("anschreibenWarnings");
  const anschreibenEditor = document.getElementById("anschreibenEditor");
  const anschreibenPreview = document.getElementById("anschreibenPreview");
  const anschreibenDisclaimer = document.getElementById("anschreibenDisclaimer");
  const reviewChecklist = document.getElementById("reviewChecklist");
  const downloadAnschreibenBtn = document.getElementById("downloadAnschreibenButton");
  const refreshPreviewBtn = document.getElementById("refreshPreviewButton");
  const copyPlaintextBtn = document.getElementById("copyPlaintextButton");
  const editFormBtn = document.getElementById("editFormButton");

  const checklistWarnings = document.getElementById("checklistWarnings");
  const checklistPreview = document.getElementById("checklistPreview");
  const downloadChecklistBtn = document.getElementById("downloadChecklistButton");

  // State -------------------------------------------------------------------
  const state = {
    lastAnschreiben: null, // { html, plain_text, warnings, ... }
    lastChecklist: null,   // { html, warnings, ... }
    lastApplicant: null,
    antragAvailable: false,
    reviewAcked: new Set(), // keys of ticked checklist items
  };

  // Init --------------------------------------------------------------------
  init();

  function init() {
    hydrateTheme();
    hydrateFromLocalStorage();

    form.addEventListener("submit", onSubmit);
    editFormBtn.addEventListener("click", () => {
      resultSection.hidden = true;
      formCard.hidden = false;
      window.scrollTo({ top: 0, behavior: "smooth" });
    });
    refreshPreviewBtn.addEventListener("click", refreshAnschreibenPreview);
    copyPlaintextBtn.addEventListener("click", copyPlaintext);
    downloadAntragBtn.addEventListener("click", downloadAntrag);
    downloadAnschreibenBtn.addEventListener("click", downloadAnschreiben);
    downloadChecklistBtn.addEventListener("click", downloadChecklist);

    fields.bundesland.addEventListener("change", probeAntragAvailability);
    // Save form state on any edit so a refresh doesn't lose data.
    form.addEventListener("input", persistFormState);
  }

  function hydrateTheme() {
    const saved =
      localStorage.getItem("ki-check-theme") ||
      localStorage.getItem("g2g-theme");
    if (saved) document.documentElement.setAttribute("data-theme", saved);
    if (!themeToggle) return;
    const icon =
      themeToggle.querySelector(".material-symbols-outlined") || themeToggle;
    icon.textContent = saved === "dark" ? "light_mode" : "dark_mode";
    themeToggle.addEventListener("click", () => {
      const current = document.documentElement.getAttribute("data-theme") || "light";
      const next = current === "dark" ? "light" : "dark";
      document.documentElement.setAttribute("data-theme", next);
      localStorage.setItem("ki-check-theme", next);
      localStorage.setItem("g2g-theme", next);
      icon.textContent = next === "dark" ? "light_mode" : "dark_mode";
    });
  }

  function hydrateFromLocalStorage() {
    // Priority 1: previously-saved submission data (user was editing this form before)
    const saved = readJSON(STORAGE_KEYS.applicant);
    // Priority 2: intake from the roadmap wizard
    const intake = readJSON(STORAGE_KEYS.intake);
    // Priority 3: any name / DOB we extracted from uploaded documents
    const uploads = readJSON(STORAGE_KEYS.uploads) || [];

    if (saved) {
      for (const [key, val] of Object.entries(saved)) {
        if (fields[key]) applyFieldValue(fields[key], val);
      }
    }
    if (intake) {
      if (intake.country_of_training && !fields.countryOfTraining.value) {
        fields.countryOfTraining.value = intake.country_of_training;
      }
      if (intake.bundesland && !fields.bundesland.value) {
        fields.bundesland.value = intake.bundesland;
      }
      if (intake.language && !saved) {
        fields.language.value = intake.language;
      }
      if (typeof intake.is_eu_citizen === "boolean" && !saved) {
        fields.isEuCitizen.checked = intake.is_eu_citizen;
      }
    }

    // Best effort from the most recent upload metadata
    for (const u of uploads) {
      if (!u || !u.doc_class) continue;
      // Very rough: grab first+last names if an uploaded passport reveals them.
      // We don't have structured metadata here, so just seed the default enclosures.
    }

    // Build default enclosures list from uploaded docs
    if (!fields.enclosures.value && uploads.length) {
      const labels = uploads.map((u) => `${docLabel(u.doc_class)} (uploaded)`);
      fields.enclosures.value = labels.join("\n");
    }

    // Default application date
    if (!fields.applicationDate.value) {
      fields.applicationDate.valueAsDate = new Date();
    }
  }

  function applyFieldValue(el, val) {
    if (el.type === "checkbox") el.checked = !!val;
    else el.value = val == null ? "" : String(val);
  }

  function docLabel(code) {
    const labels = {
      ANTRAG_APPROBATION: "Approbation application form",
      CV_SIGNED: "Signed CV",
      DIPLOMA: "Diploma",
      CURRICULUM: "Curriculum",
      ARBEITSZEUGNIS: "Work certificate",
      LICENSE: "Professional license",
      PASSPORT: "Passport",
      MELDEBESCHEINIGUNG: "Residence registration",
      BIRTH_CERT: "Birth certificate",
      NAME_CHANGE: "Name change / marriage certificate",
      EU_FUEHRUNGSZEUGNIS: "EU criminal record certificate",
      HEIMAT_FUEHRUNGSZEUGNIS: "Home-country criminal record certificate",
      GOOD_STANDING: "Certificate of Good Standing",
      AERZTLICHE_BESCHEINIGUNG: "Medical certificate",
      B2_CERT: "B2 language certificate",
      FSP_CERT: "Medical language exam (FSP)",
      PROMOTIONSURKUNDE: "Doctoral certificate",
    };
    return labels[code] || code;
  }

  // Form submission ---------------------------------------------------------
  async function onSubmit(event) {
    event.preventDefault();
    errorEl.hidden = true;
    errorEl.textContent = "";

    const applicant = collectApplicant();
    state.lastApplicant = applicant;
    const language = fields.language.value;
    const enclosures = (fields.enclosures.value || "")
      .split(/\r?\n/)
      .map((s) => s.trim())
      .filter(Boolean);

    try {
      // Run the three requests in parallel. None blocks the others.
      const [anschreiben, checklist] = await Promise.all([
        postJson("/api/submission/anschreiben", {
          applicant,
          language,
          enclosures,
        }),
        postJson("/api/submission/checklist", {
          applicant,
          language,
          uploaded_docs: (readJSON(STORAGE_KEYS.uploads) || [])
            .map((u) => u.doc_class)
            .filter(Boolean),
        }),
      ]);

      state.lastAnschreiben = anschreiben;
      state.lastChecklist = checklist;

      renderAnschreiben(anschreiben);
      renderChecklist(checklist);
      await renderAntragAvailability(applicant);

      formCard.hidden = true;
      resultSection.hidden = false;
      window.scrollTo({ top: 0, behavior: "smooth" });
    } catch (err) {
      errorEl.hidden = false;
      errorEl.textContent = err.message || "Failed to generate kit.";
    }
  }

  function collectApplicant() {
    const data = {
      first_names: fields.firstNames.value.trim(),
      last_name: fields.lastName.value.trim(),
      birth_name: fields.birthName.value.trim() || null,
      name_suffix: fields.nameSuffix.value.trim() || null,
      gender: fields.gender.value,
      date_of_birth: fields.dateOfBirth.value,
      place_of_birth: fields.placeOfBirth.value.trim(),
      nationality: fields.nationality.value.trim(),
      street: fields.street.value.trim(),
      address_suffix: "",
      postal_code: fields.postalCode.value.trim(),
      city: fields.city.value.trim(),
      phone: fields.phone.value.trim(),
      email: fields.email.value.trim(),
      country_of_training: fields.countryOfTraining.value.trim().toUpperCase(),
      bundesland: fields.bundesland.value,
      is_eu_citizen: fields.isEuCitizen.checked,
      aktenzeichen: fields.aktenzeichen.value.trim() || null,
      application_date: fields.applicationDate.value || null,
    };
    return data;
  }

  function persistFormState() {
    const snapshot = {};
    for (const [key, el] of Object.entries(fields)) {
      snapshot[key] = el.type === "checkbox" ? el.checked : el.value;
    }
    writeJSON(STORAGE_KEYS.applicant, snapshot);
  }

  // Anschreiben rendering ---------------------------------------------------
  function renderAnschreiben(data) {
    anschreibenEditor.value = data.plain_text || "";
    anschreibenPreview.innerHTML = data.html || "";
    renderWarnings(anschreibenWarnings, data.warnings || []);
    renderDisclaimer(data.disclaimer || "");
    renderReviewChecklist(data.review_checklist || [], data.language);
    updateDownloadButton();
  }

  function refreshAnschreibenPreview() {
    // The editor is the source of truth after the user edits. Convert the
    // plaintext into paragraphs and render into the preview pane.
    const text = anschreibenEditor.value;
    const paragraphs = text.split(/\n\s*\n/).filter((p) => p.trim());
    const html = paragraphs
      .map((p) => `<p class="anschreiben-para">${escapeHtml(p).replace(/\n/g, "<br/>")}</p>`)
      .join("");
    anschreibenPreview.innerHTML = `<div class="anschreiben">${html}</div>`;
  }

  function renderDisclaimer(text) {
    if (!text.trim()) {
      anschreibenDisclaimer.textContent = "";
      return;
    }
    anschreibenDisclaimer.innerHTML = `
      <div class="disclaimer-block">
        <strong>⚠ Important notice:</strong>
        <p>${escapeHtml(text)}</p>
      </div>
    `;
  }

  function renderReviewChecklist(items, language) {
    reviewChecklist.innerHTML = "";
    state.reviewAcked = new Set();
    for (const it of items) {
      const li = document.createElement("li");
      li.className = "review-item";
      const id = `review-${it.key}`;
      const label = (language === "de" ? it.de : it.en) || it.de;
      li.innerHTML = `
        <input type="checkbox" id="${id}" data-key="${it.key}" />
        <label for="${id}">${escapeHtml(label || it.key)}</label>
      `;
      const cb = li.querySelector("input");
      cb.addEventListener("change", () => {
        if (cb.checked) state.reviewAcked.add(it.key);
        else state.reviewAcked.delete(it.key);
        updateDownloadButton();
      });
      reviewChecklist.appendChild(li);
    }
  }

  function updateDownloadButton() {
    const total = reviewChecklist.querySelectorAll("input[type=checkbox]").length;
    const allChecked = total > 0 && state.reviewAcked.size === total;
    downloadAnschreibenBtn.disabled = !allChecked;
    downloadAnschreibenBtn.title = allChecked
      ? ""
      : "Please tick every item in the review checklist before downloading.";
  }

  function renderWarnings(container, warnings) {
    if (!warnings || !warnings.length) {
      container.innerHTML = "";
      return;
    }
    container.innerHTML = warnings
      .map((w) => `<div class="warning-item">⚠ ${escapeHtml(w)}</div>`)
      .join("");
  }

  function copyPlaintext() {
    const text = anschreibenEditor.value;
    navigator.clipboard
      .writeText(text)
      .then(() => {
        copyPlaintextBtn.textContent = "✓ Copied";
        setTimeout(() => {
          copyPlaintextBtn.textContent = "Copy plain text";
        }, 1800);
      })
      .catch(() => {
        alert("Copy failed - please select the text and copy manually.");
      });
  }

  function downloadAnschreiben() {
    // Open a print-friendly window with the rendered Anschreiben, trigger print.
    const plain = anschreibenEditor.value;
    const paragraphs = plain.split(/\n\s*\n/).filter((p) => p.trim());
    const body = paragraphs
      .map((p) => `<p>${escapeHtml(p).replace(/\n/g, "<br/>")}</p>`)
      .join("");

    const win = window.open("", "_blank", "width=800,height=1000");
    if (!win) {
      alert("Popup blocked. Please allow popups for this site to download.");
      return;
    }
    win.document.write(`
      <!doctype html>
      <html><head><meta charset="utf-8" />
      <title>Cover Letter</title>
      <style>
        body { font-family: Georgia, 'Times New Roman', serif; margin: 2.5cm 2cm; max-width: 720px; }
        p { line-height: 1.55; margin: 0 0 14px; }
        .footer { margin-top: 40px; font-size: 11px; color: #666; }
      </style>
      </head><body>
      ${body}
      <div class="footer">
        ${escapeHtml("Draft created with KI-Check - please review before mailing.")}
      </div>
      <script>window.onload = () => setTimeout(() => window.print(), 200);</script>
      </body></html>
    `);
    win.document.close();
  }

  // Checklist rendering -----------------------------------------------------
  function renderChecklist(data) {
    checklistPreview.innerHTML = data.html || "";
    renderWarnings(checklistWarnings, data.warnings || []);
  }

  function downloadChecklist() {
    const html = state.lastChecklist?.html || "";
    const win = window.open("", "_blank", "width=800,height=1000");
    if (!win) {
      alert("Popup blocked. Please allow popups for this site to download.");
      return;
    }
    win.document.write(`
      <!doctype html>
      <html><head><meta charset="utf-8" />
      <title>Checklist</title>
      <style>
        body { font-family: Arial, Helvetica, sans-serif; margin: 2.5cm 2cm; max-width: 720px; }
        h1 { font-size: 22px; margin-bottom: 4px; }
        h4, p { margin: 12px 0 6px; }
        ol { padding-left: 24px; }
        li { margin: 8px 0; }
        .checklist-box { font-size: 16px; margin-right: 6px; }
        .checklist-tag { display: inline-block; padding: 2px 6px; font-size: 10px; border-radius: 10px; background: #eee; margin-left: 6px; }
        .checklist-tag.uploaded { background: #d1fae5; color: #065f46; }
        .checklist-tag.nachreichbar { background: #fef3c7; color: #92400e; }
      </style>
      </head><body>
      ${html}
      <script>window.onload = () => setTimeout(() => window.print(), 200);</script>
      </body></html>
    `);
    win.document.close();
  }

  // Antrag PDF handling -----------------------------------------------------
  async function probeAntragAvailability() {
    const bl = fields.bundesland.value;
    if (!bl) return;
    try {
      const resp = await fetch(`/api/submission/antrag/available?bundesland=${encodeURIComponent(bl)}`);
      const info = await resp.json();
      renderAntragAvailabilityInline(info);
    } catch (err) {
      // Non-fatal.
    }
  }

  function renderAntragAvailabilityInline(info) {
    if (info.form_available) {
      antragAvailabilityEl.innerHTML = `
        <div class="availability-ok">✓ A fillable ${info.bundesland} application PDF is available (${info.field_count} fields). It will be pre-filled with the data above.</div>
      `;
    } else {
      const url = info.fallback_url
        ? ` <a href="${info.fallback_url}" target="_blank" rel="noopener noreferrer">Official blank form ↗</a>`
        : "";
      antragAvailabilityEl.innerHTML = `
        <div class="availability-missing">We don't have a fillable PDF for ${info.bundesland}. ${escapeHtml(info.reason || "")}${url}</div>
      `;
    }
  }

  async function renderAntragAvailability(applicant) {
    try {
      const avail = await fetch(
        `/api/submission/antrag/available?bundesland=${encodeURIComponent(applicant.bundesland)}`
      ).then((r) => r.json());
      renderAntragAvailabilityInline(avail);
      state.antragAvailable = !!avail.form_available;

      if (avail.form_available) {
        const preview = await postJson("/api/submission/antrag/preview", {
          applicant,
          language: fields.language.value,
        });
        renderAntragPreview(preview);
        downloadAntragBtn.disabled = false;
        antragNoteEl.textContent = `We'll fill ${Object.keys(preview.values || {}).length} fields from your data. Everything else stays blank for you to complete by hand.`;
      } else {
        antragPreviewEl.innerHTML = "";
        downloadAntragBtn.disabled = true;
        antragNoteEl.textContent = "";
      }
    } catch (err) {
      antragAvailabilityEl.innerHTML = `<div class="availability-missing">Could not check availability: ${escapeHtml(err.message || "")}</div>`;
    }
  }

  function renderAntragPreview(preview) {
    const rows = Object.entries(preview.values || {})
      .map(
        ([k, v]) =>
          `<tr><td>${escapeHtml(k)}</td><td>${escapeHtml(v)}</td></tr>`
      )
      .join("");
    antragPreviewEl.innerHTML = `
      <p class="field-hint">Fields that will be written to the PDF:</p>
      <table class="antrag-preview-table">
        <thead><tr><th>Field name (in PDF)</th><th>Value</th></tr></thead>
        <tbody>${rows}</tbody>
      </table>
    `;
  }

  async function downloadAntrag() {
    const applicant = state.lastApplicant;
    if (!applicant || !state.antragAvailable) return;

    downloadAntragBtn.disabled = true;
      downloadAntragBtn.textContent = "Preparing...";
    try {
      const resp = await fetch("/api/submission/antrag", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ applicant, language: fields.language.value }),
      });
      if (!resp.ok) {
        const msg = await resp.text();
        throw new Error(`Server returned ${resp.status}: ${msg || resp.statusText}`);
      }
      const blob = await resp.blob();
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `antrag_${applicant.bundesland.toLowerCase()}_${applicant.last_name || "filled"}.pdf`;
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
      URL.revokeObjectURL(url);
    } catch (err) {
      alert("Download failed: " + (err.message || ""));
    } finally {
      downloadAntragBtn.disabled = false;
      downloadAntragBtn.textContent = "Download filled application PDF";
    }
  }

  // Utilities ---------------------------------------------------------------
  async function postJson(url, body) {
    const resp = await fetch(url, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
    if (!resp.ok) {
      const txt = await resp.text();
      throw new Error(`${resp.status}: ${txt || resp.statusText}`);
    }
    return resp.json();
  }

  function escapeHtml(s) {
    const div = document.createElement("div");
    div.textContent = s == null ? "" : String(s);
    return div.innerHTML;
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
      /* storage quota / private mode - ignore */
    }
  }
})();
