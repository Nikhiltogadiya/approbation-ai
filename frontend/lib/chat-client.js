// Streams a chat request to the FastAPI backend and pipes the SSE bytes
// through to the browser's response object unchanged.

const BACKEND_API_BASE = process.env.BACKEND_API_BASE || "http://127.0.0.1:8000";

async function streamChat({ message, history }, clientResponse) {
  const backendUrl = `${BACKEND_API_BASE.replace(/\/+$/, "")}/api/chat`;

  const backendResponse = await fetch(backendUrl, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Accept: "text/event-stream"
    },
    body: JSON.stringify({ message, history })
  });

  if (!backendResponse.ok || !backendResponse.body) {
    const errorText = await backendResponse.text().catch(() => "");
    throw new Error(
      `Chat backend returned ${backendResponse.status}: ${errorText || backendResponse.statusText}`
    );
  }

  // Pipe SSE bytes straight through. Node 18+ exposes backendResponse.body as a
  // ReadableStream; we read chunks and write them to the HTTP response.
  const reader = backendResponse.body.getReader();
  try {
    while (true) {
      const { value, done } = await reader.read();
      if (done) break;
      if (value) {
        clientResponse.write(Buffer.from(value));
      }
    }
  } finally {
    try {
      reader.releaseLock();
    } catch (_) {
      /* ignored */
    }
  }
}

module.exports = { streamChat };
