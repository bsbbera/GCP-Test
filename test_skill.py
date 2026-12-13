"""Checks for sales-dashboard-skill/dashboard.py.  Run: python3 test_skill.py"""
import json, os, shutil, subprocess, sys, tempfile

d = tempfile.mkdtemp()
shutil.copy("sales.csv", f"{d}/data.csv")
SCRIPT = os.path.abspath("sales-dashboard-skill/dashboard.py")


def dash(*args):
    p = subprocess.run([sys.executable, SCRIPT, *args], cwd=d, capture_output=True, text=True)
    return p.returncode, json.loads(p.stdout)


code, s = dash("schema", "data.csv")
assert code == 0 and s["rows"] == 10 and s["numeric_columns"] == ["units", "price"] and s["default_group_by"] == "region", s

code, r = dash("run", "data.csv")                                   # defaults: by region, sum units, no filter
assert r["groups"][0] == {"key": "South", "value": 30.0} and r["total"] == 125.0, r

code, r = dash("run", "data.csv", "--min-col", "units", "--min", "10", "--group-by", "product")
assert r["kept"] == 6 and r["groups"] == [{"key": "Coffee", "value": 41.0}, {"key": "Juice", "value": 34.0},
                                          {"key": "Tea", "value": 24.0}], r

assert dash("add-row", "data.csv", "North,Cocoa,Online,40,5")[1]["rows"] == 11
assert dash("add-row", "data.csv", "North,Cocoa,Online,lots,5") == (1, {"error": "these columns must be numbers: ['units']"})
assert "error" in dash("run", "data.csv", "--group-by", "colour")[1]

code, r = dash("run", "data.csv", "--group-by", "product", "--out", "dashboard.html")
assert {"key": "Cocoa", "value": 40.0} in r["groups"] and r["rows"] == 11 and os.path.exists(f"{d}/dashboard.html"), r
code, r = dash("run", "data.csv", "--group-by", "region", "--min", "40", "--out", "one.html")  # single-slice pie
assert r["groups"] == [{"key": "North", "value": 40.0}] and "<circle" in open(f"{d}/one.html").read()
print("skill checks passed ->", f"{d}/dashboard.html")
