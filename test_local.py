"""Run the 4 tools on your laptop (no AWS). python3 test_local.py -> opens nothing, prints report path."""
import os, tempfile
os.environ["LOCAL_DIR"] = tempfile.mkdtemp()
from lambda_function import load_csv, filter_rows, group_sum, render_report, lambda_handler

meta = load_csv(open("sales.csv").read())
assert meta["row_count"] == 10 and meta["numeric_columns"] == ["units", "price"], meta
rid = meta["run_id"]

# dependency is enforced: grouping before filtering must fail
try:
    group_sum(rid, "region", "units"); raise SystemExit("expected failure")
except ValueError as e:
    assert "filter_rows first" in str(e)

assert filter_rows(rid, "units", 5) == {"run_id": rid, "kept": 7, "dropped": 3}
g = group_sum(rid, "region", "units")["groups"]
assert g == [{"key": "South", "value": 23.0}, {"key": "East", "value": 20.0},
             {"key": "West", "value": 20.0}, {"key": "North", "value": 18.0}], g

out = render_report(rid, "Units by region (units >= 5)")
assert "| South | 23.0 |" in out["markdown"]

# simulate the AgentCore Gateway call shape
class Ctx: client_context = type("c", (), {"custom": {"bedrockAgentCoreToolName": "tools___group_sum"}})
assert lambda_handler({"run_id": rid, "group_by": "nope", "metric": "units"}, Ctx)["error"].startswith("ValueError")

print("all checks passed\nreport:", out["report_url"])
