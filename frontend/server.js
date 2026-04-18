const http = require("http");
const fs = require("fs");
const path = require("path");
const Busboy = require("busboy");
const { assessDocument } = require("./lib/ocr-client");
const { DOCUMENT_CATEGORIES, getCategoryByCode, isValidCategoryCode } = require("./lib/document-categories");
const { streamChat } = require("./lib/chat-client");

const PORT = process.env.PORT || 3000;
const ROOT_DIR = __dirname;
const PUBLIC_DIR = path.join(ROOT_DIR, "public");
const MAX_UPLOAD_BYTES = Number(process.env.MAX_UPLOAD_BYTES || 15 * 1024 * 1024);
const ALLOWED_MIME_TYPES = new Set([
  "application/pdf",
  "image/png",
  "image/jpeg",
  "image/jpg"
]);

const processedResults = new Map();

function sendJson(response, statusCode, payload) {
  response.writeHead(statusCode, { "Content-Type": "application/json; charset=utf-8" });
  response.end(JSON.stringify(payload));
}

function sendFile(response, filePath) {
  fs.readFile(filePath, (error, content) => {
    if (error) {
      sendJson(response, 404, { error: "File not found" });
      return;
    }

    const extension = path.extname(filePath);
    const contentTypes = {
      ".html": "text/html; charset=utf-8",
      ".css": "text/css; charset=utf-8",
      ".js": "application/javascript; charset=utf-8",
      ".json": "application/json; charset=utf-8",
      ".png": "image/png",
      ".jpg": "image/jpeg",
      ".jpeg": "image/jpeg",
      ".pdf": "application/pdf"
    };

    const noCache = extension === ".html" || extension === ".css" || extension === ".js";
    const headers = {
      "Content-Type": contentTypes[extension] || "text/plain; charset=utf-8",
      ...(noCache && { "Cache-Control": "no-cache, no-store, must-revalidate", "Pragma": "no-cache", "Expires": "0" })
    };
    response.writeHead(200, headers);
    response.end(content);
  });
}

function parseJsonBody(request) {
  return new Promise((resolve, reject) => {
    const chunks = [];

    request.on("data", (chunk) => chunks.push(chunk));
    request.on("error", reject);
    request.on("end", () => {
      try {
        const raw = Buffer.concat(chunks).toString("utf8");
        resolve(raw ? JSON.parse(raw) : {});
      } catch (error) {
        reject(new Error("Invalid JSON body"));
      }
    });
  });
}

function parseMultipartUpload(request) {
  return new Promise((resolve, reject) => {
    let fields = {};
    let uploadedFile = null;
    let rejected = false;

    const busboy = Busboy({
      headers: request.headers,
      limits: {
        files: 1,
        fileSize: MAX_UPLOAD_BYTES
      }
    });

    busboy.on("field", (name, value) => {
      fields[name] = value;
    });

    busboy.on("file", (name, fileStream, info) => {
      const chunks = [];

      fileStream.on("limit", () => {
        rejected = true;
        reject(new Error(`File is too large. Maximum size is ${Math.floor(MAX_UPLOAD_BYTES / (1024 * 1024))}MB.`));
      });

      fileStream.on("data", (chunk) => {
        chunks.push(chunk);
      });

      fileStream.on("end", () => {
        if (rejected) {
          return;
        }

        uploadedFile = {
          fieldName: name,
          fileName: info.filename || "upload",
          mimeType: info.mimeType || "application/octet-stream",
          buffer: Buffer.concat(chunks)
        };
      });
    });

    busboy.on("error", reject);

    busboy.on("finish", () => {
      if (rejected) {
        return;
      }

      resolve({ fields, uploadedFile });
    });

    request.pipe(busboy);
  });
}

const ALLOWED_UPLOAD_EXTENSIONS = new Set([".pdf", ".png", ".jpg", ".jpeg"]);

function isAllowedUploadType(mimeType, fileName) {
  const mime = String(mimeType || "").toLowerCase();
  if (ALLOWED_MIME_TYPES.has(mime)) {
    return true;
  }
  const ext = path.extname(fileName || "").toLowerCase();
  return ALLOWED_UPLOAD_EXTENSIONS.has(ext);
}

function generateResultId() {
  return `assessment_${Date.now()}_${Math.random().toString(16).slice(2, 10)}`;
}

async function forwardToExternalDatabase(payload) {
  const endpoint = process.env.EXTERNAL_DB_ENDPOINT;

  if (!endpoint) {
    return {
      stored: false,
      message: "External DB endpoint is not configured."
    };
  }

  const headers = { "Content-Type": "application/json" };
  if (process.env.EXTERNAL_DB_API_KEY) {
    headers["x-api-key"] = process.env.EXTERNAL_DB_API_KEY;
  }
  if (process.env.EXTERNAL_DB_TOKEN) {
    headers.Authorization = `Bearer ${process.env.EXTERNAL_DB_TOKEN}`;
  }

  const response = await fetch(endpoint, {
    method: "POST",
    headers,
    body: JSON.stringify(payload)
  });

  if (!response.ok) {
    const message = await response.text();
    throw new Error(`External DB request failed (${response.status}): ${message || response.statusText}`);
  }

  return {
    stored: true,
    message: "Assessment sent to external database."
  };
}

function walkJsonFiles(directory, collected = []) {
  const entries = fs.readdirSync(directory, { withFileTypes: true });

  for (const entry of entries) {
    if (entry.name === "node_modules" || entry.name === "public") {
      continue;
    }

    const fullPath = path.join(directory, entry.name);

    if (entry.isDirectory()) {
      walkJsonFiles(fullPath, collected);
      continue;
    }

    if (entry.isFile() && entry.name.endsWith(".json")) {
      collected.push(fullPath);
    }
  }

  return collected;
}

function toRelativeWorkspacePath(filePath) {
  return path.relative(ROOT_DIR, filePath).split(path.sep).join("/");
}

function listJsonFiles() {
  return walkJsonFiles(ROOT_DIR)
    .map((filePath) => ({
      name: path.basename(filePath),
      path: toRelativeWorkspacePath(filePath)
    }))
    .sort((left, right) => left.path.localeCompare(right.path));
}

function readJsonFile(relativeFilePath) {
  const normalized = path.normalize(relativeFilePath);
  const absolutePath = path.join(ROOT_DIR, normalized);

  if (!absolutePath.startsWith(ROOT_DIR)) {
    throw new Error("Invalid file path");
  }

  const raw = fs.readFileSync(absolutePath, "utf8");
  return {
    path: toRelativeWorkspacePath(absolutePath),
    content: JSON.parse(raw)
  };
}

const server = http.createServer((request, response) => {
  const requestUrl = new URL(request.url, `http://${request.headers.host}`);

  if (request.method === "GET" && requestUrl.pathname === "/api/document-categories") {
    sendJson(response, 200, { categories: DOCUMENT_CATEGORIES });
    return;
  }

  if (request.method === "GET" && requestUrl.pathname === "/api/files") {
    sendJson(response, 200, { files: listJsonFiles() });
    return;
  }

  if (request.method === "GET" && requestUrl.pathname === "/api/file") {
    const filePath = requestUrl.searchParams.get("path");

    if (!filePath) {
      sendJson(response, 400, { error: "Missing path query parameter" });
      return;
    }

    try {
      sendJson(response, 200, readJsonFile(filePath));
    } catch (error) {
      sendJson(response, 400, { error: error.message });
    }
    return;
  }

  if (request.method === "POST" && requestUrl.pathname === "/api/process-document") {
    parseMultipartUpload(request)
      .then(async ({ fields, uploadedFile }) => {
        if (!uploadedFile) {
          sendJson(response, 400, { error: "Missing uploaded file" });
          return;
        }

        if (!isAllowedUploadType(uploadedFile.mimeType, uploadedFile.fileName)) {
          sendJson(response, 400, { error: "Unsupported file type. Please upload a PDF or an image (JPG, PNG, or JPEG)." });
          return;
        }

        const categoryCode = fields.categoryCode;
        if (!isValidCategoryCode(categoryCode)) {
          sendJson(response, 400, { error: "Invalid or missing category" });
          return;
        }

        const category = getCategoryByCode(categoryCode);
        const assessment = await assessDocument({
          categoryCode,
          categoryName: category.label,
          fileName: uploadedFile.fileName,
          mimeType: uploadedFile.mimeType,
          fileBuffer: uploadedFile.buffer
        });

        const resultId = generateResultId();
        const createdAt = new Date().toISOString();
        const result = {
          resultId,
          createdAt,
          sourceName: uploadedFile.fileName,
          categoryCode,
          categoryName: category.label,
          assessment
        };

        processedResults.set(resultId, result);
        sendJson(response, 200, result);
      })
      .catch((error) => {
        sendJson(response, 502, { error: error.message || "Failed to process document" });
      });

    return;
  }

  // --- Submission kit: JSON endpoints (anschreiben, checklist, antrag preview) ---
  if (
    request.method === "POST" &&
    (requestUrl.pathname === "/api/submission/anschreiben" ||
     requestUrl.pathname === "/api/submission/checklist" ||
     requestUrl.pathname === "/api/submission/antrag/preview")
  ) {
    parseJsonBody(request)
      .then(async (body) => {
        const backendUrl = `${(process.env.BACKEND_API_BASE || "http://127.0.0.1:8000").replace(/\/+$/, "")}${requestUrl.pathname}`;
        const backendResponse = await fetch(backendUrl, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(body)
        });
        const text = await backendResponse.text();
        response.writeHead(backendResponse.status, {
          "Content-Type": backendResponse.headers.get("content-type") || "application/json; charset=utf-8"
        });
        response.end(text);
      })
      .catch((error) => {
        sendJson(response, 502, { error: error.message || "Failed to contact submission backend" });
      });
    return;
  }

  // --- Submission kit: Antrag PDF fill (binary response) ---
  if (request.method === "POST" && requestUrl.pathname === "/api/submission/antrag") {
    parseJsonBody(request)
      .then(async (body) => {
        const backendUrl = `${(process.env.BACKEND_API_BASE || "http://127.0.0.1:8000").replace(/\/+$/, "")}/api/submission/antrag`;
        const backendResponse = await fetch(backendUrl, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(body)
        });
        if (!backendResponse.ok) {
          const text = await backendResponse.text();
          response.writeHead(backendResponse.status, {
            "Content-Type": backendResponse.headers.get("content-type") || "application/json; charset=utf-8"
          });
          response.end(text);
          return;
        }
        // Stream the PDF bytes back to the browser.
        const contentType = backendResponse.headers.get("content-type") || "application/pdf";
        const contentDisp = backendResponse.headers.get("content-disposition") || 'attachment; filename="antrag_filled.pdf"';
        response.writeHead(200, {
          "Content-Type": contentType,
          "Content-Disposition": contentDisp,
          "Cache-Control": "no-store"
        });
        const reader = backendResponse.body.getReader();
        while (true) {
          const { value, done } = await reader.read();
          if (done) break;
          if (value) response.write(Buffer.from(value));
        }
        response.end();
      })
      .catch((error) => {
        sendJson(response, 502, { error: error.message || "Failed to generate Antrag PDF" });
      });
    return;
  }

  // --- Submission kit: Antrag availability (GET) ---
  if (request.method === "GET" && requestUrl.pathname === "/api/submission/antrag/available") {
    const backendUrl = `${(process.env.BACKEND_API_BASE || "http://127.0.0.1:8000").replace(/\/+$/, "")}/api/submission/antrag/available${requestUrl.search}`;
    fetch(backendUrl)
      .then(async (backendResponse) => {
        const text = await backendResponse.text();
        response.writeHead(backendResponse.status, {
          "Content-Type": backendResponse.headers.get("content-type") || "application/json; charset=utf-8"
        });
        response.end(text);
      })
      .catch((error) => {
        sendJson(response, 502, { error: error.message || "Failed to check Antrag availability" });
      });
    return;
  }

  if (request.method === "POST" && requestUrl.pathname === "/api/roadmap") {
    parseJsonBody(request)
      .then(async (body) => {
        const backendUrl = `${(process.env.BACKEND_API_BASE || "http://127.0.0.1:8000").replace(/\/+$/, "")}/api/roadmap`;
        const backendResponse = await fetch(backendUrl, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(body)
        });
        const text = await backendResponse.text();
        response.writeHead(backendResponse.status, {
          "Content-Type": backendResponse.headers.get("content-type") || "application/json; charset=utf-8"
        });
        response.end(text);
      })
      .catch((error) => {
        sendJson(response, 502, { error: error.message || "Failed to contact roadmap backend" });
      });
    return;
  }

  if (request.method === "POST" && requestUrl.pathname === "/api/chat") {
    parseJsonBody(request)
      .then(async (body) => {
        const message = typeof body?.message === "string" ? body.message.trim() : "";
        if (!message) {
          sendJson(response, 400, { error: "Missing 'message' in request body" });
          return;
        }
        const history = Array.isArray(body?.history) ? body.history : [];

        response.writeHead(200, {
          "Content-Type": "text/event-stream; charset=utf-8",
          "Cache-Control": "no-cache, no-transform",
          Connection: "keep-alive",
          "X-Accel-Buffering": "no"
        });

        try {
          await streamChat({ message, history }, response);
        } catch (error) {
          // Best-effort error event. Client may have already closed the connection.
          try {
            response.write(`data: ${JSON.stringify({ type: "error", message: error.message || "Chat request failed" })}\n\n`);
          } catch (_) {
            /* ignored */
          }
        } finally {
          response.end();
        }
      })
      .catch((error) => {
        sendJson(response, 400, { error: error.message || "Invalid chat request" });
      });

    return;
  }

  if (request.method === "POST" && requestUrl.pathname === "/api/save-to-database") {
    parseJsonBody(request)
      .then(async (body) => {
        const resultId = body?.resultId;
        const fallbackAssessment = body?.assessment;

        if (!resultId && !fallbackAssessment) {
          sendJson(response, 400, { error: "Provide resultId or assessment in request body" });
          return;
        }

        const result = resultId ? processedResults.get(resultId) : null;

        const payloadToPersist = {
          resultId: resultId || generateResultId(),
          createdAt: result?.createdAt || new Date().toISOString(),
          categoryCode: result?.categoryCode || body?.categoryCode || null,
          categoryName: result?.categoryName || body?.categoryName || null,
          sourceName: result?.sourceName || body?.sourceName || "manual_payload",
          assessment: result?.assessment || fallbackAssessment
        };

        const saveOutcome = await forwardToExternalDatabase(payloadToPersist);

        sendJson(response, 200, {
          success: true,
          ...saveOutcome
        });
      })
      .catch((error) => {
        sendJson(response, 500, { error: error.message || "Failed to save assessment" });
      });

    return;
  }

  // Route aliases:
  //   "/"          -> landing.html (marketing front door)
  //   "/app"       -> index.html   (document review dashboard)
  //   "/app/"      -> index.html
  // All other paths fall through to static files under PUBLIC_DIR.
  const routeAliases = {
    "/": "landing.html",
    "/app": "index.html",
    "/app/": "index.html",
  };
  const aliased = routeAliases[requestUrl.pathname];
  const requestedPath = aliased || requestUrl.pathname.slice(1);
  const staticFilePath = path.join(PUBLIC_DIR, requestedPath);

  if (!staticFilePath.startsWith(PUBLIC_DIR)) {
    sendJson(response, 403, { error: "Forbidden" });
    return;
  }

  sendFile(response, staticFilePath);
});

server.on("error", (error) => {
  if (error.code === "EADDRINUSE") {
    console.error(`Port ${PORT} is already in use. Stop the running instance or start with another port (e.g. PORT=3001 npm start).`);
    process.exit(1);
  }

  console.error("Server failed to start:", error);
  process.exit(1);
});

server.listen(PORT, () => {
  console.log(`JSON viewer running at http://localhost:${PORT}`);
});
