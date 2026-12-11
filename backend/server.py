"""Zero-dependency HTTP REST + Static File Server for VeloraCart E-Commerce Voice Agent."""

from __future__ import annotations

import json
import mimetypes
import re
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any
from urllib.parse import parse_qs, urlparse

from backend.call_manager import CallManager
from backend.config import BASE_DIR, get_audio_dir, get_setting, load_rules, save_rules
from backend.db import Database
from backend.qualification import evaluate_lead

FRONTEND_DIR = BASE_DIR / "frontend"


class AppContext:
    def __init__(self, db: Database | None = None) -> None:
        self.db = db or Database()
        self.manager = CallManager(self.db)


def make_handler(ctx: AppContext):
    class VoiceAgentHandler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, format: str, *args: Any) -> None:
            return

        def _send_json(self, payload: Any, status: int = 200) -> None:
            body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Access-Control-Allow-Methods", "GET, POST, PUT, OPTIONS")
            self.send_header("Access-Control-Allow-Headers", "Content-Type")
            self.end_headers()
            self.wfile.write(body)

        def _send_text(self, text: str, content_type: str = "text/plain; charset=utf-8", status: int = 200, filename: str | None = None) -> None:
            body = text.encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            if filename:
                self.send_header("Content-Disposition", f'attachment; filename="{filename}"')
            self.end_headers()
            self.wfile.write(body)

        def _send_bytes(self, data: bytes, content_type: str, status: int = 200) -> None:
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def _read_json(self) -> dict[str, Any]:
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length) if length > 0 else b"{}"
            return json.loads(raw.decode("utf-8"))

        def do_OPTIONS(self) -> None:
            self.send_response(HTTPStatus.NO_CONTENT)
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Access-Control-Allow-Methods", "GET, POST, PUT, OPTIONS")
            self.send_header("Access-Control-Allow-Headers", "Content-Type")
            self.send_header("Content-Length", "0")
            self.end_headers()

        def do_GET(self) -> None:
            parsed = urlparse(self.path)
            path = parsed.path
            qs = parse_qs(parsed.query)

            try:
                if path == "/api/health":
                    self._send_json({"status": "ok", "store": "VeloraCart", "languages": ["en", "ta", "hi"]})
                    return

                if path == "/api/analytics":
                    self._send_json(ctx.db.get_analytics())
                    return

                if path == "/api/calls":
                    calls = ctx.db.list_calls(
                        status=qs.get("status", [None])[0],
                        qualification_status=qs.get("qualification_status", [None])[0],
                        direction=qs.get("direction", [None])[0],
                        search=qs.get("search", [None])[0],
                    )
                    self._send_json({"calls": calls})
                    return

                if path == "/api/calls/export.csv":
                    self._send_text(ctx.db.export_calls_csv(), "text/csv; charset=utf-8", filename="veloracart_call_analytics.csv")
                    return

                if path == "/api/calls/export.json":
                    calls = ctx.db.list_calls(limit=1000)
                    self._send_text(
                        json.dumps({"calls": calls, "analytics": ctx.db.get_analytics()}, indent=2, ensure_ascii=False),
                        "application/json; charset=utf-8",
                        filename="veloracart_call_analytics.json",
                    )
                    return

                m_call = re.fullmatch(r"/api/calls/([A-Za-z0-9_-]+)", path)
                if m_call:
                    call = ctx.db.get_call(m_call.group(1))
                    if not call:
                        self._send_json({"error": "Call not found"}, 404)
                        return
                    self._send_json(call)
                    return

                m_audio = re.fullmatch(r"/api/calls/([A-Za-z0-9_-]+)/audio", path)
                if m_audio:
                    call = ctx.db.get_call(m_audio.group(1))
                    if not call or not call.get("audio_filename"):
                        self._send_json({"error": "Audio recording not available"}, 404)
                        return
                    audio_path = get_audio_dir() / call["audio_filename"]
                    if not audio_path.exists():
                        self._send_json({"error": "Audio file missing"}, 404)
                        return
                    ctype, _ = mimetypes.guess_type(str(audio_path))
                    self._send_bytes(audio_path.read_bytes(), ctype or "audio/webm")
                    return

                if path == "/api/rules":
                    self._send_json(load_rules())
                    return

                if path == "/api/scenarios":
                    from tests.scenarios_data import SCENARIOS
                    self._send_json({"scenarios": SCENARIOS})
                    return

                self._serve_static(path)
            except Exception as exc:
                self._send_json({"error": str(exc)}, 500)

        def do_POST(self) -> None:
            parsed = urlparse(self.path)
            path = parsed.path

            try:
                if path == "/api/calls/start":
                    body = self._read_json()
                    call = ctx.manager.start_call(
                        direction=body.get("direction", "inbound"),
                        customer_phone=body.get("customer_phone", "+91-9876543210"),
                        language=body.get("language", "en"),
                        recording_permitted=bool(body.get("recording_permitted", False)),
                        customer_name=body.get("customer_name"),
                    )
                    self._send_json(call, 201)
                    return

                m_turn = re.fullmatch(r"/api/calls/([A-Za-z0-9_-]+)/turn", path)
                if m_turn:
                    body = self._read_json()
                    call = ctx.manager.process_customer_turn(
                        call_id=m_turn.group(1),
                        text=str(body.get("text", "")),
                        interrupted=bool(body.get("interrupted", False)),
                        duration_sec=body.get("duration_sec"),
                    )
                    self._send_json(call)
                    return

                m_silence = re.fullmatch(r"/api/calls/([A-Za-z0-9_-]+)/silence", path)
                if m_silence:
                    body = self._read_json()
                    call = ctx.manager.handle_silence(
                        call_id=m_silence.group(1),
                        silence_seconds=int(body.get("silence_seconds", 8)),
                        duration_sec=body.get("duration_sec"),
                    )
                    self._send_json(call)
                    return

                m_end = re.fullmatch(r"/api/calls/([A-Za-z0-9_-]+)/end", path)
                if m_end:
                    body = self._read_json()
                    call = ctx.manager.end_call(
                        call_id=m_end.group(1),
                        status=body.get("status", "completed"),
                        failure_reason=body.get("failure_reason"),
                        duration_sec=body.get("duration_sec"),
                    )
                    self._send_json(call)
                    return

                m_audio = re.fullmatch(r"/api/calls/([A-Za-z0-9_-]+)/audio", path)
                if m_audio:
                    call_id = m_audio.group(1)
                    call = ctx.db.get_call(call_id)
                    if not call:
                        self._send_json({"error": "Call not found"}, 404)
                        return
                    if not call.get("recording_permitted"):
                        self._send_json({"error": "Recording consent not granted"}, 403)
                        return
                    length = int(self.headers.get("Content-Length", "0"))
                    raw_audio = self.rfile.read(length)
                    ext = ".wav" if "wav" in self.headers.get("Content-Type", "") else ".webm"
                    fname = f"{call_id}{ext}"
                    (get_audio_dir() / fname).write_bytes(raw_audio)
                    updated = ctx.db.update_call(call_id, audio_filename=fname)
                    self._send_json({"saved": True, "audio_filename": fname, "call": updated})
                    return

                if path == "/api/scenarios/run":
                    body = self._read_json()
                    from tests.scenario_runner import run_all_scenarios, run_scenario_by_id
                    scenario_id = body.get("scenario_id")
                    res = run_scenario_by_id(scenario_id, ctx.manager) if scenario_id else run_all_scenarios(ctx.manager)
                    self._send_json(res)
                    return

                self._send_json({"error": "Endpoint not found"}, 404)
            except ValueError as exc:
                self._send_json({"error": str(exc)}, 400)
            except Exception as exc:
                self._send_json({"error": str(exc)}, 500)

        def do_PUT(self) -> None:
            parsed = urlparse(self.path)
            if parsed.path == "/api/rules":
                try:
                    new_rules = self._read_json()
                    saved = save_rules(new_rules)
                    for c in ctx.db.list_calls(limit=500):
                        if c["status"] != "failed":
                            ev = evaluate_lead(c.get("lead") or {}, call_status=c["status"])
                            ctx.db.update_call(
                                c["id"],
                                qualification_status=ev["qualification_status"],
                                qualification_score=ev["qualification_score"],
                                next_action=ev["next_action"],
                            )
                    self._send_json(saved)
                except Exception as exc:
                    self._send_json({"error": str(exc)}, 400)
                return
            self._send_json({"error": "Endpoint not found"}, 404)

        def _serve_static(self, req_path: str) -> None:
            rel = "index.html" if req_path in ("/", "/index.html") else req_path.lstrip("/")
            if req_path.startswith("/report/") or req_path.startswith("/call/"):
                rel = "index.html"
            target = (FRONTEND_DIR / rel).resolve()
            if not str(target).startswith(str(FRONTEND_DIR.resolve())) or not target.exists() or not target.is_file():
                self._send_json({"error": "Not found"}, 404)
                return
            ctype, _ = mimetypes.guess_type(str(target))
            self._send_bytes(target.read_bytes(), ctype or "application/octet-stream")

    return VoiceAgentHandler


def run_server(host: str | None = None, port: int | None = None) -> None:
    bind_host = host or get_setting("HOST", "0.0.0.0")
    bind_port = port or int(get_setting("PORT", "8000"))
    ctx = AppContext()
    server = ThreadingHTTPServer((bind_host, bind_port), make_handler(ctx))
    print(f"VeloraCart Voice Shopping Concierge running on http://localhost:{bind_port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down VeloraCart server...")
        server.server_close()
