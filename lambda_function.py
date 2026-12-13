"""Backend for the Amazon Quick multi-agent dashboard demo.

ONE Lambda, TWO doors, SAME tools, SAME state:

  door 1: Quick agents  -> AgentCore Gateway (MCP) -> lambda_handler -> run_tool(...)
  door 2: Dashboard UI  -> Lambda Function URL     -> lambda_handler -> run_tool(...)

Whoever changes something (a chat agent or a click in the dashboard), the state in S3
changes and the dashboard (polling every 2 s) redraws. Every number is computed here
in Python; the LLM only chooses which tool to call and with which small arguments.

Tools and the agent that owns each one:
  load_csv, add_row  -> Data agent      (defines the schema everything else validates against)
  set_filter         -> Filter agent    (needs the Data agent's schema)
  set_grouping       -> Grouping agent  (needs the schema; groups the Filter agent's output)
  get_dashboard      -> Reporter agent  (reads everything, read-only)
"""
import base64, csv, hmac, io, json, os, time

BUCKET = os.environ.get("BUCKET")            # ponytail: unset = local folder (test_local.py)
LOCAL_DIR = os.environ.get("LOCAL_DIR", "/tmp/quick-demo")
DASH_KEY = os.environ.get("DASH_KEY", "")    # shared secret in the dashboard link (?key=...)
DASHBOARD_URL = os.environ.get("DASHBOARD_URL", "")
STATE_KEY = "dashboard/state.json"
HERE = os.path.dirname(os.path.abspath(__file__))

SAMPLE = """region,product,units,price
North,Tea,12,4.5
North,Coffee,3,6.0
South,Tea,8,4.5
South,Juice,15,3.0
East,Coffee,20,6.0
East,Tea,2,4.5
West,Juice,9,3.0
West,Coffee,11,6.0"""


# ---------------- state: one JSON file (S3 in AWS, local file in tests) ----------------
def _s3():
    import boto3
    return boto3.client("s3")


def _load():
    try:
        if BUCKET:
            return json.loads(_s3().get_object(Bucket=BUCKET, Key=STATE_KEY)["Body"].read())
        return json.load(open(f"{LOCAL_DIR}/state.json"))
    except FileNotFoundError:
        return None
    except Exception as e:
        if getattr(e, "response", {}).get("Error", {}).get("Code") == "NoSuchKey":
            return None  # first run in AWS
        raise


def _save(st):
    # ponytail: last write wins; fine for a demo, use DynamoDB + version check for many users
    body = json.dumps(st)
    if BUCKET:
        _s3().put_object(Bucket=BUCKET, Key=STATE_KEY, Body=body.encode(), ContentType="application/json")
    else:
        os.makedirs(LOCAL_DIR, exist_ok=True)
        open(f"{LOCAL_DIR}/state.json", "w").write(body)


def _num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def _need(st, col, numeric=False):
    allowed = st["numeric"] if numeric else st["columns"]
    if col not in allowed:
        raise ValueError(f"'{col}' is not a {'numeric ' if numeric else ''}column. Choose one of {allowed}")


# ---------------- Data agent ----------------
def load_csv(st, csv_text):
    rows = list(csv.DictReader(io.StringIO(csv_text.strip())))
    if not rows:
        raise ValueError("CSV has no data rows")
    cols = list(rows[0].keys())
    numeric = [c for c in cols if all(_num(r[c]) is not None for r in rows)]
    if not numeric:
        raise ValueError("CSV needs at least one numeric column")
    text = [c for c in cols if c not in numeric] or cols
    st.update(columns=cols, numeric=numeric, rows=rows,
              filter={"column": numeric[0], "min": 0.0},
              group={"by": text[0], "metric": numeric[0]})
    return f"loaded {len(rows)} rows, columns {cols}"


def add_row(st, csv_line):
    if not st["columns"]:
        raise ValueError("no data yet, call load_csv first")
    values = next(csv.reader([csv_line]))
    if len(values) != len(st["columns"]):
        raise ValueError(f"need {len(st['columns'])} values in order {st['columns']}, got {len(values)}")
    row = dict(zip(st["columns"], (v.strip() for v in values)))
    bad = [c for c in st["numeric"] if _num(row[c]) is None]
    if bad:
        raise ValueError(f"these columns must be numbers: {bad}")
    st["rows"].append(row)
    return "added " + ", ".join(f"{k}={v}" for k, v in row.items())


# ---------------- Filter agent ----------------
def set_filter(st, column, min_value):
    _need(st, column, numeric=True)
    st["filter"] = {"column": column, "min": float(min_value)}
    return f"filter {column} >= {float(min_value):g}"


# ---------------- Grouping agent ----------------
def set_grouping(st, group_by, metric=None):
    metric = metric or st["group"]["metric"]
    _need(st, group_by)
    _need(st, metric, numeric=True)
    st["group"] = {"by": group_by, "metric": metric}
    return f"group by {group_by}, sum of {metric}"


# ---------------- the deterministic pipeline: filter -> group ----------------
def _view(st):
    f, g = st["filter"], st["group"]
    kept = [r for r in st["rows"] if _num(r[f["column"]]) >= f["min"]]
    totals = {}
    for r in kept:
        totals[r[g["by"]]] = totals.get(r[g["by"]], 0) + _num(r[g["metric"]])
    groups = sorted(({"key": k, "value": round(v, 2)} for k, v in totals.items()), key=lambda x: -x["value"])
    return {"rows": len(st["rows"]), "kept": len(kept), "total": round(sum(totals.values()), 2), "groups": groups}


TOOLS = {"load_csv": load_csv, "add_row": add_row, "set_filter": set_filter,
         "set_grouping": set_grouping, "get_dashboard": None}


def run_tool(name, args, via):
    if name not in TOOLS:
        raise ValueError(f"unknown tool {name}")
    st = _load()
    if st is None:
        st = {"rows": [], "columns": [], "numeric": [], "log": [], "version": 0}
        load_csv(st, SAMPLE)
    if TOOLS[name]:  # every tool except get_dashboard changes state
        msg = TOOLS[name](st, **args)
        st["version"] += 1
        st["log"] = (st["log"] + [{"t": time.strftime("%H:%M:%S UTC", time.gmtime()),
                                   "via": via, "tool": name, "msg": msg}])[-15:]
        _save(st)
    return {"version": st["version"], "columns": st["columns"], "numeric": st["numeric"],
            "filter": st["filter"], "group": st["group"], "view": _view(st),
            "log": st["log"], "rows": st["rows"], "dashboard_url": DASHBOARD_URL}


# ---------------- Lambda entry: both doors ----------------
def _resp(code, body, ctype="application/json"):
    return {"statusCode": code, "headers": {"Content-Type": ctype, "Cache-Control": "no-store"}, "body": body}


def _http(event):
    qs = event.get("queryStringParameters") or {}
    if DASH_KEY and not hmac.compare_digest(qs.get("key", ""), DASH_KEY):
        return _resp(403, json.dumps({"error": "wrong or missing ?key= in the dashboard link"}))
    method, path = event["requestContext"]["http"]["method"], event.get("rawPath", "/")
    try:
        if method == "GET" and path == "/":
            return _resp(200, open(f"{HERE}/dashboard.html").read(), "text/html")
        if method == "GET" and path == "/state":
            return _resp(200, json.dumps(run_tool("get_dashboard", {}, "dashboard")))
        if method == "POST" and path == "/tool":
            body = event.get("body") or "{}"
            if event.get("isBase64Encoded"):
                body = base64.b64decode(body).decode()
            req = json.loads(body)
            return _resp(200, json.dumps(run_tool(req["tool"], req.get("args", {}), "dashboard")))
    except (ValueError, TypeError, KeyError) as e:
        return _resp(400, json.dumps({"error": str(e)}))
    return _resp(404, json.dumps({"error": "not found"}))


def lambda_handler(event, context):
    custom = getattr(getattr(context, "client_context", None), "custom", None) or {}
    if "bedrockAgentCoreToolName" in custom:  # door 1: a Quick agent via AgentCore Gateway
        name = custom["bedrockAgentCoreToolName"].split("___")[-1]  # "<target>___<tool>"
        try:
            return run_tool(name, event, "Quick agent")
        except Exception as e:  # hand the error back to the agent instead of failing the call
            return {"error": f"{type(e).__name__}: {e}"}
    return _http(event)  # door 2: the dashboard via Function URL
