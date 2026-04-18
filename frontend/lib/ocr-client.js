const DEFAULT_BACKEND_BASE = "http://127.0.0.1:8000";

function ensureAssessmentShape(payload, context) {
  const assessment = payload || {};

  return {
    doc_class: assessment.doc_class || context.categoryCode || "UNKNOWN",
    confidence: assessment.confidence ?? null,
    metadata: assessment.metadata || {},
    formal_flags: assessment.formal_flags || {},
    rule_compliance: Array.isArray(assessment.rule_compliance) ? assessment.rule_compliance : [],
    issues: Array.isArray(assessment.issues) ? assessment.issues : [],
    tips: Array.isArray(assessment.tips) ? assessment.tips : [],
    bundesland_note: assessment.bundesland_note || null,
    verdict: assessment.verdict || null,
    age_days: assessment.age_days ?? null,
    detected_language: assessment.detected_language || null,
    processing_time_seconds: assessment.processing_time_seconds ?? null
  };
}

function buildFallbackAssessment(context) {
  return {
    doc_class: context.categoryCode,
    confidence: null,
    metadata: {
      file_name: context.fileName,
      category: context.categoryName,
      mime_type: context.mimeType
    },
    formal_flags: {},
    rule_compliance: [
      {
        rule: "ocr_endpoint_configured",
        status: "conditional",
        evidence: "Backend API is not reachable. This is a fallback assessment."
      }
    ],
    issues: [
      {
        code: "BACKEND_UNREACHABLE",
        severity: "warning",
        message: "Backend API is unreachable.",
        field: null
      }
    ],
    tips: [
      "Start backend with uvicorn app.main:app --reload --port 8000, or set BACKEND_API_BASE."
    ],
    bundesland_note: null
  };
}

async function requestJson(url, options = {}) {
  try {
    const response = await fetch(url, options);
    const payload = await response.json().catch(() => ({}));
    if (!response.ok) {
      throw new Error(payload?.detail || payload?.error || `Backend request failed (${response.status})`);
    }
    return payload;
  } catch (error) {
    throw error;
  }
}

async function assessDocument(context) {
  const baseUrl = (process.env.BACKEND_API_BASE || DEFAULT_BACKEND_BASE).replace(/\/+$/, "");

  try {
    const uploadForm = new FormData();
    uploadForm.append("file", new Blob([context.fileBuffer], { type: context.mimeType }), context.fileName);
    uploadForm.append("slot_class", context.categoryCode);

    if (process.env.BUNDESLAND_HINT) {
      uploadForm.append("bundesland_hint", process.env.BUNDESLAND_HINT);
    }

    const uploadResult = await requestJson(`${baseUrl}/api/upload`, {
      method: "POST",
      body: uploadForm
    });

    await requestJson(`${baseUrl}/api/process/${uploadResult.job_id}`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        reference_date: process.env.REFERENCE_DATE || "2026-04-16"
      })
    });

    const statusResult = await requestJson(`${baseUrl}/api/status/${uploadResult.job_id}`, {
      method: "GET"
    });

    const document = Array.isArray(statusResult.documents)
      ? statusResult.documents.find((item) => item.doc_class === context.categoryCode) || statusResult.documents[0]
      : null;

    if (!document) {
      throw new Error("Backend returned no document result.");
    }

    return ensureAssessmentShape(document, context);
  } catch (error) {
    if (process.env.ALLOW_BACKEND_FALLBACK === "true") {
      return buildFallbackAssessment(context);
    }
    throw error;
  }
}

module.exports = {
  assessDocument
};
