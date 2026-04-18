const categorySelect = document.getElementById("categorySelect");
const documentInput = document.getElementById("documentInput");
const fileTypeWarning = document.getElementById("fileTypeWarning");
const uploadForm = document.getElementById("uploadForm");
const uploadButton = document.getElementById("uploadButton");
const uploadStatusBox = document.getElementById("uploadStatusBox");
const uploadStatusLabel = document.getElementById("uploadStatusLabel");
const uploadStatus = document.getElementById("uploadStatus");
const uploadLoadingRow = document.getElementById("uploadLoadingRow");
const thinkingText = document.getElementById("thinking-text");
const uploadElapsedSeconds = document.getElementById("uploadElapsedSeconds");
const reviewActions = document.getElementById("reviewActions");
const reuploadButton = document.getElementById("reuploadButton");
const continueButton = document.getElementById("continueButton");
const saveDatabaseButton = document.getElementById("saveDatabaseButton");
const assessmentSelect = document.getElementById("assessmentSelect");
const attemptsWrap = document.getElementById("attemptsWrap");
const themeToggle = document.getElementById("themeToggle");
const prefersReducedMotionQuery = window.matchMedia(
  "(prefers-reduced-motion: reduce)",
);

/* ── Custom dropdown wiring ─────────────────────────────── */
const categoryDropdown = document.getElementById("categoryDropdown");
const categoryTrigger = document.getElementById("categoryTrigger");
const categoryTriggerLabel = document.getElementById("categoryTriggerLabel");
const categoryListbox = document.getElementById("categoryListbox");

function openCategoryDropdown() {
  categoryDropdown.classList.add("cs-open");
  categoryTrigger.setAttribute("aria-expanded", "true");
  categoryListbox.hidden = false;
}
function closeCategoryDropdown() {
  categoryDropdown.classList.remove("cs-open");
  categoryTrigger.setAttribute("aria-expanded", "false");
  categoryListbox.hidden = true;
}
categoryTrigger.addEventListener("click", () => {
  categoryDropdown.classList.contains("cs-open") ? closeCategoryDropdown() : openCategoryDropdown();
});
document.addEventListener("mousedown", (e) => {
  if (!categoryDropdown.contains(e.target)) closeCategoryDropdown();
});

/* ── Drop zone wiring ───────────────────────────────────── */
const dropzone = document.getElementById("documentInputDropzone");
const dropzoneLabel = document.getElementById("documentInputDropzoneLabel");
const dropzoneHint = document.getElementById("dropzoneHint");
const dropzoneIcon = document.getElementById("dropzoneIcon");

function setDropzoneFile(file) {
  if (!file) {
    dropzone.classList.remove("drop-zone-filled");
    dropzoneIcon.textContent = "upload_file";
    dropzoneLabel.textContent = "Click to browse or drag a file here";
    dropzoneHint.textContent = "PDF, PNG, JPG · up to 15MB";
    return;
  }
  dropzone.classList.add("drop-zone-filled");
  dropzoneIcon.textContent = "check_circle";
  dropzoneLabel.textContent = file.name;
  dropzoneHint.textContent = "Click to change file";
}

dropzone.addEventListener("click", () => documentInput.click());
dropzone.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") documentInput.click(); });
dropzone.addEventListener("dragover", (e) => { e.preventDefault(); dropzone.classList.add("drop-zone-over"); });
dropzone.addEventListener("dragleave", () => dropzone.classList.remove("drop-zone-over"));
dropzone.addEventListener("drop", (e) => {
  e.preventDefault();
  dropzone.classList.remove("drop-zone-over");
  const file = e.dataTransfer.files[0];
  if (!file) return;
  const dt = new DataTransfer();
  dt.items.add(file);
  documentInput.files = dt.files;
  documentInput.dispatchEvent(new Event("change"));
});
const workflowCard = document.querySelector(".workflow-card");
const activeDocumentSummary = document.getElementById("activeDocumentSummary");
const activeDocumentName = document.getElementById("activeDocumentName");
const activeDocumentMeta = document.getElementById("activeDocumentMeta");

const filePathHeading = document.getElementById("filePath");
const summaryText = document.getElementById("summaryText");
const scoreValue = document.getElementById("scoreValue");
const scoreValueText = scoreValue
  ? scoreValue.querySelector(".score-ring-value")
  : null;
const panelsGrid = document.getElementById("panelsGrid");
const issuesTitle = document.getElementById("issuesTitle");
const rulesTitle = document.getElementById("rulesTitle");
const metadataTitle = document.getElementById("metadataTitle");
const formalTitle = document.getElementById("formalTitle");
const tipsTitle = document.getElementById("tipsTitle");
const cardIssues = document.getElementById("cardIssues");
const cardRules = document.getElementById("cardRules");
const cardMetadata = document.getElementById("cardMetadata");
const cardFormal = document.getElementById("cardFormal");
const cardTips = document.getElementById("cardTips");
const overview = document.getElementById("overview");
const metadata = document.getElementById("metadata");
const formalFlags = document.getElementById("formalFlags");
const ruleCompliance = document.getElementById("ruleCompliance");
const issues = document.getElementById("issues");
const tips = document.getElementById("tips");
const rawJson = document.getElementById("rawJson");
const rawJsonPanel = document.querySelector(".raw-json-panel");

const state = {
  uploadedByDocumentKey: new Map(),
  currentDocumentKey: null,
  currentAssessmentId: null,
  categories: [],
  uploadStartedAt: null,
  uploadElapsedTimerId: null,
  thinkingIntervalId: null,
};
let scoreAnimationFrameId = null;

const THINKING_STEPS = [
  "Sending document to OCR pipeline...",
  "Extracting raw text from scanned pages...",
  "Identifying document structure and fields...",
  "Parsing applicant and institution metadata...",
  "Cross-referencing against compliance rules...",
  "Evaluating formal requirements (signatures, dates)...",
  "Flagging missing or inconsistent fields...",
  "Scoring document against category rubric...",
  "Generating review summary and recommendations...",
  "Finalizing assessment report...",
];

function stopThinkingCycle() {
  if (state.thinkingIntervalId) {
    clearInterval(state.thinkingIntervalId);
    state.thinkingIntervalId = null;
  }
  if (thinkingText) {
    thinkingText.classList.remove("exit", "enter");
    thinkingText.textContent = "";
  }
}

function startThinkingCycle() {
  stopThinkingCycle();
  if (!thinkingText) {
    return;
  }

  const steps = THINKING_STEPS;
  let stepIndex = 0;
  thinkingText.classList.remove("exit", "enter");
  thinkingText.textContent = steps[0];
  stepIndex = 1;

  function scrollStep() {
    thinkingText.classList.remove("enter");
    thinkingText.classList.add("exit");

    function onAnimationEnd() {
      thinkingText.removeEventListener("animationend", onAnimationEnd);
      thinkingText.classList.remove("exit");
      thinkingText.textContent = steps[stepIndex];
      stepIndex = (stepIndex + 1) % steps.length;
      thinkingText.classList.add("enter");
    }

    thinkingText.addEventListener("animationend", onAnimationEnd, {
      once: true,
    });
  }

  state.thinkingIntervalId = setInterval(scrollStep, 2400);
}

const THEME_STORAGE_KEY = "ki-check-theme";
const LEGACY_THEME_STORAGE_KEY = "g2g-theme";

const FILE_TYPE_WARNING_TEXT =
  "File type not supported. Please upload a PDF or an image (JPG, PNG, or JPEG).";

function clearFileTypeWarning() {
  if (!fileTypeWarning) {
    return;
  }
  fileTypeWarning.textContent = "";
  fileTypeWarning.hidden = true;
}

function showFileTypeWarning() {
  if (!fileTypeWarning) {
    return;
  }
  fileTypeWarning.textContent = FILE_TYPE_WARNING_TEXT;
  fileTypeWarning.hidden = false;
}

function isAllowedUploadFile(file) {
  if (!file || !file.name) {
    return false;
  }

  const extension = file.name.includes(".")
    ? file.name.slice(file.name.lastIndexOf(".")).toLowerCase()
    : "";
  const allowedExtensions = [".pdf", ".png", ".jpg", ".jpeg"];
  if (allowedExtensions.includes(extension)) {
    return true;
  }

  const mime = (file.type || "").toLowerCase();
  const allowedMimeTypes = [
    "application/pdf",
    "image/png",
    "image/jpeg",
    "image/jpg",
  ];
  if (mime && allowedMimeTypes.includes(mime)) {
    return true;
  }

  return false;
}

function normalizeDisplayText(value) {
  return String(value ?? "").replace(/[\u2013\u2014-]/g, "-");
}

function applyTheme(theme) {
  const nextTheme = theme === "dark" ? "dark" : "light";
  document.documentElement.setAttribute("data-theme", nextTheme);

  if (themeToggle) {
    const icon =
      themeToggle.querySelector(".material-symbols-outlined") || themeToggle;
    icon.textContent = nextTheme === "dark" ? "light_mode" : "dark_mode";
  }
}

function initializeTheme() {
  const savedTheme =
    localStorage.getItem(THEME_STORAGE_KEY) ||
    localStorage.getItem(LEGACY_THEME_STORAGE_KEY);
  applyTheme(savedTheme || "light");

  if (themeToggle) {
    themeToggle.addEventListener("click", () => {
      const currentTheme =
        document.documentElement.getAttribute("data-theme") || "light";
      const nextTheme = currentTheme === "dark" ? "light" : "dark";
      applyTheme(nextTheme);
      localStorage.setItem(THEME_STORAGE_KEY, nextTheme);
      localStorage.setItem(LEGACY_THEME_STORAGE_KEY, nextTheme);
    });
  }
}

function setScoreValue(value) {
  if (scoreValueText) {
    scoreValueText.textContent = value;
    return;
  }
  scoreValue.textContent = value;
}

function animateScoreRing(targetScore) {
  if (!scoreValue) {
    return;
  }
  const safeTarget = Math.max(0, Math.min(100, Number(targetScore) || 0));
  if (prefersReducedMotionQuery.matches) {
    scoreValue.style.setProperty("--score-value", String(safeTarget));
    scoreValue.dataset.displayScore = String(safeTarget);
    setScoreValue(String(safeTarget));
    return;
  }

  const startScore = Number(scoreValue.dataset.displayScore || 0);
  const start = Number.isFinite(startScore) ? startScore : 0;
  const startTime = performance.now();
  const duration = 1100;

  if (scoreAnimationFrameId) {
    cancelAnimationFrame(scoreAnimationFrameId);
  }

  const step = (now) => {
    const progress = Math.min(1, (now - startTime) / duration);
    const eased = 1 - Math.pow(1 - progress, 3);
    const next = Math.round(start + (safeTarget - start) * eased);

    scoreValue.style.setProperty("--score-value", String(next));
    scoreValue.dataset.displayScore = String(next);
    setScoreValue(String(next));

    if (progress < 1) {
      scoreAnimationFrameId = requestAnimationFrame(step);
      return;
    }
    scoreAnimationFrameId = null;
  };

  scoreAnimationFrameId = requestAnimationFrame(step);
}

function animateDashboardEntrance() {
  if (prefersReducedMotionQuery.matches) {
    return;
  }

  const groups = [
    { selector: ".summary-card", baseDelay: 40, step: 70, distance: 10 },
    { selector: ".panel", baseDelay: 90, step: 90, distance: 12 },
    { selector: ".metadata-row, .formal-flag-row, .list-item", baseDelay: 140, step: 45, distance: 8 },
  ];

  groups.forEach(({ selector, baseDelay, step, distance }) => {
    const nodes = Array.from(document.querySelectorAll(selector));
    nodes.forEach((node, index) => {
      node.animate(
        [
          {
            opacity: 0,
            transform: `translate3d(0, ${distance}px, 0) scale(0.995)`,
            filter: "blur(1.8px)",
          },
          {
            opacity: 1,
            transform: "translate3d(0, 0, 0) scale(1)",
            filter: "blur(0)",
          },
        ],
        {
          duration: 540,
          delay: baseDelay + index * step,
          easing: "cubic-bezier(0.22, 1, 0.36, 1)",
          fill: "both",
        },
      );
    });
  });
}

const TEMPLATE_BY_FOLDER = {
  default: {
    gridClass: "template-default",
    metadataKeys: [
      "full_name",
      "date_of_birth",
      "issuing_authority",
      "issue_date",
      "document_number",
      "country_of_issue",
      "language",
    ],
    formalKeys: [
      "has_signature",
      "has_date",
      "has_apostille",
      "is_certified_copy",
      "is_original",
      "has_official_stamp",
      "age_days",
      "is_valid_not_expired",
    ],
    titles: null,
  },
  "01_Antrag_Approbation": {
    gridClass: "template-01_Antrag_Approbation",
    metadataKeys: [
      "full_name",
      "date_of_birth",
      "issuing_authority",
      "issue_date",
      "language",
    ],
    formalKeys: [
      "has_signature",
      "has_date",
      "has_apostille",
      "is_original",
      "has_official_stamp",
    ],
    titles: { issues: "Missing requirements", rules: "Approbation checks" },
  },
  "02_Nachweis_Zustaendigkeit": {
    gridClass: "template-02_Nachweis_Zustaendigkeit",
    metadataKeys: [
      "full_name",
      "date_of_birth",
      "issuing_authority",
      "issue_date",
      "document_number",
      "country_of_issue",
      "language",
    ],
    formalKeys: [
      "has_signature",
      "has_date",
      "has_official_stamp",
      "is_original",
      "is_certified_copy",
      "has_apostille",
    ],
    titles: { rules: "Background check" },
  },
  "03_Lebenslauf": {
    gridClass: "template-03_Lebenslauf",
    metadataKeys: [
      "full_name",
      "date_of_birth",
      "country_of_issue",
      "language",
    ],
    formalKeys: ["has_signature", "has_date", "is_original"],
    titles: { issues: "Chronology issues", rules: "Document requirements" },
  },
  "04_Ausbildungsnachweis_Diploma": {
    gridClass: "template-04_Ausbildungsnachweis_Diploma",
    metadataKeys: ["issuing_authority", "country_of_issue", "language"],
    formalKeys: [
      "has_signature",
      "has_date",
      "has_official_stamp",
      "is_original",
    ],
    titles: { rules: "Required legalization" },
  },
  "05_Studienplan_Curriculum": {
    gridClass: "template-05_Studienplan_Curriculum",
    metadataKeys: ["issuing_authority", "country_of_issue", "language"],
    formalKeys: [
      "has_signature",
      "has_date",
      "has_official_stamp",
      "is_original",
    ],
    titles: { rules: "Required legalization" },
  },
  "06_Arbeitszeugnis": {
    gridClass: "template-06_Arbeitszeugnis",
    metadataKeys: [
      "full_name",
      "issue_date",
      "document_number",
      "issuing_authority",
      "country_of_issue",
      "language",
    ],
    formalKeys: [
      "has_signature",
      "has_date",
      "is_original",
      "has_official_stamp",
      "is_certified_copy",
    ],
    titles: { rules: "Copy & legalization rules" },
  },
  "07_Berufslizenz_Heimatland": {
    gridClass: "template-07_Berufslizenz_Heimatland",
    metadataKeys: ["issuing_authority", "country_of_issue", "language"],
    formalKeys: [
      "has_signature",
      "has_date",
      "has_apostille",
      "is_certified_copy",
      "is_original",
      "has_official_stamp",
    ],
    titles: { rules: "Apostille & copy requirements" },
  },
  "08_Identitaetsnachweis_Reisepass": {
    gridClass: "template-08_Identitaetsnachweis_Reisepass",
    metadataKeys: ["issuing_authority", "country_of_issue", "language"],
    formalKeys: [
      "has_signature",
      "has_date",
      "is_original",
      "has_official_stamp",
      "is_valid_not_expired",
      "has_apostille",
    ],
    titles: { rules: "Validity check" },
  },
  "09_Aufenthaltsbescheinigung": {
    gridClass: "template-09_Aufenthaltsbescheinigung",
    metadataKeys: [
      "full_name",
      "date_of_birth",
      "issuing_authority",
      "issue_date",
      "document_number",
      "country_of_issue",
      "language",
    ],
    formalKeys: [
      "has_signature",
      "has_date",
      "is_original",
      "has_official_stamp",
      "is_certified_copy",
      "has_apostille",
    ],
    titles: { rules: "Context facts" },
  },
  "10_Geburtsurkunde": {
    gridClass: "template-10_Geburtsurkunde",
    metadataKeys: ["issuing_authority", "country_of_issue", "language"],
    formalKeys: [
      "has_signature",
      "has_date",
      "has_apostille",
      "is_certified_copy",
      "is_original",
      "has_official_stamp",
    ],
    titles: { rules: "Apostille & certified copy" },
  },
  "11_Namensaenderung": {
    gridClass: "template-11_Namensaenderung",
    metadataKeys: [
      "full_name",
      "date_of_birth",
      "issuing_authority",
      "issue_date",
      "document_number",
      "country_of_issue",
      "language",
    ],
    formalKeys: [
      "has_signature",
      "has_date",
      "has_apostille",
      "is_certified_copy",
      "is_original",
      "has_official_stamp",
    ],
    titles: { rules: "Apostille & copy requirements" },
  },
  "12_Europaeisches_Fuehrungszeugnis": {
    gridClass: "template-12_Europaeisches_Fuehrungszeugnis",
    metadataKeys: ["issuing_authority", "country_of_issue", "language"],
    formalKeys: [
      "has_signature",
      "has_date",
      "is_original",
      "has_official_stamp",
      "has_apostille",
    ],
    titles: { rules: "Max-age window" },
  },
  "13_Fuehrungszeugnis_Heimatland": {
    gridClass: "template-13_Fuehrungszeugnis_Heimatland",
    metadataKeys: ["issuing_authority", "country_of_issue", "language"],
    formalKeys: [
      "has_signature",
      "has_date",
      "is_original",
      "has_official_stamp",
      "has_apostille",
    ],
    titles: { rules: "Max-age & apostille" },
  },
  "14_Certificate_of_Good_Standing": {
    gridClass: "template-14_Certificate_of_Good_Standing",
    metadataKeys: ["issuing_authority", "country_of_issue", "language"],
    formalKeys: [
      "has_signature",
      "has_date",
      "has_official_stamp",
      "is_original",
      "age_days",
      "is_valid_not_expired",
    ],
    titles: { rules: "Validity window" },
  },
  "16_Sprachzertifikat_B2": {
    gridClass: "template-16_Sprachzertifikat_B2",
    metadataKeys: ["issuing_authority", "country_of_issue", "language"],
    formalKeys: [
      "has_signature",
      "has_date",
      "has_official_stamp",
      "is_original",
      "age_days",
      "is_valid_not_expired",
    ],
    titles: { rules: "Age & provider checks" },
  },
  "15_Aerztliche_Bescheinigung": {
    gridClass: "template-15_Aerztliche_Bescheinigung",
    metadataKeys: ["issuing_authority", "country_of_issue", "language"],
    formalKeys: [
      "has_signature",
      "has_date",
      "has_official_stamp",
      "is_original",
      "age_days",
      "is_valid_not_expired",
    ],
    titles: { rules: "Max-age & original requirement" },
  },
  "17_Fachsprachpruefung_FSP": {
    gridClass: "template-17_Fachsprachpruefung_FSP",
    metadataKeys: ["issuing_authority", "country_of_issue", "language"],
    formalKeys: [
      "has_signature",
      "has_date",
      "has_official_stamp",
      "is_original",
      "is_certified_copy",
    ],
    titles: { rules: "Exam passed" },
  },
  "99_Wild_Samples": {
    gridClass: "template-99_Wild_Samples",
    metadataKeys: [
      "full_name",
      "date_of_birth",
      "issuing_authority",
      "country_of_issue",
      "language",
    ],
    formalKeys: [
      "has_signature",
      "has_date",
      "has_apostille",
      "is_certified_copy",
      "is_original",
      "has_official_stamp",
    ],
    titles: null,
  },
};

TEMPLATE_BY_FOLDER.ANTRAG_APPROBATION =
  TEMPLATE_BY_FOLDER["01_Antrag_Approbation"];
TEMPLATE_BY_FOLDER.NACHWEIS_ZUSTAENDIGKEIT =
  TEMPLATE_BY_FOLDER["02_Nachweis_Zustaendigkeit"];
TEMPLATE_BY_FOLDER.CV_SIGNED = TEMPLATE_BY_FOLDER["03_Lebenslauf"];
TEMPLATE_BY_FOLDER.DIPLOMA =
  TEMPLATE_BY_FOLDER["04_Ausbildungsnachweis_Diploma"];
TEMPLATE_BY_FOLDER.CURRICULUM = TEMPLATE_BY_FOLDER["05_Studienplan_Curriculum"];
TEMPLATE_BY_FOLDER.ARBEITSZEUGNIS = TEMPLATE_BY_FOLDER["06_Arbeitszeugnis"];
TEMPLATE_BY_FOLDER.LICENSE = TEMPLATE_BY_FOLDER["07_Berufslizenz_Heimatland"];
TEMPLATE_BY_FOLDER.PASSPORT =
  TEMPLATE_BY_FOLDER["08_Identitaetsnachweis_Reisepass"];
TEMPLATE_BY_FOLDER.MELDEBESCHEINIGUNG =
  TEMPLATE_BY_FOLDER["09_Aufenthaltsbescheinigung"];
TEMPLATE_BY_FOLDER.BIRTH_CERT = TEMPLATE_BY_FOLDER["10_Geburtsurkunde"];
TEMPLATE_BY_FOLDER.NAME_CHANGE = TEMPLATE_BY_FOLDER["11_Namensaenderung"];
TEMPLATE_BY_FOLDER.EU_FUEHRUNGSZEUGNIS =
  TEMPLATE_BY_FOLDER["12_Europaeisches_Fuehrungszeugnis"];
TEMPLATE_BY_FOLDER.HEIMAT_FUEHRUNGSZEUGNIS =
  TEMPLATE_BY_FOLDER["13_Fuehrungszeugnis_Heimatland"];
TEMPLATE_BY_FOLDER.GOOD_STANDING =
  TEMPLATE_BY_FOLDER["14_Certificate_of_Good_Standing"];
TEMPLATE_BY_FOLDER.AERZTLICHE_BESCHEINIGUNG =
  TEMPLATE_BY_FOLDER["15_Aerztliche_Bescheinigung"];
TEMPLATE_BY_FOLDER.B2_CERT = TEMPLATE_BY_FOLDER["16_Sprachzertifikat_B2"];
TEMPLATE_BY_FOLDER.FSP_CERT = TEMPLATE_BY_FOLDER["17_Fachsprachpruefung_FSP"];

function toTitleCase(value) {
  return normalizeDisplayText(value || "")
    .replace(/_/g, " ")
    .toLowerCase()
    .replace(/\b\w/g, (match) => match.toUpperCase());
}

const FRIENDLY_KEY_LABELS = {
  SIGNATURE_ORIGINAL: "Original Signature",
  has_signature: "Signature present",
  has_date: "Date present",
  has_apostille: "Apostille attached",
  is_certified_copy: "Certified copy",
  is_original: "Original document",
  has_official_stamp: "Official stamp",
  age_days: "Document age (days)",
  is_valid_not_expired: "Valid and not expired",
};

function prettyKeyLabel(key) {
  const normalizedKey = String(key || "").trim();
  return FRIENDLY_KEY_LABELS[normalizedKey] || toTitleCase(normalizedKey);
}

function titleCasePreserve(value) {
  return normalizeDisplayText(value || "")
    .replace(/_/g, " ")
    .replace(/\s+/g, " ")
    .toLowerCase()
    .replace(/\b\w/g, (match) => match.toUpperCase());
}

function friendlyFileLabel(relativePath) {
  const parts = String(relativePath || "")
    .split("/")
    .filter(Boolean);
  const base = parts[parts.length - 1] || relativePath || "Unknown file";
  return titleCasePreserve(
    base
      .replace(/\.json$/i, "")
      .replace(/\.ground_truth$/i, "")
      .replace(/_ground_truth$/i, ""),
  );
}

function friendlyFieldName(fieldValue) {
  if (fieldValue === null || fieldValue === undefined || fieldValue === "")
    return "Not specified";
  const fieldPath = String(fieldValue);
  const last = fieldPath.includes(".") ? fieldPath.split(".").pop() : fieldPath;
  return titleCasePreserve(last);
}

function formatValue(value) {
  if (value === null || value === undefined || value === "") {
    return "Not available";
  }

  if (typeof value === "boolean") {
    return value ? "Yes" : "No";
  }

  if (Array.isArray(value)) {
    return value.map((item) => normalizeDisplayText(item)).join(", ");
  }

  return normalizeDisplayText(value);
}

function renderStats(container, values, keys) {
  container.innerHTML = "";

  if (!values || Object.keys(values).length === 0) {
    container.innerHTML = '<p class="empty-state">No data available.</p>';
    return;
  }

  const entries =
    keys && keys.length > 0
      ? keys.map((key) => [key, values?.[key] ?? null])
      : Object.entries(values);

  if (container.id === "metadata") {
    const list = document.createElement("div");
    list.className = "metadata-list";
    entries.forEach(([key, value]) => {
      const row = document.createElement("div");
      row.className = "metadata-row";
      row.innerHTML = `
        <span class="metadata-key">${prettyKeyLabel(key)}</span>
        <span class="metadata-value">${formatValue(value)}</span>
      `;
      list.appendChild(row);
    });
    container.appendChild(list);
    return;
  }

  entries.forEach(([key, value]) => {
    const item = document.createElement("div");
    item.className = "stat";
    item.innerHTML = `
      <span class="stat-label">${prettyKeyLabel(key)}</span>
      <span class="stat-value">${formatValue(value)}</span>
    `;
    container.appendChild(item);
  });
}

function renderSummaryCards(items) {
  overview.innerHTML = "";

  items.forEach((item) => {
    const card = document.createElement("div");
    card.className = `summary-card${item.className ? ` ${item.className}` : ""}`;
    const iconSpan = item.icon
      ? `<span class="summary-icon" aria-hidden="true">${item.icon}</span>`
      : "";
    card.innerHTML = `
      ${iconSpan}
      <div class="summary-body">
        <span class="stat-label">${item.label}</span>
        <span class="summary-value${item.valueClassName ? ` ${item.valueClassName}` : ""}">${formatValue(item.value)}</span>
      </div>
    `;
    overview.appendChild(card);
  });
}

function getFormalFlagStatus(value) {
  if (value === true) {
    return { icon: "check", iconClass: "ok", text: "Yes" };
  }
  if (value === false) {
    return { icon: "priority_high", iconClass: "warn", text: "Missing" };
  }
  const raw = String(value ?? "").trim().toLowerCase();
  if (raw === "n/a" || raw === "na" || raw === "not applicable") {
    return { icon: "remove", iconClass: "na", text: "Not applicable" };
  }
  if (value === null || value === undefined || raw === "unknown") {
    return {
      icon: "error",
      iconClass: "unknown",
      text: "Review needed",
    };
  }
  return {
    icon: "radio_button_unchecked",
    iconClass: "na",
    text: formatValue(value),
  };
}

function renderFormalFlags(values, keys) {
  formalFlags.innerHTML = "";

  if (!values || Object.keys(values).length === 0) {
    formalFlags.innerHTML = '<p class="empty-state">No data available.</p>';
    return;
  }

  formalFlags.classList.remove("grid", "dense-grid");
  const list = document.createElement("div");
  list.className = "formal-flag-list";

  const entries =
    keys && keys.length > 0
      ? keys.map((key) => [key, values?.[key] ?? null])
      : Object.entries(values);
  entries.forEach(([key, value]) => {
    const status = getFormalFlagStatus(value);
    const row = document.createElement("div");
    row.className = "formal-flag-row";
    row.innerHTML = `
      <span class="formal-flag-icon ${status.iconClass}">
        <span class="material-symbols-outlined" aria-hidden="true">${status.icon}</span>
      </span>
      <span class="formal-flag-name">${prettyKeyLabel(key)}</span>
      <span class="formal-flag-value">${status.text}</span>
    `;
    list.appendChild(row);
  });

  formalFlags.appendChild(list);
}

function getParentFolder(relativePath) {
  const parts = String(relativePath || "")
    .split("/")
    .filter(Boolean);
  if (parts.length < 2) return null;
  return parts[parts.length - 2];
}

function applyTemplate(folderKey, json) {
  const template = TEMPLATE_BY_FOLDER[folderKey] || TEMPLATE_BY_FOLDER.default;

  panelsGrid.className = `panels-grid ${template.gridClass}`;

  const safeTitles = template.titles || {};
  if (safeTitles.issues) issuesTitle.textContent = safeTitles.issues;
  if (safeTitles.rules) rulesTitle.textContent = safeTitles.rules;
  if (safeTitles.metadata) metadataTitle.textContent = safeTitles.metadata;
  if (safeTitles.formal) formalTitle.textContent = safeTitles.formal;
  if (safeTitles.tips) tipsTitle.textContent = safeTitles.tips;

  // Default back to base text when template doesn't override (avoid stale headings).
  if (!safeTitles.issues) issuesTitle.textContent = "Issues";
  if (!safeTitles.rules) rulesTitle.textContent = "Rule Compliance";
  if (!safeTitles.metadata) metadataTitle.textContent = "Metadata";
  if (!safeTitles.formal) formalTitle.textContent = "Formal Flags";
  if (!safeTitles.tips) tipsTitle.textContent = "Tips";

  const showIssues = template.show?.issues ?? json.issues?.length > 0;
  const showRules = template.show?.rules ?? json.rule_compliance?.length > 0;
  const showTips = template.show?.tips ?? json.tips?.length > 0;

  cardIssues.style.display = showIssues ? "block" : "none";
  cardRules.style.display = showRules ? "block" : "none";
  cardMetadata.style.display =
    template.show?.metadata === false ? "none" : "block";
  cardFormal.style.display = template.show?.formal === false ? "none" : "block";
  cardTips.style.display = showTips ? "block" : "none";

  metadata.classList.add("grid", "dense-grid");
  formalFlags.classList.remove("grid", "dense-grid");
  renderStats(metadata, json.metadata, template.metadataKeys);
  renderFormalFlags(json.formal_flags, template.formalKeys);
}

function createBadge(text, tone = "neutral") {
  return `<span class="badge badge-${tone}">${text}</span>`;
}

function statusTone(status) {
  if (status === "pass") return "pass";
  if (status === "fail") return "fail";
  if (status === "conditional") return "conditional";
  return "neutral";
}

function severityTone(severity) {
  if (severity === "error") return "critical";
  if (severity === "warning") return "warning";
  if (severity === "info") return "info";
  return "neutral";
}

function renderList(container, items, renderer) {
  container.innerHTML = "";

  if (!items || items.length === 0) {
    container.innerHTML = '<p class="empty-state">No entries available.</p>';
    return;
  }

  items.forEach((item) => {
    const element = document.createElement("div");
    element.className = "list-item";
    element.innerHTML = renderer(item);
    container.appendChild(element);
  });
}

function stripLeadingBullet(value) {
  return formatValue(value).replace(/^\s*[•*-]\s*/, "");
}

function renderSkeletonState() {
  document.body.classList.add("dashboard-loading");
  setFindingsVisibility(true);
  overview.innerHTML = '<div class="skeleton-card"></div><div class="skeleton-card"></div><div class="skeleton-card"></div>';
  metadata.innerHTML = '<div class="skeleton-list"><div class="skeleton-line"></div><div class="skeleton-line"></div><div class="skeleton-line"></div><div class="skeleton-line"></div></div>';
  formalFlags.innerHTML = '<div class="skeleton-list"><div class="skeleton-line"></div><div class="skeleton-line"></div><div class="skeleton-line"></div></div>';
  ruleCompliance.innerHTML = '<div class="skeleton-list"><div class="skeleton-line"></div><div class="skeleton-line"></div><div class="skeleton-line"></div></div>';
  issues.innerHTML = '<div class="skeleton-list"><div class="skeleton-line"></div><div class="skeleton-line"></div><div class="skeleton-line"></div></div>';
  tips.innerHTML = '<div class="skeleton-list"><div class="skeleton-line"></div><div class="skeleton-line"></div></div>';
}

function clearSkeletonState() {
  document.body.classList.remove("dashboard-loading");
}

function normalizePayload(json) {
  return {
    doc_class: json.doc_class || "UNKNOWN",
    confidence: json.confidence ?? null,
    metadata: json.metadata || json.expected_metadata || {},
    formal_flags: json.formal_flags || json.expected_formal_flags || {},
    rule_compliance:
      json.rule_compliance || json.expected_rule_compliance || [],
    issues:
      json.issues ||
      (json.expected_issues || []).map((code) => ({
        code,
        severity: "warning",
        message: code,
        field: null,
      })),
    tips: json.tips || (json.notes ? [json.notes] : []),
    bundesland_note: json.bundesland_note || null,
  };
}

function getUploadedEntryById(assessmentId) {
  if (!state.currentDocumentKey) {
    return null;
  }

  const entries =
    state.uploadedByDocumentKey.get(state.currentDocumentKey) || [];
  return entries.find((entry) => entry.resultId === assessmentId) || null;
}

function countBySeverity(items) {
  return items.reduce(
    (accumulator, item) => {
      const severity = item.severity || "warning";
      accumulator[severity] = (accumulator[severity] || 0) + 1;
      return accumulator;
    },
    { error: 0, warning: 0, info: 0 },
  );
}

function calculateScore(json) {
  const issueCount = json.issues.length;
  const severityCount = countBySeverity(json.issues);
  let score = 100;

  if (issueCount > 0) {
    score -= 20;
  }

  score -= severityCount.error * 25;
  score -= severityCount.warning * 10;
  score -= severityCount.info * 3;

  if (json.rule_compliance.some((item) => item.status === "fail")) {
    score -= 10;
  }

  return Math.max(0, Math.min(100, score));
}

function getScoreTone(score) {
  if (score >= 85) {
    return "good";
  }

  if (score >= 60) {
    return "medium";
  }

  return "bad";
}

function buildSummaryText(json, score) {
  if (json.issues.length === 0) {
    return `No expected issues found. Score ${score}/100.`;
  }

  return `${json.issues.length} expected issue${json.issues.length === 1 ? "" : "s"} found. Score ${score}/100.`;
}

function hasRuleFindings(ruleItems) {
  return (ruleItems || []).some((item) => {
    const status = String(item?.status || "").toLowerCase();
    return status === "fail" || status === "conditional";
  });
}

function hasFindingDetails(json) {
  return (
    json.issues.length > 0 ||
    hasRuleFindings(json.rule_compliance) ||
    json.tips.length > 0
  );
}

function setFindingsVisibility(visible) {
  panelsGrid.style.display = visible ? "grid" : "none";

  if (rawJsonPanel) {
    rawJsonPanel.style.display = visible ? "block" : "none";
  }
}

function clearDetailedContent() {
  metadata.innerHTML = "";
  formalFlags.innerHTML = "";
  ruleCompliance.innerHTML = "";
  issues.innerHTML = "";
  tips.innerHTML = "";
  if (rawJson) {
    rawJson.textContent = "";
  }
}

function renderAssessmentView(rawPayload, source) {
  const normalized = normalizePayload(rawPayload);
  const score = calculateScore(normalized);
  const displayPayload =
    score === 100 ? { ...normalized, tips: [] } : normalized;
  const severityCount = countBySeverity(normalized.issues);
  const hasFindings = hasFindingDetails(normalized);
  const isFullyComplete = score === 100 && !hasFindings;

  filePathHeading.textContent = source.title;
  summaryText.textContent = isFullyComplete
    ? "Assessment complete at 100%. No issues, warnings, errors, missing requirements, or tips detected."
    : source.subtitle || buildSummaryText(normalized, score);
  scoreValue.className = `score-ring score-${getScoreTone(score)}`;
  animateScoreRing(score);
  if (rawJson) {
    rawJson.textContent = JSON.stringify(rawPayload, null, 2);
  }

  if (isFullyComplete) {
    renderSummaryCards([
      {
        label: "Assessment status",
        value: "Complete (100%)",
        className: "compact-pass",
        valueClassName: "summary-pass-value",
      },
    ]);
    clearDetailedContent();
    setFindingsVisibility(false);
    return;
  }

  setFindingsVisibility(true);
  const complianceSummary = `${normalized.issues.length} issues · ${severityCount.error} errors · ${severityCount.warning} warnings`;
  const allChecksClear =
    normalized.issues.length === 0 &&
    severityCount.error === 0 &&
    severityCount.warning === 0;
  renderSummaryCards([
    { label: "Document class", value: normalized.doc_class, icon: "🏷️" },
    { label: "Confidence", value: normalized.confidence ?? "Not available", icon: "🎯" },
    {
      label: "Compliance",
      value: complianceSummary,
      icon: "✅",
      className: allChecksClear ? "compact-pass" : "",
      valueClassName: allChecksClear ? "summary-pass-value" : "",
    },
    { label: "Bundesland note", value: normalized.bundesland_note || "None" },
  ]);

  applyTemplate(source.templateKey, displayPayload);

  renderList(
    ruleCompliance,
    displayPayload.rule_compliance,
    (item) => `
    <div class="list-row-head">
      <span class="list-row-icon" aria-hidden="true">
        <span class="material-symbols-outlined">fact_check</span>
      </span>
      <div class="badge-row">
        ${createBadge(item.rule || "Rule", "neutral")}
        ${createBadge(item.status || "n/a", statusTone(item.status))}
      </div>
    </div>
    <div>${stripLeadingBullet(item.evidence)}</div>
  `,
  );

  renderList(
    issues,
    displayPayload.issues,
    (item) => `
    <div class="list-row-head">
      <span class="list-row-icon" aria-hidden="true">
        <span class="material-symbols-outlined">${
          item.severity === "error" ? "error" : item.severity === "warning" ? "warning" : "info"
        }</span>
      </span>
      <div class="badge-row">
        ${createBadge(item.code || "Issue", "neutral")}
        ${createBadge(item.severity || "info", severityTone(item.severity))}
      </div>
    </div>
    <div>${stripLeadingBullet(item.message)}</div>
    <div><strong>Field:</strong> ${friendlyFieldName(item.field)}</div>
  `,
  );

  renderList(
    tips,
    displayPayload.tips,
    (item) => `
      <div class="list-row-head">
        <span class="list-row-icon" aria-hidden="true">
          <span class="material-symbols-outlined">lightbulb</span>
        </span>
      </div>
      <div>${stripLeadingBullet(item)}</div>
    `,
  );

  updateResultStatusChips(displayPayload, severityCount);
  updateExpertRecommendation(displayPayload, normalized);
  animateDashboardEntrance();
  clearSkeletonState();
}

function updateResultStatusChips(payload, severityCount) {
  const issuesChip = document.getElementById("issuesStatus");
  const rulesChip = document.getElementById("rulesStatus");
  const formalChip = document.getElementById("formalStatus");

  const setChip = (el, variant, label) => {
    if (!el) return;
    if (!variant) {
      el.hidden = true;
      return;
    }
    el.hidden = false;
    el.className = `status-chip status-chip--${variant}`;
    el.textContent = label;
  };

  const issueCount = (payload.issues || []).length;
  if (issueCount === 0) {
    setChip(issuesChip, "pass", "Clear");
  } else if ((severityCount && severityCount.error) > 0) {
    setChip(issuesChip, "fail", `${issueCount} Fail`);
  } else {
    setChip(issuesChip, "warn", `${issueCount} Warn`);
  }

  const rules = payload.rule_compliance || [];
  const failing = rules.filter((r) => String(r.status || "").toLowerCase() === "fail").length;
  const conditional = rules.filter((r) =>
    String(r.status || "").toLowerCase() === "conditional",
  ).length;
  if (rules.length === 0) {
    setChip(rulesChip, null);
  } else if (failing > 0) {
    setChip(rulesChip, "fail", `${failing} Fail`);
  } else if (conditional > 0) {
    setChip(rulesChip, "warn", `${conditional} Conditional`);
  } else {
    setChip(rulesChip, "pass", "Pass");
  }

  const flags = payload.formal_flags || {};
  const flagValues = Object.values(flags);
  const falsy = flagValues.filter((v) => v === false).length;
  const unknownCount = flagValues.filter(
    (v) => v === "unknown" || v === null || v === undefined,
  ).length;
  if (flagValues.length === 0) {
    setChip(formalChip, null);
  } else if (falsy > 0) {
    setChip(formalChip, "fail", `${falsy} Missing`);
  } else if (unknownCount > 0) {
    setChip(formalChip, "warn", `${unknownCount} Unknown`);
  } else {
    setChip(formalChip, "pass", "All set");
  }
}

function updateExpertRecommendation(payload, normalized) {
  const banner = document.getElementById("expertRecommendation");
  const textEl = document.getElementById("expertRecommendationText");
  if (!banner || !textEl) return;

  const tipsList = payload.tips || [];
  const issuesList = normalized && normalized.issues ? normalized.issues : [];
  const firstTip = tipsList.find((t) => typeof t === "string" && t.trim());
  const firstIssue = issuesList.find(
    (i) => i && (i.message || i.code),
  );

  let message = "";
  if (firstTip) {
    message = firstTip;
  } else if (firstIssue) {
    message = firstIssue.message || `Resolve: ${firstIssue.code}`;
  }

  if (!message) {
    banner.hidden = true;
    return;
  }
  textEl.textContent = message;
  banner.hidden = false;
}

function setWorkflowResultMode(hasResult, entry = null) {
  if (workflowCard) {
    workflowCard.classList.toggle("has-result", hasResult);
  }
  if (!activeDocumentSummary || !activeDocumentName || !activeDocumentMeta) {
    return;
  }
  if (!hasResult || !entry) {
    activeDocumentSummary.style.display = "none";
    activeDocumentName.textContent = "No document selected";
    activeDocumentMeta.textContent = "";
    return;
  }
  activeDocumentSummary.style.display = "block";
  activeDocumentName.textContent =
    entry.sourceName || entry.categoryName || "Uploaded document";
  activeDocumentMeta.textContent = `${entry.categoryName} · Last assessed ${new Date(entry.createdAt).toLocaleString()}`;
}

function hideUploadStatus() {
  if (!uploadStatusBox) {
    return;
  }
  uploadStatusBox.style.display = "none";
  uploadStatusBox.setAttribute("aria-hidden", "true");
}

function setUploadStatus(message, tone = "neutral") {
  if (!uploadStatusBox || !uploadStatus) {
    return;
  }
  uploadStatus.textContent = message;
  uploadStatusBox.className = `upload-status-box ${tone}`;
  uploadStatusBox.style.display = "flex";
  uploadStatusBox.removeAttribute("aria-hidden");
}

function setUploadBusy(isBusy) {
  uploadButton.disabled = isBusy;
  uploadButton.textContent = isBusy ? "Processing..." : "Upload & Assess";
  uploadStatusBox.classList.toggle("processing", isBusy);
  uploadStatusLabel.textContent = isBusy ? "Processing" : "Status";
  uploadLoadingRow.style.display = isBusy ? "flex" : "none";

  if (isBusy) {
    hideUploadStatus();
    renderSkeletonState();
    startThinkingCycle();
    state.uploadStartedAt = Date.now();
    if (uploadElapsedSeconds) {
      uploadElapsedSeconds.textContent = "0s";
    }
    if (state.uploadElapsedTimerId) {
      clearInterval(state.uploadElapsedTimerId);
    }
    state.uploadElapsedTimerId = setInterval(() => {
      if (!state.uploadStartedAt || !uploadElapsedSeconds) {
        return;
      }
      const elapsedSeconds = Math.floor(
        (Date.now() - state.uploadStartedAt) / 1000,
      );
      uploadElapsedSeconds.textContent = `${elapsedSeconds}s`;
    }, 1000);
    return;
  }

  stopThinkingCycle();
  clearSkeletonState();
  state.uploadStartedAt = null;
  if (state.uploadElapsedTimerId) {
    clearInterval(state.uploadElapsedTimerId);
    state.uploadElapsedTimerId = null;
  }
  if (uploadElapsedSeconds) {
    uploadElapsedSeconds.textContent = "0s";
  }
}

function setMode() {
  /* History tab removed — upload is always the active mode */
}

function resetReviewState() {
  hideUploadStatus();
  clearFileTypeWarning();
  setDropzoneFile(null);
  categoryTriggerLabel.textContent = "Select category";
  categoryTriggerLabel.className = "cs-placeholder";
  categoryListbox.querySelectorAll(".cs-option").forEach(el => el.setAttribute("aria-selected","false"));
  setWorkflowResultMode(false);
  state.currentDocumentKey = null;
  state.currentAssessmentId = null;
  assessmentSelect.innerHTML = "";
  attemptsWrap.style.display = "none";
  reviewActions.style.display = "none";

  filePathHeading.textContent = "Upload a document to review";
  summaryText.textContent =
    "After assessment, review findings and choose to re-upload or continue with another document.";
  setScoreValue("-");
  scoreValue.style.setProperty("--score-value", "0");
  scoreValue.dataset.displayScore = "0";
  scoreValue.className = "score-ring score-empty";
  overview.innerHTML = "";
  metadata.innerHTML = "";
  formalFlags.innerHTML = "";
  ruleCompliance.innerHTML = "";
  issues.innerHTML = "";
  tips.innerHTML = "";
  ["issuesStatus", "rulesStatus", "formalStatus"].forEach((id) => {
    const el = document.getElementById(id);
    if (el) el.hidden = true;
  });
  const banner = document.getElementById("expertRecommendation");
  if (banner) banner.hidden = true;
  if (rawJson) {
    rawJson.textContent = "";
  }
}

function refreshAttemptsSelector() {
  const entries =
    state.uploadedByDocumentKey.get(state.currentDocumentKey) || [];

  if (entries.length === 0) {
    assessmentSelect.innerHTML = "";
    attemptsWrap.style.display = "none";
    return;
  }

  attemptsWrap.style.display = "block";
  assessmentSelect.innerHTML = "";

  entries.forEach((entry, index) => {
    const option = document.createElement("option");
    const timestamp = new Date(entry.createdAt).toLocaleTimeString();
    option.value = entry.resultId;
    option.textContent = `Assessment ${index + 1} - ${timestamp}`;
    option.selected = entry.resultId === state.currentAssessmentId;
    assessmentSelect.appendChild(option);
  });
}

function showUploadedResult(entry) {
  state.currentAssessmentId = entry.resultId;
  refreshAttemptsSelector();
  reviewActions.style.display = "flex";
  setWorkflowResultMode(true, entry);

  renderAssessmentView(entry.assessment, {
    title: `${entry.categoryName} - ${entry.sourceName}`,
    subtitle: `Review assessment generated at ${new Date(entry.createdAt).toLocaleString()}.`,
    templateKey: entry.categoryCode,
  });

  // Mirror to localStorage so the Expiry Radar (separate module) can see it.
  // Best-effort side effect -failures here never affect the main review flow.
  try {
    mirrorUploadToRadar(entry);
  } catch (_) {
    /* ignore */
  }
}

function mirrorUploadToRadar(entry) {
  if (!entry || !entry.assessment) return;
  const assessment = entry.assessment;
  const docClass = assessment.doc_class;
  const metadata = assessment.metadata || {};
  const formalFlags = assessment.formal_flags || {};

  const record = {
    doc_class: docClass,
    file_name: entry.sourceName || null,
    issue_date: metadata.issue_date || null,
    expiry_date: metadata.expiry_date || null,
    is_valid_not_expired: formalFlags.is_valid_not_expired,
    uploaded_at: entry.createdAt || new Date().toISOString(),
  };

  const key = "ki-check:uploaded-docs";
  let existing = [];
  try {
    const raw = localStorage.getItem(key);
    if (raw) existing = JSON.parse(raw);
  } catch (_) {
    existing = [];
  }

  const ident = `${docClass}::${record.file_name || ""}`;
  const filtered = existing.filter(
    (e) => `${e.doc_class}::${e.file_name || ""}` !== ident,
  );
  filtered.push(record);

  try {
    localStorage.setItem(key, JSON.stringify(filtered));
  } catch (_) {
    /* quota exceeded -radar just won't see this upload */
  }
}

function buildDocumentKey(categoryCode, fileName) {
  return `${categoryCode}::${String(fileName || "")
    .trim()
    .toLowerCase()}`;
}

async function processUploadedDocument() {
  const selectedFile = documentInput.files[0];
  const categoryCode = categorySelect.value;

  if (!selectedFile) {
    clearFileTypeWarning();
    setUploadStatus("Please choose a file first.", "error");
    return;
  }

  if (!categoryCode) {
    setUploadStatus("Please select a document category.", "error");
    return;
  }

  if (!isAllowedUploadFile(selectedFile)) {
    showFileTypeWarning();
    documentInput.value = "";
    return;
  }

  clearFileTypeWarning();

  const formData = new FormData();
  formData.append("file", selectedFile);
  formData.append("categoryCode", categoryCode);

  try {
    setUploadBusy(true);

    const response = await fetch("/api/process-document", {
      method: "POST",
      body: formData,
    });

    const payload = await response.json();

    if (!response.ok) {
      throw new Error(payload.error || "Failed to process document");
    }

    const documentKey = buildDocumentKey(
      payload.categoryCode,
      payload.sourceName || selectedFile.name,
    );
    const entries = state.uploadedByDocumentKey.get(documentKey) || [];
    entries.push(payload);
    state.uploadedByDocumentKey.set(documentKey, entries);

    state.currentDocumentKey = documentKey;
    state.currentAssessmentId = payload.resultId;

    showUploadedResult(payload);
    setUploadStatus("Assessment ready. Please review the result.", "success");
  } catch (error) {
    setUploadStatus(error.message || "Document processing failed.", "error");
  } finally {
    setUploadBusy(false);
  }
}

async function initializeCategories() {
  const response = await fetch("/api/document-categories");
  const payload = await response.json();
  state.categories = payload.categories || [];

  categorySelect.innerHTML = '<option value="">Select category</option>';
  categoryListbox.innerHTML = "";
  state.categories.forEach((category) => {
    const option = document.createElement("option");
    option.value = category.code;
    option.textContent = category.label;
    categorySelect.appendChild(option);

    const li = document.createElement("li");
    li.className = "cs-option";
    li.role = "option";
    li.setAttribute("aria-selected", "false");
    li.dataset.value = category.code;
    li.textContent = category.label;
    li.addEventListener("mousedown", () => {
      categorySelect.value = category.code;
      categoryTriggerLabel.textContent = category.label;
      categoryTriggerLabel.className = "cs-value";
      categoryListbox.querySelectorAll(".cs-option").forEach(el => el.setAttribute("aria-selected", "false"));
      li.setAttribute("aria-selected", "true");
      closeCategoryDropdown();
    });
    categoryListbox.appendChild(li);
  });
}

async function initialize() {
  initializeTheme();
  await initializeCategories();

  setMode();
  resetReviewState();

  documentInput.addEventListener("change", () => {
    const selectedFile = documentInput.files[0];
    if (!selectedFile) {
      setDropzoneFile(null);
      clearFileTypeWarning();
      return;
    }
    if (!isAllowedUploadFile(selectedFile)) {
      showFileTypeWarning();
      documentInput.value = "";
      setDropzoneFile(null);
      return;
    }
    clearFileTypeWarning();
    setDropzoneFile(selectedFile);
  });

  uploadForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    await processUploadedDocument();
  });


  reuploadButton.addEventListener("click", () => {
    documentInput.click();
  });

  continueButton.addEventListener("click", () => {
    uploadForm.reset();
    resetReviewState();
  });

  assessmentSelect.addEventListener("change", () => {
    const entry = getUploadedEntryById(assessmentSelect.value);
    if (!entry) {
      return;
    }

    showUploadedResult(entry);
  });

  saveDatabaseButton.addEventListener("click", async () => {
    const entry = getUploadedEntryById(state.currentAssessmentId);

    if (!entry) {
      setUploadStatus("Please select an assessment first.", "error");
      return;
    }

    saveDatabaseButton.disabled = true;

    try {
      const response = await fetch("/api/save-to-database", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ resultId: entry.resultId }),
      });

      const payload = await response.json();

      if (!response.ok) {
        throw new Error(payload.error || "Failed to save assessment");
      }

      if (payload.stored) {
        setUploadStatus("Assessment sent to external database.", "success");
      } else {
        setUploadStatus(
          payload.message || "External database is not configured yet.",
          "neutral",
        );
      }
    } catch (error) {
      setUploadStatus(error.message || "Failed to save assessment.", "error");
    } finally {
      saveDatabaseButton.disabled = false;
    }
  });
}

initialize().catch((error) => {
  filePathHeading.textContent = "Failed to load files";
  if (rawJson) {
    rawJson.textContent = error.message;
  }
});
