"""Serve the React dashboard and the local compiler API on one HTTP origin."""

from collections import OrderedDict
from dataclasses import asdict
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import logging
import mimetypes
from pathlib import Path
import re
from threading import BoundedSemaphore, Lock
from time import perf_counter
from urllib.parse import urlsplit
from uuid import uuid4

from mini_c import __version__
from mini_c.dashboard import EXAMPLES, MAX_DOCUMENT_BYTES, DashboardSession, dashboard_compilation_data, json_text
from mini_c.tac_vm import ExecutionLimits


STATIC_DIRECTORY = Path(__file__).with_name("dashboard_static")
DEFAULT_LIMITS = ExecutionLimits(max_output_chars=100_000)
LIMIT_CAPS = {
    "max_steps": 1_000_000,
    "max_call_depth": 2000,
    "max_memory_words": 1_048_576,
    "max_output_chars": 1_000_000,
    "max_input_line_length": 65_536,
}
MAX_REQUEST_BYTES = 2 * 1024 * 1024
MAX_COMPILATIONS = 12
MAX_EXECUTIONS = 24
ARTIFACT_ROUTE = re.compile(r"/api/compilations/([a-f0-9]{32})/artifacts/([a-z_.]+)")
EXECUTION_ROUTE = re.compile(r"/api/executions/([a-f0-9]{32})(/stop)?")


class RequestError(Exception):
    def __init__(self, status, message):
        super().__init__(message)
        self.status = status


class DashboardAPI:
    def __init__(self):
        self.compilations = OrderedDict()
        self.executions = OrderedDict()
        self.lock = Lock()
        self.compile_slots = BoundedSemaphore(2)

    @staticmethod
    def examples():
        return {
            "version": __version__,
            "max_document_bytes": MAX_DOCUMENT_BYTES,
            "limits": asdict(DEFAULT_LIMITS),
            "limit_caps": LIMIT_CAPS,
            "examples": [
                {"name": name, "source": source, "input": input_text}
                for name, (source, input_text) in EXAMPLES.items()
            ],
        }

    def compile(self, data):
        source = data.get("source")
        if not isinstance(source, str):
            raise ValueError("Source must be text.")
        if not self.compile_slots.acquire(blocking=False):
            raise RequestError(HTTPStatus.SERVICE_UNAVAILABLE, "The compiler is busy. Try again in a moment.")
        try:
            workspace = DashboardSession(source)
            start = perf_counter()
            compilation = workspace.compile()
            elapsed_ms = round((perf_counter() - start) * 1000, 2)
        finally:
            self.compile_slots.release()
        identifier = uuid4().hex
        scopes = []
        if compilation.semantic_result is not None:
            scopes = [
                {"id": scope.scope_id, "parent_id": scope.parent_id, "kind": scope.kind.value,
                 "depth": scope.level, "symbols": [symbol.symbol_id for symbol in scope.symbols.values()]}
                for scope in compilation.semantic_result.symbol_table.scopes
            ]
        with self.lock:
            if len(self.compilations) >= MAX_COMPILATIONS:
                _, retired = self.compilations.popitem(last=False)
                retired.clear_execution()
            self.compilations[identifier] = workspace
        return {
            "id": identifier,
            "compilation": dashboard_compilation_data(compilation),
            "scopes": scopes,
            "elapsed_ms": elapsed_ms,
            "artifacts": [item.name for item in workspace.downloads],
        }

    def workspace(self, identifier):
        if not isinstance(identifier, str) or identifier not in self.compilations:
            raise RequestError(HTTPStatus.NOT_FOUND, "Compilation expired. Compile the source again.")
        self.compilations.move_to_end(identifier)
        return self.compilations[identifier]

    def artifact(self, identifier, name):
        with self.lock:
            workspace = self.workspace(identifier)
            for item in workspace.downloads:
                if item.name == name:
                    return item
        raise RequestError(HTTPStatus.NOT_FOUND, "This artifact is unavailable.")

    def start(self, data):
        input_text = data.get("input", "")
        mode = data.get("mode", "optimized")
        limit_overrides = data.get("limits", {})
        if not isinstance(input_text, str) or mode not in ("original", "optimized", "compare"):
            raise ValueError("Provide text input and choose original, optimized, or compare.")
        if not isinstance(limit_overrides, dict) or limit_overrides.keys() - LIMIT_CAPS.keys():
            raise ValueError("Execution limits must use the documented names.")
        limits = ExecutionLimits(**(asdict(DEFAULT_LIMITS) | limit_overrides))
        for name, cap in LIMIT_CAPS.items():
            if getattr(limits, name) > cap:
                raise ValueError(f"{name} must be at most {cap}.")
        with self.lock:
            workspace = self.workspace(data.get("compilation_id"))
            if workspace.job is not None and workspace.job.running:
                raise RequestError(HTTPStatus.CONFLICT, "Stop the current execution first.")
            if len(self.executions) >= MAX_EXECUTIONS:
                completed = next((key for key, job in self.executions.items() if not job.running), None)
                if completed is None:
                    raise RequestError(HTTPStatus.SERVICE_UNAVAILABLE, "The execution service is busy.")
                del self.executions[completed]
            workspace.configure_runtime(input_text, "optimized" if mode == "compare" else mode, limits)
            job = workspace.start(compare=mode == "compare")
            identifier = uuid4().hex
            self.executions[identifier] = job
        return {"id": identifier}

    def execution(self, identifier):
        with self.lock:
            job = self.executions.get(identifier)
            if job is None:
                raise RequestError(HTTPStatus.NOT_FOUND, "This execution has expired.")
            self.executions.move_to_end(identifier)
            return job

    def close(self):
        with self.lock:
            for job in self.executions.values():
                job.cancel()


class DashboardHandler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        # Polling is routine; server failures are logged by the dispatcher.
        return

    def do_GET(self):
        self.dispatch("GET")

    def do_POST(self):
        self.dispatch("POST")

    def send_bytes(self, data, content_type, status=HTTPStatus.OK, *, filename=None, cache=False):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cache-Control", "public, max-age=31536000, immutable" if cache else "no-store")
        if filename:
            self.send_header("Content-Disposition", f'attachment; filename="{filename}"')
        self.end_headers()
        self.wfile.write(data)

    def send_json(self, payload, status=HTTPStatus.OK):
        self.send_bytes(json_text(payload).encode("utf-8"), "application/json; charset=utf-8", status)

    def read_json(self):
        origin = self.headers.get("Origin")
        if origin and origin != f"http://{self.headers.get('Host')}":
            raise RequestError(HTTPStatus.FORBIDDEN, "Use the dashboard from the same origin.")
        if self.headers.get_content_type() != "application/json":
            raise RequestError(HTTPStatus.UNSUPPORTED_MEDIA_TYPE, "Send an application/json request.")
        try:
            length = int(self.headers.get("Content-Length", ""))
        except ValueError:
            raise ValueError("Send a JSON request body.") from None
        if length < 0 or length > MAX_REQUEST_BYTES:
            raise RequestError(HTTPStatus.REQUEST_ENTITY_TOO_LARGE, "The request is too large.")
        data = json.loads(self.rfile.read(length).decode("utf-8"))
        if not isinstance(data, dict):
            raise ValueError("Send a JSON object.")
        return data

    def dispatch(self, method):
        try:
            path = urlsplit(self.path).path
            if path.startswith("/api/"):
                self.route_api(method, path)
            elif method == "GET":
                self.static_file(path)
            else:
                raise RequestError(HTTPStatus.NOT_FOUND, "This route does not exist.")
        except RequestError as error:
            self.send_json({"error": str(error)}, error.status)
        except ValueError as error:
            self.send_json({"error": str(error)}, HTTPStatus.BAD_REQUEST)
        except (BrokenPipeError, ConnectionResetError):
            return
        except Exception:
            logging.getLogger(__name__).exception("Dashboard request failed")
            self.send_json({"error": "The dashboard request failed. Check the server log."},
                           HTTPStatus.INTERNAL_SERVER_ERROR)

    def route_api(self, method, path):
        api = self.server.api
        if method == "GET" and path == "/api/examples":
            self.send_json(api.examples())
            return
        if method == "POST" and path == "/api/compile":
            self.send_json(api.compile(self.read_json()))
            return
        if method == "POST" and path == "/api/execute":
            self.send_json(api.start(self.read_json()), HTTPStatus.ACCEPTED)
            return
        artifact = ARTIFACT_ROUTE.fullmatch(path)
        if method == "GET" and artifact:
            item = api.artifact(*artifact.groups())
            self.send_bytes(item.data, item.mime, filename=item.name)
            return
        execution = EXECUTION_ROUTE.fullmatch(path)
        if execution:
            identifier, stop = execution.groups()
            if method == "POST" and stop:
                self.read_json()
                api.execution(identifier).cancel()
                self.send_json({"ok": True})
                return
            if method == "GET" and not stop:
                job = api.execution(identifier)
                snapshot = job.snapshot()
                self.send_json({"running": snapshot.running, "stdout": snapshot.stdout,
                                "error": snapshot.error, "mode": job.mode,
                                "result": snapshot.result.to_dict() if snapshot.result is not None else None})
                return
        raise RequestError(HTTPStatus.NOT_FOUND, "This API route does not exist.")

    def static_file(self, path):
        directory = self.server.static_directory
        if directory is None:
            raise RequestError(HTTPStatus.NOT_FOUND, "Open the Vite development server to use the dashboard.")
        if path in ("/", "/index.html"):
            file = directory / "index.html"
        elif re.fullmatch(r"/assets/[a-zA-Z0-9_.-]+", path):
            file = directory / path[1:]
        else:
            raise RequestError(HTTPStatus.NOT_FOUND, "This file does not exist.")
        if not file.is_file():
            raise RequestError(HTTPStatus.NOT_FOUND, "Build the React dashboard with npm run build.")
        content_type = mimetypes.guess_type(file.name)[0] or "application/octet-stream"
        self.send_bytes(file.read_bytes(), content_type, cache=path.startswith("/assets/"))


class DashboardServer(ThreadingHTTPServer):
    def __init__(self, address, static_directory=STATIC_DIRECTORY):
        self.api = DashboardAPI()
        self.static_directory = static_directory
        super().__init__(address, DashboardHandler)

    def server_close(self):
        self.api.close()
        super().server_close()


def serve_dashboard(host, port, *, api_only=False):
    if not api_only and not (STATIC_DIRECTORY / "index.html").is_file():
        raise FileNotFoundError("Build the React dashboard first with npm ci --prefix frontend "
                                "and npm run build --prefix frontend.")
    with DashboardServer((host, port), None if api_only else STATIC_DIRECTORY) as server:
        print(f"Mini-C dashboard running at http://{host}:{server.server_port}", flush=True)
        server.serve_forever()
