---
name: sales-dashboard
description: Load, filter, group, add rows to, and render a sales dashboard (bar chart + pie chart + KPIs) from a CSV file by running the bundled Python script dashboard.py. Use whenever the user asks to load sales data, filter it, group it, add a row, or show or update the sales dashboard.
---

# Sales dashboard

All numbers come from the bundled script `dashboard.py` (Python 3, standard library only).
**Never calculate, sort, round or estimate numbers yourself.** Run the script and use its JSON output exactly.

## Setup

1. Find the CSV the user attached, or the one in the conversation. Save it as `data.csv` in your working folder.
   If the user pasted CSV text instead, write that text to `data.csv` unchanged.
2. Copy `dashboard.py` from this skill's files into the same folder.

## Commands

Each command prints one line of JSON. If it contains `"error"`, show that error to the user and stop.

| Purpose | Command |
|---|---|
| See columns | `python3 dashboard.py schema data.csv` |
| Add one row (values in column order) | `python3 dashboard.py add-row data.csv "North,Tea,5,4.5"` |
| Filter + group (numbers only) | `python3 dashboard.py run data.csv --min-col units --min 10 --group-by product --metric units` |
| Render the dashboard page | the same `run` command plus `--out dashboard.html --title "Sales dashboard"` |

Every flag of `run` is optional. If you leave one out, the script uses the defaults reported by `schema` (filter minimum 0).

## Settings carry over

Treat the dashboard settings as four values:
- `group_by`
- `metric`
- `min_col`
- `min`

Each `run` prints the settings it used, under `"settings"`. When the user changes one setting (for example "group by product"), keep the other three from the last `settings` you saw.

## Reply format

1. One line saying what changed.
2. A markdown table of `groups` (key, value) exactly as printed.
3. If you rendered: give `dashboard.html` to the user as a file they can open or download.
