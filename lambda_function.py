"""Deterministic tools for the Amazon Quick multi-agent demo.

One Lambda, four tools. Each Quick agent is allowed to call exactly one tool.
The LLM only passes small parameters (run_id, column names, numbers);
all data moves through S3, never through the LLM.

    load_csv      -> Loader agent    (writes  runs/<id>/meta.json, rows.json)
    filter_rows   -> Filter agent    (needs   meta + rows        -> filtered.json)
    group_sum     -> Grouper agent   (needs   meta + filtered    -> groups.json)
    render_report -> Renderer agent  (needs   meta + filtered + groups -> report.html)
"""
import csv, html, io, json, os, uuid

BUCKET = os.environ.get("BUCKET")  # ponytail: unset = local folder, used by test_local.py
LOCAL_DIR = os.environ.get("LOCAL_DIR", "/tmp/quick-demo")


# ---------- storage (S3 in Lambda, local folder in tests) ----------
def _s3():
    import boto3
    return boto3.client("s3")


def _put(run_id, name, body, ctype="application/json"):
    key = f"runs/{run_id}/{name}"
    if BUCKET:
        _s3().put_object(Bucket=BUCKET, Key=key, Body=body.encode(), ContentType=ctype)
    else:
        os.makedirs(os.path.dirname(f"{LOCAL_DIR}/{key}"), exist_ok=True)
        open(f"{LOCAL_DIR}/{key}", "w").write(body)
    return key


def _get(run_id, name, missing_hint):
    key = f"runs/{run_id}/{name}"
    try:
        if BUCKET:
            return json.loads(_s3().get_object(Bucket=BUCKET, Key=key)["Body"].read())
        return json.load(open(f"{LOCAL_DIR}/{key}"))
    except Exception:
        raise ValueError(f"{name} not found for run {run_id}: {missing_hint}")


def _num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


# ---------- Tool 1: Loader agent ----------
def load_csv(csv_text):
    rows = list(csv.DictReader(io.StringIO(csv_text.strip())))
    if not rows:
        raise ValueError("CSV has no data rows")
    cols = list(rows[0].keys())
    numeric = [c for c in cols if all(_num(r[c]) is not None for r in rows)]
    run_id = uuid.uuid4().hex[:8]
    meta = {"run_id": run_id, "columns": cols, "numeric_columns": numeric, "row_count": len(rows)}
    _put(run_id, "meta.json", json.dumps(meta))
    _put(run_id, "rows.json", json.dumps(rows))
    return meta


# ---------- Tool 2: Filter agent (depends on Loader) ----------
def filter_rows(run_id, column, min_value):
    meta = _get(run_id, "meta.json", "call load_csv first")
    if column not in meta["numeric_columns"]:
        raise ValueError(f"'{column}' is not numeric. Numeric columns: {meta['numeric_columns']}")
    rows = _get(run_id, "rows.json", "call load_csv first")
    kept = [r for r in rows if _num(r[column]) >= float(min_value)]
    _put(run_id, "filtered.json", json.dumps({"column": column, "min_value": float(min_value), "rows": kept}))
    return {"run_id": run_id, "kept": len(kept), "dropped": len(rows) - len(kept)}


# ---------- Tool 3: Grouper agent (depends on Loader schema + Filter output) ----------
def group_sum(run_id, group_by, metric):
    meta = _get(run_id, "meta.json", "call load_csv first")
    if group_by not in meta["columns"]:
        raise ValueError(f"'{group_by}' not a column. Columns: {meta['columns']}")
    if metric not in meta["numeric_columns"]:
        raise ValueError(f"'{metric}' not numeric. Numeric columns: {meta['numeric_columns']}")
    rows = _get(run_id, "filtered.json", "call filter_rows first")["rows"]
    totals = {}
    for r in rows:
        totals[r[group_by]] = totals.get(r[group_by], 0) + float(r[metric])
    groups = sorted(({"key": k, "value": round(v, 2)} for k, v in totals.items()), key=lambda g: -g["value"])
    _put(run_id, "groups.json", json.dumps({"group_by": group_by, "metric": metric, "groups": groups}))
    return {"run_id": run_id, "group_by": group_by, "metric": metric, "groups": groups}


# ---------- Tool 4: Renderer agent (depends on Loader + Filter + Grouper) ----------
PAGE = """<!doctype html><html><head><meta charset="utf-8"><title>%(title)s</title>
<script src="https://cdn.jsdelivr.net/npm/d3@7"></script>
<style>body{font:15px system-ui;margin:32px;color:#222}.cards{display:flex;gap:12px}
.card{border:1px solid #ddd;border-radius:8px;padding:12px 16px}.card b{display:block;font-size:22px}
rect{fill:#3b6fd8}text{font-size:13px}</style></head><body>
<h1>%(title)s</h1>
<div class="cards">
 <div class="card">Rows loaded<b>%(rows)s</b></div>
 <div class="card">Kept after filter (%(fcol)s &ge; %(fmin)s)<b>%(kept)s</b></div>
 <div class="card">Groups (%(gby)s)<b>%(ngroups)s</b></div>
</div>
<h3>Sum of %(metric)s by %(gby)s</h3><svg id="c"></svg>
<p style="color:#888">run_id %(run_id)s &middot; every number above computed by Python, not by an LLM</p>
<script>
const data = %(data)s;
const W = 640, bh = 32, L = 120, H = data.length * bh;
const x = d3.scaleLinear().domain([0, d3.max(data, d => d.value) || 1]).range([0, W - L - 60]);
const svg = d3.select("#c").attr("width", W).attr("height", H);
const g = svg.selectAll("g").data(data).join("g").attr("transform", (d, i) => `translate(0,${i * bh})`);
g.append("text").attr("x", L - 8).attr("y", bh / 2).attr("dy", ".35em").attr("text-anchor", "end").text(d => d.key);
g.append("rect").attr("x", L).attr("y", 4).attr("height", bh - 8).attr("width", 0)
 .transition().duration(700).attr("width", d => x(d.value));
g.append("text").attr("x", d => L + x(d.value) + 6).attr("y", bh / 2).attr("dy", ".35em").text(d => d.value);
</script></body></html>"""


def render_report(run_id, title="Sales report"):
    meta = _get(run_id, "meta.json", "call load_csv first")
    flt = _get(run_id, "filtered.json", "call filter_rows first")
    grp = _get(run_id, "groups.json", "call group_sum first")
    page = PAGE % {
        "title": html.escape(title), "run_id": run_id, "rows": meta["row_count"],
        "fcol": html.escape(flt["column"]), "fmin": flt["min_value"], "kept": len(flt["rows"]),
        "gby": html.escape(grp["group_by"]), "metric": html.escape(grp["metric"]),
        "ngroups": len(grp["groups"]),
        "data": json.dumps(grp["groups"]).replace("</", "<\\/"),
    }
    key = _put(run_id, "report.html", page, "text/html")
    if BUCKET:  # ponytail: presigned link lasts ~1h; use CloudFront if you need a permanent link
        url = _s3().generate_presigned_url("get_object", Params={"Bucket": BUCKET, "Key": key}, ExpiresIn=3600)
    else:
        url = f"file://{LOCAL_DIR}/{key}"
    table = "\n".join(f"| {g['key']} | {g['value']} |" for g in grp["groups"])
    return {"run_id": run_id, "report_url": url,
            "markdown": f"| {grp['group_by']} | sum of {grp['metric']} |\n|---|---|\n{table}"}


TOOLS = {f.__name__: f for f in (load_csv, filter_rows, group_sum, render_report)}


# ---------- Lambda entry (called by AgentCore Gateway) ----------
def lambda_handler(event, context):
    # Gateway sends the tool name as "<targetName>___<toolName>" and the tool arguments as `event`.
    name = context.client_context.custom["bedrockAgentCoreToolName"].split("___")[-1]
    try:
        return TOOLS[name](**event)
    except Exception as e:  # return the error to the agent instead of crashing the step
        return {"error": f"{type(e).__name__}: {e}"}
