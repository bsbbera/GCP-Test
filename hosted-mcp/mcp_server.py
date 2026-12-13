"""MCP server + dashboard in one file. Python standard library only: nothing to pip install.

Two ways to run it:

  1) LOCAL (no cloud, no endpoint needed) - the Quick desktop app starts it for you:
       Command:   python3
       Arguments: /full/path/to/mcp_server.py
     Quick talks to it over stdin/stdout. Dashboard: http://localhost:8000

  2) REMOTE (you need a URL for a Quick *cloud* connector):
       DASH_KEY=pick-a-secret python3 mcp_server.py --http
     MCP endpoint:  http://localhost:8000/mcp   (header X-API-Key: <DASH_KEY>)
     Dashboard:     http://localhost:8000/?key=<DASH_KEY>
     Put it on the internet with a tunnel or on any host your org allows (see QUICK_CONNECTOR_GUIDE.md).

The tools themselves live in lambda_function.py (same code the AWS version uses).
"""
import hmac, json, os, sys, threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qsl, urlparse

HERE = os.path.dirname(os.path.abspath(__file__))
HTTP_MODE = "--http" in sys.argv
PORT = int(os.environ.get("DASH_PORT", "8000"))
if HTTP_MODE and not os.environ.get("DASH_KEY"):
    sys.exit("--http mode needs DASH_KEY set (it protects both /mcp and the dashboard)")
os.environ.setdefault("LOCAL_DIR", os.path.join(os.path.expanduser("~"), "quick-demo-data"))
os.environ.setdefault("DASHBOARD_URL", f"http://localhost:{PORT}/"
                      + (f"?key={os.environ['DASH_KEY']}" if os.environ.get("DASH_KEY") else ""))
import lambda_function as app  # noqa: E402  (reads the env vars above)

LOCK = threading.Lock()  # ponytail: one lock, one state file; fine for one dashboard
TOOLS = json.load(open(os.path.join(HERE, "tools.json")))
for t in TOOLS:  # read-only tools skip Quick's "allow this action?" prompt
    t["annotations"] = {"readOnlyHint": t["name"] == "get_dashboard"}


def log(*a):  # stdout belongs to the MCP protocol; logs go to stderr
    print(*a, file=sys.stderr, flush=True)


def handle(msg, via):
    """One JSON-RPC message in, one response out (None for notifications)."""
    mid, method, params = msg.get("id"), msg.get("method"), msg.get("params") or {}
    if mid is None:
        return None  # notification, e.g. notifications/initialized
    if method == "initialize":
        result = {"protocolVersion": params.get("protocolVersion", "2025-06-18"),
                  "capabilities": {"tools": {}},
                  "serverInfo": {"name": "dashboard-tools", "version": "1.0"}}
    elif method == "ping":
        result = {}
    elif method == "tools/list":
        result = {"tools": TOOLS}
    elif method == "tools/call":
        try:
            with LOCK:
                out = app.run_tool(params["name"].split("___")[-1], params.get("arguments") or {}, via)
            result = {"content": [{"type": "text", "text": json.dumps(out)}], "isError": False}
        except Exception as e:  # tool errors go back to the agent as text
            result = {"content": [{"type": "text", "text": f"error: {e}"}], "isError": True}
        log(f"tool {params.get('name')} -> {'error' if result['isError'] else 'ok'}")
    else:
        return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32601, "message": f"unknown method {method}"}}
    return {"jsonrpc": "2.0", "id": mid, "result": result}


class Web(BaseHTTPRequestHandler):
    def _send(self, code, body, ctype="application/json", headers=()):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        for k, v in headers:
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body.encode())

    def _body(self):
        n = int(self.headers.get("Content-Length") or 0)
        return self.rfile.read(n).decode() if n else None

    def _dashboard(self):  # reuse the Lambda's dashboard routes (/, /state, /tool)
        u = urlparse(self.path)
        ev = {"rawPath": u.path, "queryStringParameters": dict(parse_qsl(u.query)),
              "requestContext": {"http": {"method": self.command}}, "body": self._body()}
        with LOCK:
            r = app.lambda_handler(ev, None)
        self._send(r["statusCode"], r["body"], r["headers"]["Content-Type"], [("Cache-Control", "no-store")])

    def do_GET(self):
        if self.path.startswith("/mcp"):
            return self._send(405, "", headers=[("Allow", "POST")])  # no server-sent stream
        self._dashboard()

    def do_POST(self):
        if not self.path.startswith("/mcp"):
            return self._dashboard()
        if not HTTP_MODE:
            return self._send(404, json.dumps({"error": "start with --http to expose /mcp"}))
        key = self.headers.get("X-API-Key") or self.headers.get("Authorization", "").removeprefix("Bearer ")
        if not hmac.compare_digest(key, os.environ["DASH_KEY"]):
            return self._send(401, json.dumps({"error": "missing or wrong X-API-Key"}))
        try:
            reply = handle(json.loads(self._body() or "{}"), "Quick agent")
        except json.JSONDecodeError:
            return self._send(400, json.dumps({"error": "body must be JSON-RPC"}))
        if reply is None:
            return self._send(202, "")
        self._send(200, json.dumps(reply))

    def log_message(self, *a):
        pass


def main():
    try:
        web = ThreadingHTTPServer(("127.0.0.1", PORT), Web)  # localhost only; tunnels connect to it
        log(f"dashboard: {os.environ['DASHBOARD_URL']}   data: {os.environ['LOCAL_DIR']}")
    except OSError as e:
        if HTTP_MODE:
            raise
        web = None  # another copy already serves the dashboard; tools still work (same data folder)
        log(f"dashboard not started on port {PORT}: {e}")
    if HTTP_MODE:
        log(f"MCP endpoint: http://localhost:{PORT}/mcp  (header X-API-Key)")
        return web.serve_forever()
    if web:
        threading.Thread(target=web.serve_forever, daemon=True).start()
    for line in sys.stdin:  # stdio MCP: one JSON message per line
        if not line.strip():
            continue
        try:
            reply = handle(json.loads(line), "Quick agent")
        except json.JSONDecodeError:
            reply = {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "parse error"}}
        if reply is not None:
            sys.stdout.write(json.dumps(reply) + "\n")
            sys.stdout.flush()


if __name__ == "__main__":
    main()
