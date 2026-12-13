"""Sales dashboard script for an Amazon Quick skill. Python standard library only.

Every command prints ONE line of JSON. Agents must use these numbers, never their own math.

  python3 dashboard.py schema  data.csv
  python3 dashboard.py add-row data.csv "North,Tea,5,4.5"         # appends the row to data.csv
  python3 dashboard.py run     data.csv [--min-col units --min 10] [--group-by product] [--metric units]
  python3 dashboard.py run     data.csv ... --out dashboard.html  # also writes the dashboard page
"""
import argparse, csv, html, json, math, sys

COLORS = ["#4e79a7", "#f28e2b", "#e15759", "#76b7b2", "#59a14f",
          "#edc948", "#b07aa1", "#ff9da7", "#9c755f", "#bab0ac"]


def num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def read(path):
    with open(path, newline="", encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    if not rows:
        raise ValueError("CSV has no data rows")
    cols = list(rows[0].keys())
    numeric = [c for c in cols if all(num(r[c]) is not None for r in rows)]
    if not numeric:
        raise ValueError("CSV needs at least one numeric column")
    return rows, cols, numeric


def schema(path):
    rows, cols, numeric = read(path)
    text = [c for c in cols if c not in numeric] or cols
    return {"rows": len(rows), "columns": cols, "numeric_columns": numeric,
            "default_group_by": text[0], "default_metric": numeric[0]}


def add_row(path, line):
    rows, cols, numeric = read(path)
    values = [v.strip() for v in next(csv.reader([line]))]
    if len(values) != len(cols):
        raise ValueError(f"need {len(cols)} values in order {cols}, got {len(values)}")
    bad = [c for c, v in zip(cols, values) if c in numeric and num(v) is None]
    if bad:
        raise ValueError(f"these columns must be numbers: {bad}")
    with open(path, "a", newline="", encoding="utf-8") as f:
        f.write(("" if open(path, encoding="utf-8").read().endswith("\n") else "\n"))
        csv.writer(f).writerow(values)
    return {"added": dict(zip(cols, values)), "rows": len(rows) + 1}


def run(path, group_by=None, metric=None, min_col=None, min_value=0.0):
    rows, cols, numeric = read(path)
    s = schema(path)
    group_by, metric = group_by or s["default_group_by"], metric or s["default_metric"]
    min_col = min_col or metric
    if group_by not in cols:
        raise ValueError(f"'{group_by}' is not a column. Choose one of {cols}")
    for c in (metric, min_col):
        if c not in numeric:
            raise ValueError(f"'{c}' is not numeric. Choose one of {numeric}")
    kept = [r for r in rows if num(r[min_col]) >= float(min_value)]          # Filter step
    totals = {}
    for r in kept:                                                            # Grouping step
        totals[r[group_by]] = totals.get(r[group_by], 0) + num(r[metric])
    groups = sorted(({"key": k, "value": round(v, 2)} for k, v in totals.items()), key=lambda g: -g["value"])
    return {"settings": {"group_by": group_by, "metric": metric, "min_col": min_col, "min": float(min_value)},
            "rows": len(rows), "kept": len(kept), "total": round(sum(totals.values()), 2), "groups": groups}


# ---------------- rendering: inline SVG, no internet or libraries needed ----------------
def bar_svg(groups):
    w, bh, left = 560, 30, 110
    top = max((g["value"] for g in groups), default=0) or 1
    parts = []
    for i, g in enumerate(groups):
        y, bw = i * bh, (w - left - 60) * g["value"] / top
        parts.append(f'<text x="{left - 8}" y="{y + 19}" text-anchor="end">{html.escape(g["key"])}</text>'
                     f'<rect x="{left}" y="{y + 5}" width="{bw:.1f}" height="{bh - 10}" rx="3" fill="{COLORS[i % 10]}"/>'
                     f'<text x="{left + bw + 6:.1f}" y="{y + 19}">{g["value"]:g}</text>')
    return f'<svg viewBox="0 0 {w} {max(len(groups), 1) * bh}" width="100%" role="img" aria-label="Bar chart">{"".join(parts)}</svg>'


def pie_svg(groups):
    r, ri, c = 100, 55, 105
    data = [g for g in groups if g["value"] > 0]
    total = sum(g["value"] for g in data) or 1
    parts, a0 = [], -math.pi / 2
    for i, g in enumerate(data):
        frac = g["value"] / total
        if frac >= 0.9999:  # a single slice can't be drawn as an arc
            parts.append(f'<circle cx="{c}" cy="{c}" r="{(r + ri) / 2}" fill="none" stroke="{COLORS[i % 10]}" stroke-width="{r - ri}"/>')
            break
        a1 = a0 + frac * 2 * math.pi
        big = 1 if frac > 0.5 else 0
        p = lambda rad, a: f"{c + rad * math.cos(a):.2f} {c + rad * math.sin(a):.2f}"
        parts.append(f'<path d="M {p(r, a0)} A {r} {r} 0 {big} 1 {p(r, a1)} L {p(ri, a1)} '
                     f'A {ri} {ri} 0 {big} 0 {p(ri, a0)} Z" fill="{COLORS[i % 10]}" stroke="#fff"/>')
        a0 = a1
    legend = "".join(f'<rect x="230" y="{10 + i * 22}" width="12" height="12" rx="2" fill="{COLORS[i % 10]}"/>'
                     f'<text x="248" y="{20 + i * 22}">{html.escape(g["key"])} {100 * g["value"] / total:.1f}%</text>'
                     for i, g in enumerate(data))
    return f'<svg viewBox="0 0 420 {max(2 * c, 22 * len(data) + 10)}" width="100%" style="max-width:420px" role="img" aria-label="Pie chart">{"".join(parts)}{legend}</svg>'


def page(res, title):
    s = res["settings"]
    cards = [("Rows", res["rows"]), ("Kept after filter", res["kept"]),
             ("Groups", len(res["groups"])), (f"Total {s['metric']}", f"{res['total']:g}")]
    table = "".join(f"<tr><td>{html.escape(g['key'])}</td><td>{g['value']:g}</td></tr>" for g in res["groups"])
    e = html.escape
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><title>{e(title)}</title>
<style>body{{font:14px system-ui,sans-serif;color:#1d2433;background:#f6f7f9;margin:0;padding:20px}}
.grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(380px,1fr));gap:14px;max-width:1100px}}
.panel{{background:#fff;border:1px solid #e4e7ec;border-radius:10px;padding:14px 16px}}
.kpis{{display:grid;grid-template-columns:repeat(4,1fr);gap:12px;grid-column:1/-1}}
.kpi{{color:#667085;font-size:12px}}.kpi b{{display:block;color:#1d2433;font-size:26px}}
h1{{font-size:20px;margin:0 0 4px}}h2{{font-size:12px;text-transform:uppercase;color:#667085;margin:0 0 10px}}
svg text{{font-size:12px;fill:#1d2433}}table{{border-collapse:collapse;width:100%}}
td,th{{text-align:left;padding:4px 8px;border-bottom:1px solid #e4e7ec}}.wide{{grid-column:1/-1}}</style></head><body>
<h1>{e(title)}</h1>
<p style="color:#667085;margin:0 0 14px">Sum of <b>{e(s['metric'])}</b> by <b>{e(s['group_by'])}</b>,
rows where <b>{e(s['min_col'])} &ge; {s['min']:g}</b>. Every number computed by dashboard.py, not by an LLM.</p>
<div class="grid">
<section class="panel kpis">{"".join(f'<div class="kpi">{e(k)}<b>{v}</b></div>' for k, v in cards)}</section>
<section class="panel"><h2>By {e(s['group_by'])}</h2>{bar_svg(res['groups'])}</section>
<section class="panel"><h2>Share of total</h2>{pie_svg(res['groups'])}</section>
<section class="panel wide"><h2>Table</h2><table><tr><th>{e(s['group_by'])}</th><th>sum of {e(s['metric'])}</th></tr>{table}</table></section>
</div></body></html>"""


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("command", choices=["schema", "add-row", "run"])
    ap.add_argument("csv")
    ap.add_argument("row", nargs="?")
    ap.add_argument("--group-by")
    ap.add_argument("--metric")
    ap.add_argument("--min-col")
    ap.add_argument("--min", type=float, default=0.0)
    ap.add_argument("--out")
    ap.add_argument("--title", default="Sales dashboard")
    a = ap.parse_args(argv)
    if a.command == "schema":
        return schema(a.csv)
    if a.command == "add-row":
        if not a.row:
            raise ValueError('add-row needs the row, e.g. "North,Tea,5,4.5"')
        return add_row(a.csv, a.row)
    res = run(a.csv, a.group_by, a.metric, a.min_col, a.min)
    if a.out:
        with open(a.out, "w", encoding="utf-8") as f:
            f.write(page(res, a.title))
        res["dashboard_file"] = a.out
    return res


if __name__ == "__main__":
    try:
        print(json.dumps(main(sys.argv[1:])))
    except (ValueError, OSError) as e:
        print(json.dumps({"error": str(e)}))
        sys.exit(1)
