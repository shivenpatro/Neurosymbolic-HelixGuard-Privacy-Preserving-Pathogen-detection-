"""Localhost-only HTTP service for the HelixGuard research prototype."""

from __future__ import annotations

import argparse
import json
import re
import sys
import threading
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlsplit


ROOT = Path(__file__).resolve().parents[3]
FRONTEND = ROOT / "frontend"
STATIC_FILES = {
    "/": FRONTEND / "index.html",
    "/index.html": FRONTEND / "index.html",
    "/styles.css": FRONTEND / "styles.css",
    "/app.js": FRONTEND / "app.js",
    "/pilot-snapshot.js": FRONTEND / "pilot-snapshot.js",
    "/art/dna-cyanotype.webp": FRONTEND / "art" / "dna-cyanotype.webp",
    "/art/viral-cyanotype.webp": FRONTEND / "art" / "viral-cyanotype.webp",
    "/art/fungal-cyanotype.webp": FRONTEND / "art" / "fungal-cyanotype.webp",
}
STATIC_MEDIA_TYPES = {
    ".html": "text/html; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".js": "text/javascript; charset=utf-8",
    ".webp": "image/webp",
}
API_METHODS = {
    "/api/health": "health",
    "/api/project-status": "project_status",
    "/api/capstone-results": "capstone_results",
    "/api/pilot-results": "pilot_results",
    "/api/biological-vertical-slice": "biological_vertical_slice",
    "/api/governance-summary": "governance",
    "/api/feature-contract": "feature_contract",
    "/api/evidence-summary": "evidence_summary",
    "/api/evidence-demo": "evidence_demo",
    "/api/privacy-status": "privacy_status",
    "/api/project-limitations": "limitations",
    "/api/documents": "documents",
}
API_REQUIRED_KEYS = {
    "/api/health": {"schema_version", "status", "read_only"},
    "/api/project-status": {"schema_version", "governance_readiness", "classifier_status", "model_result"},
    "/api/capstone-results": {"schema_version", "status", "scope", "population", "validation", "test", "fitted_head_ckks"},
    "/api/pilot-results": {"schema_version", "virus", "fungi"},
    "/api/biological-vertical-slice": {"schema_version", "status", "record", "neural_channel", "formal_verifier_channel", "privacy_channel", "disposition"},
    "/api/governance-summary": {"schema_version", "summary", "splits", "quarantine"},
    "/api/feature-contract": {"schema_version", "open_count", "items"},
    "/api/evidence-summary": {"schema_version", "actual_governance", "demonstration"},
    "/api/evidence-demo": {"schema_version", "data_classification", "fixtures", "history"},
    "/api/privacy-status": {"schema_version", "ckks_dependency_status", "result_status", "limitations"},
    "/api/project-limitations": {"schema_version", "blockers", "claim_boundaries"},
    "/api/documents": {"schema_version", "items"},
}

if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from helixguard.application.adapters import ProjectDataService, SourceDataError  # noqa: E402
from helixguard.analysis import BacterialAnalysisPipeline  # noqa: E402
from helixguard.analysis.contracts import MAX_REQUEST_BYTES, AnalysisContractError  # noqa: E402
from helixguard.analysis.pipeline import FrozenDNABERTEncoder  # noqa: E402
from helixguard.analysis.reporting import persist_report  # noqa: E402
from helixguard.analysis.scoring import FittedCKKSScorer  # noqa: E402


SECURITY_HEADERS = {
    "Content-Security-Policy": (
        "default-src 'none'; script-src 'self'; style-src 'self'; "
        "connect-src 'self'; img-src 'self' data:; font-src 'none'; object-src 'none'; "
        "base-uri 'none'; form-action 'none'; frame-ancestors 'none'"
    ),
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=(), payment=(), usb=()",
    "Cross-Origin-Resource-Policy": "same-origin",
    "Cache-Control": "no-store",
}


ANALYSIS_ID = re.compile(r"^[0-9a-f-]{36}$")
REVIEW3_DEMO_CASES = frozenset({"supported", "conflict", "incomplete", "ckks", "ab5"})


LOOPBACK_ADDRESSES = frozenset({"127.0.0.1", "::1", "::ffff:127.0.0.1"})


class LazyV2Pipeline:
    """Builds the v2 pipeline on first use so the service starts without loading the encoder."""

    def __init__(self) -> None:
        self._pipeline = None
        self._lock = threading.Lock()

    def analyze(self, request: dict) -> dict:
        with self._lock:
            if self._pipeline is None:
                from helixguard.analysis.pipeline_v2 import V2AnalysisPipeline
                self._pipeline = V2AnalysisPipeline()
        return self._pipeline.analyze(request)


class ReadOnlyServer(ThreadingHTTPServer):
    allow_reuse_address = False

    def __init__(self, address: tuple[str, int], service: ProjectDataService,
                 analysis_pipeline: BacterialAnalysisPipeline | None = None,
                 analysis_pipeline_v2: object | None = None):
        super().__init__(address, ReadOnlyHandler)
        self.service = service
        self.analysis_pipeline = analysis_pipeline
        self.analysis_pipeline_v2 = analysis_pipeline_v2
        self.analysis_root = service.root / "outputs" / "user_analyses"
        self.analysis_root_v2 = service.root / "outputs" / "user_analyses_v2"
        self.v2_busy = threading.Lock()  # the v2 encoder and CKKS scorer run one analysis at a time


class ReadOnlyHandler(BaseHTTPRequestHandler):
    server: ReadOnlyServer

    def _headers(self, status: HTTPStatus, content_type: str, length: int) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(length))
        for key, value in SECURITY_HEADERS.items():
            self.send_header(key, value)
        self.end_headers()

    def _bytes(self, status: HTTPStatus, payload: bytes, content_type: str) -> None:
        self._headers(status, content_type, len(payload))
        self.wfile.write(payload)

    def _json(self, status: HTTPStatus, value: dict) -> None:
        payload = json.dumps(value, indent=2, sort_keys=True).encode("utf-8")
        self._bytes(status, payload, "application/json; charset=utf-8")

    def _error(self, status: HTTPStatus, code: str, message: str) -> None:
        self._json(status, {
            "schema_version": "helixguard-api-error-v1",
            "error": code,
            "message": message,
            "result": "NO_RESULT",
        })

    def do_GET(self) -> None:  # noqa: N802
        parsed = urlsplit(self.path)
        decoded = unquote(parsed.path)
        if parsed.query or parsed.fragment:
            self._error(HTTPStatus.BAD_REQUEST, "QUERY_NOT_SUPPORTED", "Query strings are not supported")
            return
        if "\\" in decoded or any(segment == ".." for segment in decoded.split("/")):
            self._error(HTTPStatus.BAD_REQUEST, "PATH_REJECTED", "Path traversal is not permitted")
            return
        try:
            if decoded in API_METHODS:
                value = getattr(self.server.service, API_METHODS[decoded])()
                missing = sorted(API_REQUIRED_KEYS[decoded] - set(value))
                if missing:
                    raise SourceDataError(
                        f"response shape for {decoded} is missing fields: {', '.join(missing)}"
                    )
                if not str(value.get("schema_version", "")).startswith("helixguard-"):
                    raise SourceDataError(f"response shape for {decoded} has an invalid schema version")
                self._json(HTTPStatus.OK, value)
                return
            if decoded.startswith("/api/v1/analyses/"):
                parts = decoded.strip("/").split("/")
                if len(parts) not in {4, 5} or parts[:3] != ["api", "v1", "analyses"]:
                    raise KeyError(decoded)
                analysis_id = parts[3]
                if ANALYSIS_ID.fullmatch(analysis_id) is None:
                    raise KeyError(analysis_id)
                directory = self.server.analysis_root / analysis_id
                name = "report.json" if len(parts) == 4 else parts[4]
                if name not in {"report.json", "report.md"}:
                    raise KeyError(name)
                path = directory / name
                if not path.is_file():
                    raise KeyError(name)
                payload = path.read_bytes()
                media = "application/json; charset=utf-8" if name.endswith(".json") else "text/markdown; charset=utf-8"
                self._bytes(HTTPStatus.OK, payload, media)
                return
            if decoded.startswith("/api/v2/analyses/"):
                parts = decoded.strip("/").split("/")
                if len(parts) not in {4, 5} or parts[:3] != ["api", "v2", "analyses"]:
                    raise KeyError(decoded)
                analysis_id = parts[3]
                if ANALYSIS_ID.fullmatch(analysis_id) is None:
                    raise KeyError(analysis_id)
                name = "report.json" if len(parts) == 4 else parts[4]
                if name not in {"report.json", "report.md"}:
                    raise KeyError(name)
                path = self.server.analysis_root_v2 / analysis_id / name
                if not path.is_file():
                    raise KeyError(name)
                media = "application/json; charset=utf-8" if name.endswith(".json") else "text/markdown; charset=utf-8"
                self._bytes(HTTPStatus.OK, path.read_bytes(), media)
                return
            if decoded.startswith("/api/v1/demos/"):
                parts = decoded.strip("/").split("/")
                if len(parts) != 5 or parts[:3] != ["api", "v1", "demos"]:
                    raise KeyError(decoded)
                case, name = parts[3], parts[4]
                if case not in REVIEW3_DEMO_CASES or name not in {"report.json", "report.md"}:
                    raise KeyError(decoded)
                path = self.server.service.root / "outputs" / "review3_demos" / case / name
                if not path.is_file():
                    raise KeyError(decoded)
                payload = path.read_bytes()
                media = "application/json; charset=utf-8" if name.endswith(".json") else "text/markdown; charset=utf-8"
                self._bytes(HTTPStatus.OK, payload, media)
                return
            if decoded.startswith("/documents/"):
                document_id = decoded.removeprefix("/documents/")
                if not document_id or "/" in document_id:
                    raise KeyError(document_id)
                text = self.server.service.document_text(document_id)
                self._bytes(HTTPStatus.OK, text.encode("utf-8"), "text/markdown; charset=utf-8")
                return
            if decoded in STATIC_FILES:
                path = STATIC_FILES[decoded].resolve()
                path.relative_to(FRONTEND.resolve())
                payload = path.read_bytes()
                self._bytes(HTTPStatus.OK, payload, STATIC_MEDIA_TYPES[path.suffix])
                return
            self._error(HTTPStatus.NOT_FOUND, "NOT_FOUND", "The requested route is not allowlisted")
        except KeyError:
            self._error(HTTPStatus.NOT_FOUND, "DOCUMENT_NOT_FOUND", "The document is not allowlisted")
        except SourceDataError as exc:
            self._error(HTTPStatus.SERVICE_UNAVAILABLE, "SOURCE_DATA_ERROR", str(exc))
        except (OSError, UnicodeError, ValueError) as exc:
            self._error(HTTPStatus.INTERNAL_SERVER_ERROR, "LOCAL_SERVICE_ERROR", str(exc))

    def do_POST(self) -> None:  # noqa: N802
        parsed = urlsplit(self.path)
        if parsed.path not in {"/api/v1/analyses", "/api/v2/analyses"} or parsed.query or parsed.fragment:
            self._error(HTTPStatus.METHOD_NOT_ALLOWED, "WRITE_ROUTE_NOT_ALLOWED",
                        "POST is permitted only for /api/v1/analyses and /api/v2/analyses")
            return
        is_v2 = parsed.path == "/api/v2/analyses"
        pipeline = self.server.analysis_pipeline_v2 if is_v2 else self.server.analysis_pipeline
        if pipeline is None:
            self._error(HTTPStatus.SERVICE_UNAVAILABLE, "ANALYSIS_UNAVAILABLE", "Analysis pipeline is unavailable")
            return
        if is_v2 and self.client_address[0] not in LOOPBACK_ADDRESSES:
            self._error(HTTPStatus.FORBIDDEN, "LOOPBACK_ONLY", "v2 analysis is accepted from the loopback interface only")
            return
        try:
            content_type = self.headers.get("Content-Type", "").split(";", 1)[0].strip().lower()
            if content_type != "application/json":
                self._error(HTTPStatus.UNSUPPORTED_MEDIA_TYPE, "CONTENT_TYPE_REQUIRED",
                            "Content-Type must be application/json")
                return
            raw_length = self.headers.get("Content-Length")
            if raw_length is None or not raw_length.isdigit():
                self._error(HTTPStatus.LENGTH_REQUIRED, "CONTENT_LENGTH_REQUIRED", "Content-Length is required")
                return
            length = int(raw_length)
            if length <= 0 or length > MAX_REQUEST_BYTES:
                self._error(HTTPStatus.REQUEST_ENTITY_TOO_LARGE, "REQUEST_TOO_LARGE",
                            "Request body must be between 1 byte and 64 MiB")
                return
            payload = self.rfile.read(length)
            request = json.loads(payload.decode("utf-8"))
            if is_v2:
                from helixguard.analysis.reporting_v2 import persist_report_v2
                if not self.server.v2_busy.acquire(blocking=False):
                    self._error(HTTPStatus.TOO_MANY_REQUESTS, "ANALYSIS_BUSY",
                                "Another v2 analysis is running; the service handles one at a time")
                    return
                try:
                    report = pipeline.analyze(request)
                    persist_report_v2(report, self.server.analysis_root_v2 / report["analysis_id"])
                finally:
                    self.server.v2_busy.release()
                self._json(HTTPStatus.OK, report)
                return
            report = pipeline.analyze(request)
            directory = self.server.analysis_root / report["analysis_id"]
            persist_report(report, directory)
            self._json(HTTPStatus.OK, report)
        except (AnalysisContractError, UnicodeError, json.JSONDecodeError, ValueError) as exc:
            self._error(HTTPStatus.UNPROCESSABLE_ENTITY, "INVALID_ANALYSIS_REQUEST", str(exc))
        except (OSError, RuntimeError) as exc:
            self._error(HTTPStatus.INTERNAL_SERVER_ERROR, "ANALYSIS_FAILED", str(exc))

    def _reject_write(self) -> None:
        self._error(HTTPStatus.METHOD_NOT_ALLOWED, "METHOD_NOT_ALLOWED",
                    "Only GET and the bounded analysis POST are permitted")

    do_PUT = _reject_write  # type: ignore[assignment]
    do_PATCH = _reject_write  # type: ignore[assignment]
    do_DELETE = _reject_write  # type: ignore[assignment]
    do_HEAD = _reject_write  # type: ignore[assignment]
    do_OPTIONS = _reject_write  # type: ignore[assignment]

    def log_message(self, format: str, *args: object) -> None:
        # Never log a user-supplied path/query. Only the status code is retained locally.
        status = args[1] if len(args) > 1 else "unknown"
        sys.stderr.write(f"helixguard-local: request completed status={status}\n")


def create_server(root: Path, port: int,
                  analysis_pipeline: BacterialAnalysisPipeline | None = None) -> ReadOnlyServer:
    if not 1 <= port <= 65535:
        raise ValueError("port must be between 1 and 65535")
    service = ProjectDataService(root)
    service.validate_sources()
    pipeline = analysis_pipeline or BacterialAnalysisPipeline(FrozenDNABERTEncoder(), FittedCKKSScorer())
    return ReadOnlyServer(("127.0.0.1", port), service, pipeline, LazyV2Pipeline())


def parser() -> argparse.ArgumentParser:
    result = argparse.ArgumentParser(description="Run the localhost-only HelixGuard research console")
    result.add_argument("--port", type=int, default=4173, help="Loopback port (default: 4173)")
    return result


def main() -> int:
    args = parser().parse_args()
    try:
        server = create_server(ROOT, args.port)
    except (OSError, ValueError, SourceDataError) as exc:
        print(f"HelixGuard local service failed to start: {exc}", file=sys.stderr)
        return 1
    print(f"HelixGuard localhost research prototype: http://127.0.0.1:{args.port}/")
    print("Bacterial screening and saved viral and fungal pilot results are available in the browser console.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping HelixGuard local service.")
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
