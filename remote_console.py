#!/usr/bin/env python3
import json
import os
import pathlib
import socketserver
import sys
import urllib.request
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, HTTPServer


def load_env(env_path):
    env = {}
    if not env_path.is_file():
        raise RuntimeError(f".env file not found at {env_path}")
    for raw in env_path.read_text().splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if "=" not in line:
            continue
        key, value = line.split("=", 1)
        value = value.strip().strip('"').strip("'")
        env[key.strip()] = value
    return env


class OrgoHandler(BaseHTTPRequestHandler):
    env = load_env(pathlib.Path(__file__).resolve().parent / ".env")
    API_KEY = env.get("ORGO_API_KEY")
    COMPUTER_ID = env.get("ORGO_COMPUTER_ID")

    @classmethod
    def send_json(cls, handler, payload, status=HTTPStatus.OK):
        handler.send_response(status)
        handler.send_header("Content-Type", "application/json")
        handler.send_header("Cache-Control", "no-store")
        handler.end_headers()
        handler.wfile.write(json.dumps(payload).encode())

    def do_GET(self):
        if self.path != "/":
            self.send_error(HTTPStatus.NOT_FOUND)
            return
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Cache-Control", "no-store, no-cache, must-revalidate, max-age=0")
        self.send_header("Pragma", "no-cache")
        self.send_header("Expires", "0")
        self.end_headers()
        self.wfile.write(self.page().encode("utf-8"))

    def do_POST(self):
        length = int(self.headers.get("Content-Length", 0))
        body = self.rfile.read(length).decode()
        if self.path == "/connect":
            self.handle_connect()
        elif self.path == "/execute":
            try:
                payload = json.loads(body or "{}")
            except json.JSONDecodeError:
                self.send_json(self, {"error": "invalid json"}, HTTPStatus.BAD_REQUEST)
                return
            command = payload.get("command", "").strip()
            if not command:
                self.send_json(self, {"error": "command required"}, HTTPStatus.BAD_REQUEST)
                return
            self.handle_execute(command)
        else:
            self.send_error(HTTPStatus.NOT_FOUND)

    def handle_connect(self):
        cmd = "pwd"
        print(f"[HANDLE_CONNECT] Running command: {cmd}")
        print(f"[HANDLE_CONNECT] API_KEY exists: {bool(self.API_KEY)}, COMPUTER_ID exists: {bool(self.COMPUTER_ID)}")
        result = self.exec_remote(cmd)
        print(f"[HANDLE_CONNECT] Result: {result}")
        status = "ready" if result.get("exit_code") == 0 else "error"
        print(f"[HANDLE_CONNECT] Status: {status}, Exit code: {result.get('exit_code')}")
        self.send_json(self, {"status": status, "output": result.get("output", ""), "command": cmd})

    def handle_execute(self, command):
        result = self.exec_remote(command)
        self.send_json(self, result)

    def exec_remote(self, command):
        print(f"[EXEC_REMOTE] Command: {command}")
        print(f"[EXEC_REMOTE] API_KEY: {self.API_KEY[:20]}..." if self.API_KEY else "[EXEC_REMOTE] API_KEY: MISSING")
        print(f"[EXEC_REMOTE] COMPUTER_ID: {self.COMPUTER_ID}")
        if not self.API_KEY or not self.COMPUTER_ID:
            print("[EXEC_REMOTE] Missing credentials!")
            return {"error": "missing credentials", "exit_code": 1}
        payload = json.dumps({"command": command}).encode()
        req = urllib.request.Request(
            f"https://www.orgo.ai/api/computers/{self.COMPUTER_ID}/bash",
            data=payload,
            headers={
                "Authorization": f"Bearer {self.API_KEY}",
                "Content-Type": "application/json",
            },
        )
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                body = resp.read().decode()
        except Exception as exc:  # pragma: no cover
            return {"error": str(exc), "exit_code": 1}

        try:
            data = json.loads(body)
        except json.JSONDecodeError:
            return {"error": "invalid response", "exit_code": 1, "raw": body}

        return {
            "status": "ok",
            "command": command,
            "exit_code": data.get("exit_code"),
            "output": data.get("output", ""),
            "raw": body,
        }

    def page(self):
        return """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<title>Orgo VM console v2.2</title>
<style>
  body { font-family: system-ui, sans-serif; background:#0b1120; color:#e0e3ff; padding:2rem; }
  .panel{max-width:900px;margin:0 auto;background:#12172d;border:1px solid #1b2a4b;border-radius:12px;padding:1.5rem;box-shadow:0 15px 35px rgba(0,0,0,.45);}
  button{border:none;border-radius:999px;padding:.65rem 1.5rem;font-weight:600;letter-spacing:.04em;color:#0f1020;background:#60d6b8;cursor:pointer;transition:all 0.2s ease;}
  button:hover:not(:disabled){background:#4ec4a6;transform:translateY(-2px);box-shadow:0 4px 12px rgba(96,214,184,.3);}
  button:active:not(:disabled){transform:translateY(0);box-shadow:0 2px 6px rgba(96,214,184,.2);}
  button:disabled{opacity:.5;cursor:not-allowed;}
  .status{display:inline-flex;align-items:center;gap:.6rem;margin-left:1rem;font-size:.95rem;}
  .status span{width:10px;height:10px;border-radius:999px;display:inline-block;}
  .status .ready{background:#37d26d;} .status .error{background:#ff6154;}
  textarea{width:100%;margin-top:.75rem;font-family:monospace;font-size:.95rem;border-radius:8px;padding:.75rem;border:1px solid #1a2b4e;background:#050911;color:#f4f7ff;resize:both;overflow:auto;}
  #command{min-height:90px;max-height:120px;}
  .feedback{margin-top:1rem;background:#050911;border:1px dashed #2f3b55;padding:.85rem;border-radius:8px;white-space:pre-wrap;font-family:monospace;font-size:.9rem;min-height:250px;max-height:500px;overflow-y:auto;resize:vertical;}
  .row{display:flex;align-items:center;gap:1rem;flex-wrap:wrap;}
  .label{font-size:.85rem;text-transform:uppercase;letter-spacing:.15em;color:#8fa4ff;}
  .footer{margin-top:2rem;font-size:.75rem;color:#8fa6d8;}
  .popover{position:fixed;background:#12172d;border:1px solid #2f3b55;border-radius:8px;padding:1.5rem;box-shadow:0 10px 40px rgba(0,0,0,.6);z-index:1000;max-width:400px;max-height:500px;overflow-y:auto;}
  .popover-header{font-weight:600;color:#60d6b8;margin-bottom:1rem;font-size:1.1rem;}
  .popover-close{position:absolute;top:1rem;right:1rem;background:none;border:none;color:#8fa4ff;cursor:pointer;font-size:1.5rem;padding:0;width:24px;height:24px;}
  .popover-close:hover{color:#60d6b8;}
  .popover-command{background:#050911;border:1px solid #1a2b4e;border-radius:4px;padding:.75rem;margin:.5rem 0;font-family:monospace;font-size:.9rem;color:#60d6b8;cursor:pointer;transition:all 0.2s;}
  .popover-command:hover{background:#0f1420;border-color:#60d6b8;box-shadow:0 0 8px rgba(96,214,184,.2);}
  .popover-overlay{position:fixed;top:0;left:0;right:0;bottom:0;background:rgba(0,0,0,.5);z-index:999;display:none;}
  .popover-overlay.active{display:block;}
</style>
</head>
<body>
<div class="panel">
  <div class="row">
    <button type="button" id="connect">CONNECT to VM</button>
    <div class="status" id="status">
      <span class="error"></span>
      <strong id="status-label">disconnected</strong>
    </div>
  </div>

  <p class="label">Command input</p>
  <textarea id="command" placeholder="ls ~/openclaw"></textarea>

  <div class="row">
    <button type="button" id="execute" disabled>[EXECUTE]</button>
    <button type="button" id="cheatsheet-btn" style="margin-left:auto;">🦞 OpenClaw Cheatsheet</button>
    <span id="result" style="font-family:monospace;"></span>
  </div>

  <p class="label">VM terminal results</p>
  <div class="feedback" id="feedback">waiting for connection...</div>

  <p class="label">API feedback & errors</p>
  <div class="feedback" id="api-feedback">status: disconnected</div>

  <div class="footer">Requests run through /bash on the Orgo VM using your .env credentials. | v2.4</div>
</div>

<div class="popover-overlay" id="popover-overlay"></div>
<div class="popover" id="cheatsheet-popover" style="display:none;">
  <button class="popover-close" id="popover-close">&times;</button>
  <div class="popover-header">🦞 OpenClaw Commands</div>
  <div id="commands-list"></div>
</div>
<script>
  const statusLabel = document.getElementById("status-label");
  const statusDot = document.querySelector(".status span");
  const feedback = document.getElementById("feedback");
  const apiFeedback = document.getElementById("api-feedback");
  const executeBtn = document.getElementById("execute");
  const connectBtn = document.getElementById("connect");
  const commandInput = document.getElementById("command");
  const resultSpan = document.getElementById("result");
  const cheatsheetBtn = document.getElementById("cheatsheet-btn");
  const popover = document.getElementById("cheatsheet-popover");
  const overlay = document.getElementById("popover-overlay");
  const closeBtn = document.getElementById("popover-close");
  const commandsList = document.getElementById("commands-list");

  const openclawCommands = [
    "openclaw status",
    "openclaw health",
    "openclaw doctor",
    "openclaw configure",
    "openclaw dashboard",
    "openclaw gateway",
    "openclaw agent",
    "openclaw models",
    "openclaw devices",
    "openclaw skills",
    "openclaw channels",
    "openclaw message send",
    "openclaw memory",
    "openclaw logs",
    "openclaw update"
  ];

  function showFeedback(lines) { feedback.innerText = lines.filter(Boolean).join(String.fromCharCode(10)); }
  function showApiFeedback(lines) { apiFeedback.innerText = lines.filter(Boolean).join(String.fromCharCode(10)); }

  async function request(path, body = {}) {
    console.log("[REQUEST] Starting fetch to:", path, "Body:", body);
    try {
      const resp = await fetch(path, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
      });
      console.log("[RESPONSE] Status:", resp.status, "OK:", resp.ok);
      const data = await resp.json();
      console.log("[DATA] Parsed JSON:", data);
      return data;
    } catch (e) {
      console.error("[FETCH ERROR]", e);
      throw e;
    }
  }

  async function connectVm() {
    console.log("[CONNECT] Starting connection attempt");
    connectBtn.disabled = true;
    statusLabel.textContent = "connecting...";
    statusDot.className = "error";
    showApiFeedback(["checking VM status..."]);
    try {
      console.log("[CONNECT] Sending request to /connect");
      const data = await request("/connect");
      console.log("[CONNECT] Received response:", data);
      if (data.status === "ready") {
        console.log("[CONNECT] Status is ready - enabling execute button");
        statusLabel.textContent = "ready";
        statusDot.className = "ready";
        showApiFeedback([
          "✓ VM connection successful",
          "Status: ready",
          "Command: " + (data.command || "pwd"),
          data.output ? "Output: " + data.output : "No output reported",
        ]);
        executeBtn.disabled = false;
      } else {
        console.log("[CONNECT] Status is not ready. Status:", data.status, "Error:", data.error);
        statusLabel.textContent = "error";
        statusDot.className = "error";
        showApiFeedback([
          "✗ Connection failed",
          "Error: " + (data.error || "Unknown error"),
          data.raw ? "Details: " + data.raw : "",
        ]);
      }
    } catch (err) {
      console.error("[CONNECT ERROR]", err);
      statusLabel.textContent = "error";
      statusDot.className = "error";
      showApiFeedback(["✗ Connect request failed", err.toString()]);
    } finally {
      console.log("[CONNECT] Finished - re-enabling button");
      connectBtn.disabled = false;
    }
  }

  async function executeCmd() {
    const command = commandInput.value.trim();
    console.log("[EXECUTE] Command input:", command);
    if (!command) {
      console.log("[EXECUTE] Command is empty, aborting");
      return;
    }
    executeBtn.disabled = true;
    showFeedback(["$ " + command, "running..."]);
    showApiFeedback(["executing command..."]);
    try {
      const payload = { command };
      console.log("[EXECUTE] Sending request with payload:", payload);
      const response = await request("/execute", payload);
      console.log("[EXECUTE] Received response:", response);
      const output = response.output || "";
      const exitCode = response.exit_code;
      resultSpan.textContent = "exit " + exitCode;
      showFeedback([
        "$ " + command,
        output || "(no output)",
      ]);
      showApiFeedback([
        "Exit code: " + exitCode + (exitCode === 0 ? " ✓" : " ✗"),
        response.status || "ok",
        response.error ? "Error: " + response.error : "",
      ]);
      if (exitCode === 0) {
        console.log("[EXECUTE] Exit code 0 - command succeeded");
        statusLabel.textContent = "ready";
        statusDot.className = "ready";
      } else {
        console.log("[EXECUTE] Exit code " + exitCode + " - command failed");
        statusLabel.textContent = "error";
        statusDot.className = "error";
      }
    } catch (error) {
      console.error("[EXECUTE ERROR]", error);
      showFeedback(["$ " + command, "Error executing command"]);
      showApiFeedback(["✗ Request failed", error.toString()]);
      statusLabel.textContent = "error";
      statusDot.className = "error";
    } finally {
      executeBtn.disabled = false;
    }
  }

  function showCheatsheet() {
    commandsList.innerHTML = openclawCommands.map(cmd =>
      `<div class="popover-command" data-cmd="${cmd}">${cmd}</div>`
    ).join('');
    popover.style.display = "block";
    overlay.classList.add("active");
    document.querySelectorAll(".popover-command").forEach(el => {
      el.addEventListener("click", () => {
        const cmd = el.getAttribute("data-cmd");
        commandInput.value = cmd;
        closeCheatsheet();
        commandInput.focus();
      });
    });
  }

  function closeCheatsheet() {
    popover.style.display = "none";
    overlay.classList.remove("active");
  }

  if (connectBtn) connectBtn.addEventListener("click", connectVm);
  if (executeBtn) executeBtn.addEventListener("click", executeCmd);
  if (cheatsheetBtn) cheatsheetBtn.addEventListener("click", showCheatsheet);
  if (closeBtn) closeBtn.addEventListener("click", closeCheatsheet);
  if (overlay) overlay.addEventListener("click", closeCheatsheet);

  console.log("=== Page Loaded ===");
  console.log("Button state:", {
    connectBtnExists: !!connectBtn,
    connectBtnDisabled: connectBtn?.disabled,
    executeBtnExists: !!executeBtn,
    statusLabelExists: !!statusLabel,
    feedbackExists: !!feedback
  });
  console.log("connectVm function:", typeof connectVm);
  console.log("executeCmd function:", typeof executeCmd);
</script>
</body>
</html>"""


def run_server(port=8000):
    server = HTTPServer(("localhost", port), OrgoHandler)
    print(f"Serving on http://localhost:{port}/")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nshutting down")
        server.server_close()


if __name__ == "__main__":
    run_server()
