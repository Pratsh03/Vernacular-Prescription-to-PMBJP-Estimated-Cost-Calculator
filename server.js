"use strict";

const http = require("node:http");
const fs = require("node:fs");
const path = require("node:path");
const { spawn, execFileSync } = require("node:child_process");

const ROOT_DIR = __dirname;
const STATIC_DIR = path.join(ROOT_DIR, "app", "static");

const PORT = Number(process.env.PORT || 3000);
const HOST = process.env.HOST || (process.env.PORT ? "0.0.0.0" : "127.0.0.1");
const BACKEND_HOST = process.env.BACKEND_HOST || "127.0.0.1";
const BACKEND_PORT = Number(process.env.BACKEND_PORT || 8001);

const MIME_TYPES = {
  ".html": "text/html; charset=utf-8",
  ".js": "application/javascript; charset=utf-8",
  ".css": "text/css; charset=utf-8",
  ".json": "application/json; charset=utf-8",
  ".svg": "image/svg+xml",
  ".png": "image/png",
  ".jpg": "image/jpeg",
  ".jpeg": "image/jpeg",
  ".ico": "image/x-icon",
  ".csv": "text/csv; charset=utf-8",
};

let backendProc = null;
let shuttingDown = false;
let ocrWorkerPromise = null;

function isNodeOcrAvailable() {
  try {
    require.resolve("tesseract.js");
    return true;
  } catch {
    return false;
  }
}

async function getOcrWorker() {
  if (!ocrWorkerPromise) {
    const { createWorker } = require("tesseract.js");
    ocrWorkerPromise = createWorker("eng").catch((err) => {
      ocrWorkerPromise = null;
      throw err;
    });
  }
  return ocrWorkerPromise;
}

function readRequestBody(req, maxBytes = 8 * 1024 * 1024) {
  return new Promise((resolve, reject) => {
    const chunks = [];
    let total = 0;
    req.on("data", (chunk) => {
      total += chunk.length;
      if (total > maxBytes) {
        req.destroy();
        reject(Object.assign(new Error("Image is larger than 8 MB."), { statusCode: 413 }));
        return;
      }
      chunks.push(chunk);
    });
    req.on("end", () => resolve(Buffer.concat(chunks)));
    req.on("error", reject);
  });
}

function extractMultipartFile(bodyBuf, contentType) {
  const match = /boundary=(?:"([^"]+)"|([^;\s]+))/i.exec(contentType || "");
  if (!match) return null;
  const boundary = match[1] || match[2];
  const sep = Buffer.from(`--${boundary}`);
  let pos = bodyBuf.indexOf(sep);
  while (pos !== -1) {
    const headerStart = pos + sep.length + 2; // skip \r\n
    const nextPos = bodyBuf.indexOf(sep, headerStart);
    if (nextPos === -1) break;
    const part = bodyBuf.subarray(headerStart, nextPos - 2); // strip trailing \r\n
    const headerEnd = part.indexOf(Buffer.from("\r\n\r\n"));
    if (headerEnd !== -1) {
      const headersText = part.subarray(0, headerEnd).toString("utf8");
      if (/filename=/i.test(headersText)) {
        const fileNameMatch = /filename="([^"]*)"/i.exec(headersText);
        return {
          filename: fileNameMatch ? fileNameMatch[1] : "upload.png",
          data: part.subarray(headerEnd + 4),
        };
      }
    }
    pos = nextPos;
  }
  return null;
}

function backendRequest(method, reqPath, bodyObj = null) {
  return new Promise((resolve, reject) => {
    const payload = bodyObj ? Buffer.from(JSON.stringify(bodyObj), "utf8") : null;
    const headers = payload
      ? { "Content-Type": "application/json", "Content-Length": payload.length }
      : {};
    const req = http.request(
      { hostname: BACKEND_HOST, port: BACKEND_PORT, path: reqPath, method, headers },
      (res) => {
        const chunks = [];
        res.on("data", (c) => chunks.push(c));
        res.on("end", () => {
          resolve({ statusCode: res.statusCode || 500, body: Buffer.concat(chunks).toString("utf8") });
        });
      },
    );
    req.on("error", reject);
    if (payload) req.write(payload);
    req.end();
  });
}

async function handleHealthProxy(res) {
  try {
    const r = await backendRequest("GET", "/api/health");
    let data = JSON.parse(r.body);
    if (!data.ocr?.available && isNodeOcrAvailable()) {
      data.ocr = { available: true, provider: "tesseract.js", version: "ready" };
    }
    const out = Buffer.from(JSON.stringify(data), "utf8");
    res.writeHead(r.statusCode, { "Content-Type": "application/json; charset=utf-8", "Content-Length": out.length });
    res.end(out);
  } catch (err) {
    res.writeHead(502, { "Content-Type": "application/json; charset=utf-8" });
    res.end(JSON.stringify({ detail: "Backend API is unreachable.", error: err.message }));
  }
}

function backendBinaryPost(reqPath, contentType, bodyBuf) {
  return new Promise((resolve, reject) => {
    const req = http.request(
      {
        hostname: BACKEND_HOST,
        port: BACKEND_PORT,
        path: reqPath,
        method: "POST",
        headers: { "Content-Type": contentType, "Content-Length": bodyBuf.length },
        timeout: 8000,
      },
      (res) => {
        const chunks = [];
        res.on("data", (c) => chunks.push(c));
        res.on("end", () => resolve({ statusCode: res.statusCode || 500, body: Buffer.concat(chunks) }));
      },
    );
    req.on("error", reject);
    req.on("timeout", () => {
      req.destroy();
      reject(new Error("Preprocess timeout"));
    });
    req.write(bodyBuf);
    req.end();
  });
}

async function handleExtractUpload(req, res) {
  try {
    const healthRes = await backendRequest("GET", "/api/health").catch(() => null);
    const health = healthRes ? JSON.parse(healthRes.body) : null;
    if (health?.ocr?.available) {
      proxyToBackend(req, res);
      return;
    }
    if (!isNodeOcrAvailable()) {
      proxyToBackend(req, res);
      return;
    }

    const rawBody = await readRequestBody(req);
    const file = extractMultipartFile(rawBody, req.headers["content-type"]);
    if (!file || !file.data.length) {
      res.writeHead(400, { "Content-Type": "application/json; charset=utf-8" });
      res.end(JSON.stringify({ detail: "The uploaded file is empty." }));
      return;
    }

    // Enhance image in memory via Pillow (orient, autocontrast, upscale) for sharper tesseract.js OCR.
    let ocrInput = file.data;
    try {
      const prep = await backendBinaryPost("/api/ocr-preprocess", req.headers["content-type"], rawBody);
      if (prep.statusCode === 200 && prep.body.length > 0) {
        ocrInput = prep.body;
      }
    } catch {
      /* fall back to original image bytes */
    }

    const worker = await getOcrWorker();
    const { data: ocrResult } = await worker.recognize(ocrInput);
    const rawText = (ocrResult?.text || "").trim();
    if (!rawText) {
      res.writeHead(422, { "Content-Type": "application/json; charset=utf-8" });
      res.end(JSON.stringify({
        detail: "No readable text was found in this image. Try a clearer photo or type the medicines.",
      }));
      return;
    }

    const parsedRes = await backendRequest("POST", "/api/extract-text", { text: rawText });
    const parsedJson = JSON.parse(parsedRes.body);
    parsedJson.source = file.filename || "upload";
    parsedJson.provider = "tesseract.js";
    if (!parsedJson.items || !parsedJson.items.length) {
      // Fall back to returning raw non-empty lines if strict parser found 0 items,
      // so the user can still review/edit them in Step 2 instead of hitting a dead end.
      const fallbackLines = rawText
        .split(/\r?\n/)
        .map((l) => l.trim())
        .filter((l) => l.length >= 3 && /[a-zA-Z]{3}/.test(l))
        .slice(0, 15)
        .map((l) => ({ medicine_name: l.slice(0, 120), strength: "", quantity: 1 }));
      if (fallbackLines.length) {
        parsedJson.items = fallbackLines;
        parsedJson.count = fallbackLines.length;
      }
    }
    const out = Buffer.from(JSON.stringify(parsedJson), "utf8");
    res.writeHead(200, { "Content-Type": "application/json; charset=utf-8", "Content-Length": out.length });
    res.end(out);
  } catch (err) {
    const code = err.statusCode || 422;
    res.writeHead(code, { "Content-Type": "application/json; charset=utf-8" });
    res.end(JSON.stringify({ detail: err.message || "Could not process the prescription image." }));
  }
}

function resolvePythonExecutable() {
  const candidates = process.platform === "win32"
    ? [
        path.join(ROOT_DIR, ".venv-win", "Scripts", "python.exe"),
        path.join(ROOT_DIR, ".venv", "Scripts", "python.exe"),
        "python",
      ]
    : [
        path.join(ROOT_DIR, ".venv", "bin", "python"),
        "python3",
        "python",
      ];

  for (const candidate of candidates) {
    if (candidate !== "python" && candidate !== "python3" && !fs.existsSync(candidate)) {
      continue;
    }
    try {
      execFileSync(candidate, ["-c", "import fastapi, uvicorn"], {
        cwd: ROOT_DIR,
        stdio: "ignore",
        windowsHide: true,
        timeout: 4000,
      });
      return candidate;
    } catch {
      /* try next Python candidate */
    }
  }
  return "python";
}

function checkBackendHealth() {
  return new Promise((resolve) => {
    const req = http.get(
      {
        hostname: BACKEND_HOST,
        port: BACKEND_PORT,
        path: "/api/health",
        timeout: 1500,
      },
      (res) => {
        res.resume();
        resolve(res.statusCode >= 200 && res.statusCode < 500);
      },
    );
    req.on("error", () => resolve(false));
    req.on("timeout", () => {
      req.destroy();
      resolve(false);
    });
  });
}

async function ensureBackendRunning() {
  if (process.env.NO_SPAWN_BACKEND === "1") {
    return;
  }
  const alreadyUp = await checkBackendHealth();
  if (alreadyUp) {
    console.log(`[node] FastAPI backend already running at http://${BACKEND_HOST}:${BACKEND_PORT}`);
    return;
  }

  const pythonCmd = resolvePythonExecutable();
  console.log(`[node] Starting FastAPI backend (${pythonCmd}) on ${BACKEND_HOST}:${BACKEND_PORT}...`);

  backendProc = spawn(
    pythonCmd,
    ["-m", "uvicorn", "app.main:app", "--host", BACKEND_HOST, "--port", String(BACKEND_PORT)],
    {
      cwd: ROOT_DIR,
      stdio: ["ignore", "pipe", "pipe"],
      windowsHide: true,
    },
  );

  backendProc.stdout.on("data", (chunk) => {
    process.stdout.write(`[api] ${chunk}`);
  });
  backendProc.stderr.on("data", (chunk) => {
    process.stderr.write(`[api] ${chunk}`);
  });
  backendProc.on("exit", (code, signal) => {
    if (!shuttingDown) {
      console.error(`[node] FastAPI backend exited unexpectedly (code=${code}, signal=${signal})`);
    }
    backendProc = null;
  });

  const deadline = Date.now() + 20000;
  while (Date.now() < deadline) {
    if (await checkBackendHealth()) {
      console.log("[node] FastAPI backend is ready.");
      return;
    }
    await new Promise((r) => setTimeout(r, 300));
  }
  console.warn("[node] FastAPI backend did not respond within 20s; continuing to proxy requests.");
}

function proxyToBackend(req, res) {
  const headers = { ...req.headers, host: `${BACKEND_HOST}:${BACKEND_PORT}` };
  const proxyReq = http.request(
    {
      hostname: BACKEND_HOST,
      port: BACKEND_PORT,
      path: req.url,
      method: req.method,
      headers,
    },
    (proxyRes) => {
      res.writeHead(proxyRes.statusCode || 502, proxyRes.headers);
      proxyRes.pipe(res, { end: true });
    },
  );

  proxyReq.on("error", (err) => {
    if (!res.headersSent) {
      res.writeHead(502, { "Content-Type": "application/json; charset=utf-8" });
    }
    res.end(
      JSON.stringify({
        detail: "Backend API is unreachable. Ensure Python FastAPI dependencies are installed.",
        error: err.message,
      }),
    );
  });

  req.pipe(proxyReq, { end: true });
}

function serveStaticFile(reqPath, res) {
  let relPath = reqPath === "/" ? "index.html" : reqPath.replace(/^\/static\//, "");
  relPath = decodeURIComponent(relPath.split("?")[0]).replace(/^\/+/, "");
  const fullPath = path.resolve(STATIC_DIR, relPath);

  if (!fullPath.startsWith(path.resolve(STATIC_DIR))) {
    res.writeHead(403, { "Content-Type": "text/plain; charset=utf-8" });
    res.end("Forbidden");
    return;
  }

  fs.readFile(fullPath, (err, content) => {
    if (err) {
      if (err.code === "ENOENT") {
        res.writeHead(404, { "Content-Type": "text/plain; charset=utf-8" });
        res.end("Not found");
        return;
      }
      res.writeHead(500, { "Content-Type": "text/plain; charset=utf-8" });
      res.end("Internal server error");
      return;
    }

    const ext = path.extname(fullPath).toLowerCase();
    res.writeHead(200, {
      "Content-Type": MIME_TYPES[ext] || "application/octet-stream",
      "Cache-Control": "no-store",
    });
    res.end(content);
  });
}

const server = http.createServer((req, res) => {
  const urlPath = (req.url || "/").split("?")[0];

  if (urlPath === "/api/health" && req.method === "GET") {
    handleHealthProxy(res);
    return;
  }

  if (urlPath === "/api/extract" && req.method === "POST") {
    handleExtractUpload(req, res);
    return;
  }

  if (urlPath.startsWith("/api/") || urlPath === "/docs" || urlPath === "/openapi.json" || urlPath === "/redoc") {
    proxyToBackend(req, res);
    return;
  }

  if (urlPath === "/favicon.ico") {
    res.writeHead(204);
    res.end();
    return;
  }

  if (urlPath === "/" || urlPath.startsWith("/static/")) {
    serveStaticFile(urlPath, res);
    return;
  }

  res.writeHead(404, { "Content-Type": "text/plain; charset=utf-8" });
  res.end("Not found");
});

function shutdown() {
  if (shuttingDown) return;
  shuttingDown = true;
  if (ocrWorkerPromise) {
    ocrWorkerPromise.then((w) => w.terminate()).catch(() => {});
  }
  if (backendProc) {
    try {
      backendProc.kill();
    } catch {
      /* ignore */
    }
  }
  server.close(() => process.exit(0));
  setTimeout(() => process.exit(0), 2000).unref();
}

process.on("SIGINT", shutdown);
process.on("SIGTERM", shutdown);

ensureBackendRunning().then(() => {
  const startServer = (port) => {
    server.once("error", (err) => {
      if (err.code === "EADDRINUSE" && !process.env.PORT && port < PORT + 10) {
        console.warn(`[node] Port ${port} is already in use; trying ${port + 1}...`);
        startServer(port + 1);
        return;
      }
      console.error("[node] Server failed to start:", err.message);
      shutdown();
    });
    server.listen(port, HOST, () => {
      console.log(`[node] Jan Aushadhi Cost Estimator running at http://${HOST}:${port}`);
    });
  };
  startServer(PORT);
});
