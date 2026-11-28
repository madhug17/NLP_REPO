import argparse
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from .context import AuditContext
from .pipeline import Auditor


class Handler(BaseHTTPRequestHandler):
    def _send(self, status: int, payload: dict) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        if self.path == "/health":
            self._send(200, {"ok": True, "service": "clauselens"})
        else:
            self._send(404, {"error": "not found"})

    def do_POST(self) -> None:
        if self.path != "/audit":
            self._send(404, {"error": "not found"})
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            request = json.loads(self.rfile.read(length).decode("utf-8"))
            text = request.get("text", "")
            if not text.strip():
                self._send(400, {"error": "text is required"})
                return
            auditor = Auditor(
                engine=request.get("engine", "rules"),
                baseline_path=request.get("baseline_path"),
                transformer_path=request.get("transformer_path"),
                broad=bool(request.get("broad", False)),
                context=AuditContext.from_dict(request.get("context")),
                language=request.get("language", "English"),
            )
            audit = auditor.audit_text(text, request.get("source_name", "api text"))
            payload = audit.to_dict()
            payload.pop("raw_text", None)
            payload.pop("clean_text", None)
            self._send(200, payload)
        except Exception as error:
            self._send(500, {"error": str(error)})

    def log_message(self, format: str, *args) -> None:
        return


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the local ClauseLens JSON API.")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    server = ThreadingHTTPServer((args.host, args.port), Handler)
    print(f"ClauseLens API listening on http://{args.host}:{args.port}")
    server.serve_forever()


if __name__ == "__main__":
    main()
