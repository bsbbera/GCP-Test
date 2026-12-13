"""Run the whole app on your laptop, no AWS.

  python3 test_local.py                         # self-checks
  python3 test_local.py serve                   # dashboard at http://localhost:8000/?key=demo
  python3 test_local.py agent set_grouping group_by=product   # pretend to be a Quick agent
"""
import json, os, shutil, sys, tempfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qsl, urlparse

os.environ.setdefault("LOCAL_DIR", os.path.join(tempfile.gettempdir(), "quick-demo"))
os.environ.setdefault("DASH_KEY", "demo")
import lambda_function as app


class AgentCtx:  # what AgentCore Gateway passes to the Lambda
    def __init__(self, tool):
        self.client_context = type("cc", (), {"custom": {"bedrockAgentCoreToolName": f"tools___{tool}"}})


def as_agent(tool, **args):
    return app.lambda_handler(args, AgentCtx(tool))


def as_browser(method, path, body=None, key="demo"):
    ev = {"rawPath": path, "queryStringParameters": {"key": key},
          "requestContext": {"http": {"method": method}}, "body": json.dumps(body) if body else None}
    r = app.lambda_handler(ev, None)
    return r["statusCode"], r["body"]


def checks():
    shutil.rmtree(os.environ["LOCAL_DIR"], ignore_errors=True)
    s = as_agent("get_dashboard")                         # first call seeds sample data
    assert s["view"]["rows"] == 8 and s["group"] == {"by": "region", "metric": "units"}, s
    assert s["view"]["groups"][0] == {"key": "South", "value": 23.0}, s["view"]

    s = as_agent("set_filter", column="units", min_value=5)          # Filter agent
    assert s["view"]["kept"] == 6 and s["version"] == 1
    s = as_agent("set_grouping", group_by="product")                 # Grouping agent works on filtered rows
    assert s["view"]["groups"] == [{"key": "Coffee", "value": 31.0}, {"key": "Juice", "value": 24.0},
                                   {"key": "Tea", "value": 20.0}], s["view"]
    assert "error" in as_agent("set_grouping", group_by="colour")    # validated against Data agent's schema
    assert "error" in as_agent("add_row", csv_line="North,Tea,lots,4.5")

    code, body = as_browser("POST", "/tool", {"tool": "add_row", "args": {"csv_line": "North,Tea,30,4.5"}})
    assert code == 200 and json.loads(body)["view"]["groups"][0] == {"key": "Tea", "value": 50.0}, body
    assert json.loads(body)["log"][-1]["via"] == "dashboard"

    code, body = as_browser("POST", "/tool", {"tool": "load_csv", "args": {"csv_text": open("sales.csv").read()}})
    s = json.loads(body)
    assert code == 200 and s["view"]["rows"] == 10 and "channel" in s["columns"] and s["filter"]["min"] == 0

    assert as_browser("GET", "/state", key="wrong")[0] == 403
    assert as_browser("GET", "/")[0] == 200
    assert as_browser("POST", "/tool", {"tool": "set_filter", "args": {"column": "region", "min_value": 1}})[0] == 400
    print("all checks passed")


class Handler(BaseHTTPRequestHandler):  # turns a browser request into a Function URL event
    def _go(self):
        u, n = urlparse(self.path), int(self.headers.get("Content-Length") or 0)
        r = app.lambda_handler({"rawPath": u.path, "queryStringParameters": dict(parse_qsl(u.query)),
                                "requestContext": {"http": {"method": self.command}},
                                "body": self.rfile.read(n).decode() if n else None}, None)
        self.send_response(r["statusCode"])
        for k, v in r["headers"].items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(r["body"].encode())
    do_GET = do_POST = _go

    def log_message(self, *a):
        pass


def mcp_checks():
    """Talk to mcp_server.py exactly like the Quick desktop app does (stdio)."""
    import subprocess
    env = dict(os.environ, DASH_PORT="8765")
    env.pop("DASH_KEY", None)
    p = subprocess.run([sys.executable, "mcp_server.py"], env=env, capture_output=True, text=True, timeout=20,
                       input="\n".join(json.dumps(m) for m in [
                           {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18"}},
                           {"jsonrpc": "2.0", "method": "notifications/initialized"},
                           {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
                           {"jsonrpc": "2.0", "id": 3, "method": "tools/call",
                            "params": {"name": "set_grouping", "arguments": {"group_by": "product"}}},
                           {"jsonrpc": "2.0", "id": 4, "method": "tools/call",
                            "params": {"name": "set_grouping", "arguments": {"group_by": "colour"}}}]) + "\n")
    r = [json.loads(l) for l in p.stdout.splitlines()]
    assert [x["id"] for x in r] == [1, 2, 3, 4], p.stdout + p.stderr  # no reply to the notification
    assert r[0]["result"]["serverInfo"]["name"] == "dashboard-tools"
    assert len(r[1]["result"]["tools"]) == 5
    assert json.loads(r[2]["result"]["content"][0]["text"])["group"]["by"] == "product"
    assert r[3]["result"]["isError"] is True
    print("mcp stdio checks passed")


if __name__ == "__main__":
    if sys.argv[1:2] == ["serve"]:
        print("dashboard: http://localhost:8000/?key=demo")
        ThreadingHTTPServer(("127.0.0.1", 8000), Handler).serve_forever()
    elif sys.argv[1:2] == ["agent"]:
        args = dict(a.split("=", 1) for a in sys.argv[3:])
        r = as_agent(sys.argv[2], **args)
        print(json.dumps(r.get("view", r), indent=1))
    else:
        checks()
        mcp_checks()

