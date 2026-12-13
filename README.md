# Multi-agent sales dashboard in Amazon Quick: beginner guide (web only)

This guide assumes you have **only the Amazon Quick website** (your company's Quick address in the browser). You don't need the desktop app, an AWS console, S3, a server or any coding.

## What you will build

```
 You (chat or a form)
        │  "group by product, only rows with ≥ 10 units"
        ▼
 Sales Assistant  (orchestrator agent: decides who does what, never calculates)
        │ hands off to
        ├──► Data agent      ── runs dashboard.py schema / add-row
        ├──► Filter agent    ── runs dashboard.py run --min …
        ├──► Grouping agent  ── runs dashboard.py run --group-by …
        └──► Dashboard agent ── runs dashboard.py run … --out dashboard.html
                                        │
                                        ▼
                     dashboard.html: KPI cards + bar chart + pie chart + table
```

- **Your Python code** (`dashboard.py`) is uploaded into Quick as a **Skill**. Quick runs it with its built-in code execution. The agents only decide which command to run. **Every number comes from Python, not from the AI.**
- **Input:**
  - a CSV you attach in chat or upload in a form
  - your chat messages
  - form fields (Group by, Minimum units)
- **Output:** a dashboard file (`dashboard.html`) you open from the chat, plus a table in the reply. Every new request makes a fresh, updated dashboard.

**One honest limit:** Quick web can't host a program that keeps running. So the dashboard is **regenerated on every request**; it doesn't refresh itself in an open tab. A live, auto-refreshing dashboard plus a real MCP tool connector needs a small server hosted outside Quick (see the end of this page).

## The Quick words you'll see (30-second glossary)

| Word | What it is | Where it lives |
|---|---|---|
| **Chat** | Where you talk to Quick or to an agent | Home / Chat |
| **Skill** | A folder of instructions plus files (our Python script) that agents can use | Skills page |
| **Agent** | An assistant with its own instructions and allowed skills/tools | Customize → Agents |
| **Flow** | A repeatable process with an input form and a Run button | Customize → Flows |
| **Space** | A shared folder of files and knowledge you can chat with | Spaces |
| **Connector** | A link to an outside system. Not needed in this guide. | Customize → Connectors |

> **Labels:** texts in **"quotes"** come from the AWS Quick docs (Dec 2026). ⚠️ marks things the docs don't show exactly; use the closest button you see.

---

## Step 1: Download the files (2 min)

1. Open https://github.com/bsbbera/GCP-Test
2. Click the green **Code** button, then **Download ZIP**.
3. Open (unzip) the downloaded file. You only need **two** files from it:

| File | What it is | Used in |
|---|---|---|
| `sales-dashboard-skill.zip` | **Your Python code** (`dashboard.py`) plus its instructions (`SKILL.md`). **Do not unzip this one**; you upload it as-is. | Step 2 |
| `sales.csv` | Sample data (10 rows: region, product, channel, units, price) | Steps 2, 5, 6, 7 |

*(The `sales-dashboard-skill` folder is the same content unzipped. You only need it if Quick refuses the zip; see Step 2.4.)*

---

## Step 2: Put your Python code into Quick as a Skill (5 min)

This is **where the Python file goes**.

1. Open Quick in your browser and sign in.
2. Go to the **Skills** page. ⚠️ It is either **"Customize"** → **"Skills"** tab, or **"Skills"** in the left menu.
3. Choose **"Create"**, then **"From file"**.
4. Select **`sales-dashboard-skill.zip`** and upload it.
   *(If Quick refuses the zip: unzip it, then choose **"Create"**, then **"From folder"**, and pick the `sales-dashboard-skill` folder. It contains `SKILL.md` and `dashboard.py`.)*
5. Review the skill Quick shows you:
   - **Name:** `sales-dashboard`
   - **Description:** starts with "Load, filter, group, add rows to, and render a sales dashboard…"
   - **Files:** `dashboard.py` is listed.
6. Save. Then open the skill's menu and choose **"Publish"**. Agents and flows can only use published skills.
7. **Test it now.** This is the most important check in the whole guide.
   - In the skill's menu choose **"Try it"**. A chat opens.
   - Attach `sales.csv`: click **+** in the chat box, then **"Upload files"**.
   - Send:
     ```
     Use the sales-dashboard skill to render the dashboard grouped by region.
     ```
   - ✅ **Expected:** a table showing **South 30 · East 29 · West 29 · North 21 · Central 16**, plus a file **`dashboard.html`**. Open it: you'll see 4 number cards, a bar chart, a donut (pie) chart and a table.
   - ❌ **If Quick says it can't run Python or code:** code execution may be turned off for your account. Ask your Quick admin to allow code execution (the system skill **"code execution"**). Don't continue until this test works.

---

## Step 3: Create the 4 specialist agents (15 min)

Do this **4 times**, once per agent below.

1. Choose **"Customize"**, then the **"Agents"** tab, then **"Create"**, then **"From chat"**.
2. In the chat that opens, paste the agent's **"Creation message"** from below and send it. Quick drafts the agent.
3. Open the **"Instructions"** tab. **Replace** what Quick wrote with the exact texts below:
   - **"Name"**
   - **"Description"**
   - **"Instructions"**
   - **"Welcome message and starter prompts"**
4. Open the **"Capabilities"** tab:
   - **"Web search"**: OFF
   - **"Skills"**: add **only** `sales-dashboard`. Adding a specific skill limits the agent to that skill.
   - **"Connectors"**, **"Spaces"**, **"Reference documents"**: leave empty.
5. Choose **"Publish"**.

### Agent 1: Data agent
- **Creation message:** `Create an agent that manages CSV sales data using only the sales-dashboard skill.`
- **Name:** `Data agent`
- **Description:** `Reads the CSV's columns and adds rows, using dashboard.py.`
- **Instructions:**
  ```
  You manage the sales data. Use ONLY the sales-dashboard skill. Never calculate anything yourself.
  - To see the columns: save the CSV as data.csv, then run: python3 dashboard.py schema data.csv
  - To add a row: run: python3 dashboard.py add-row data.csv "<values in column order>"
    If values are missing or in the wrong order, use the columns from schema and ask the user.
  - If the output has "error", show it exactly.
  Always return: the JSON output, and the updated data.csv as a file (so other agents use the latest data).
  ```
- **Starter prompts:** `What columns does this CSV have?` · `Add the row North, Cocoa, Online, 40, 5`

### Agent 2: Filter agent
- **Creation message:** `Create an agent that filters CSV sales data by a minimum value using only the sales-dashboard skill.`
- **Name:** `Filter agent`
- **Description:** `Keeps only rows where a numeric column is at least a value, using dashboard.py.`
- **Instructions:**
  ```
  You set the filter. Use ONLY the sales-dashboard skill. Never calculate anything yourself.
  Run: python3 dashboard.py run data.csv --min-col <column> --min <number>
  Also pass --group-by and --metric if they were already chosen earlier in the conversation.
  "Remove the filter" means --min 0.
  Reply with "settings", "kept" out of "rows", and the groups table exactly as printed.
  ```
- **Starter prompts:** `Only keep rows with at least 10 units` · `Remove the filter`

### Agent 3: Grouping agent
- **Creation message:** `Create an agent that groups CSV sales data by a column using only the sales-dashboard skill.`
- **Name:** `Grouping agent`
- **Description:** `Changes what the dashboard groups by and sums, using dashboard.py.`
- **Instructions:**
  ```
  You set the grouping. Use ONLY the sales-dashboard skill. Never calculate, sort or round numbers yourself.
  Run: python3 dashboard.py run data.csv --group-by <column> [--metric <numeric column>]
  Also pass --min-col and --min if a filter was set earlier in the conversation.
  Reply with "settings" and the groups as a markdown table exactly as printed.
  ```
- **Starter prompts:** `Group by product` · `Group by channel`

### Agent 4: Dashboard agent
- **Creation message:** `Create an agent that renders an HTML sales dashboard using only the sales-dashboard skill.`
- **Name:** `Dashboard agent`
- **Description:** `Builds the dashboard page (bar + pie charts) with dashboard.py.`
- **Instructions:**
  ```
  You render the dashboard. Use ONLY the sales-dashboard skill. Never calculate anything yourself.
  Run: python3 dashboard.py run data.csv --group-by <g> --metric <m> --min-col <c> --min <n> --out dashboard.html --title "Sales dashboard"
  Use the latest settings from the conversation; leave out any that were never set.
  Reply with: one line on the settings, the groups table exactly as printed, and dashboard.html as a file.
  ```
- **Starter prompts:** `Show the dashboard`

✅ **Checkpoint:** the **"Agents"** tab now lists 4 agents, all **published**.

---

## Step 4: Create the orchestrator, the agent you chat with (5 min)

Quick agents can **hand off work to other agents** and bring the results back into the same conversation. You set this up by typing `@` and an agent's name inside the instructions.

1. Choose **"Customize"**, then **"Agents"**, then **"Create"**, then **"From chat"**. Send:
   `Create an agent called Sales Assistant that routes sales dashboard requests to specialist agents.`
2. **"Instructions"** tab:
   - **"Name":** `Sales Assistant`
   - **"Description":** `Talk to your sales data. Routes each request to the right specialist and returns the dashboard.`
   - **"Instructions":** type the text below. Wherever you see `@Data agent` (and so on), **type `@`, then pick the agent from the popup list**. It must turn into a reference chip, not stay plain text.
     ```
     You run a sales dashboard by delegating. You NEVER calculate or run code yourself.
     Hand off:
     - questions about columns, or adding a row   -> @Data agent
     - "only / at least / above N", remove filter -> @Filter agent
     - "group by / show by / sum of"              -> @Grouping agent
     - after ANY change, and for "show dashboard" -> @Dashboard agent
     Order when several are needed: Data, Filter, Grouping, Dashboard.
     Pass along to every specialist: the latest data.csv file and the latest "settings" you have seen.
     Finish every answer with the Dashboard agent's dashboard.html file.
     If the user has not attached a CSV, ask them to attach one (+ then Upload files).
     ```
   - **"Welcome message":** `Hi! Attach a sales CSV (+ → Upload files), then tell me how to slice it.`
   - **Starter prompts:**
     - `Show the dashboard by region`
     - `Group by product and keep only rows with at least 10 units`
     - `Add the row North, Cocoa, Online, 40, 5`
3. **"Capabilities"**: **"Web search"** OFF. Leave **"Skills"** and **"Connectors"** empty, because the specialists do the work.
4. Choose **"Publish"**.

If you see:
- *"A mentioned agent wasn't added"*: that specialist isn't published yet. Publish it and type the `@` reference again.
- *"This agent's delegation is turned off"*: the agent's owner has turned hand-offs off. Since you built these agents, open that agent and turn delegation back on.

---

## Step 5: Use it in chat (the demo) (5 min)

1. Open **Chat**. Choose the agent name at the top to open the **agent switcher**, then choose **Sales Assistant**. Or type `@Sales Assistant`.
2. Attach the data: click **+**, then **"Upload files"**, then `sales.csv`.
3. Send these one at a time and compare with the expected results. All of them were computed by the same script before publishing:

| # | You type | Who works | ✅ Expected numbers |
|---|---|---|---|
| 1 | `Show the dashboard by region` | Dashboard | South 30 · East 29 · West 29 · North 21 · Central 16 (total 125) |
| 2 | `Group by product and keep only rows with at least 10 units` | Filter → Grouping → Dashboard | Coffee 41 · Juice 34 · Tea 24 (6 of 10 rows kept) |
| 3 | `Remove the filter` | Filter → Dashboard | Coffee 48 · Juice 40 · Tea 37 |
| 4 | `Add the row North, Cocoa, Online, 40, 5` | Data → Dashboard | Coffee 48 · Juice 40 · **Cocoa 40** · Tea 37 (11 rows) |
| 5 | `Group by colour` | Grouping | Error: `'colour' is not a column. Choose one of [...]` |

4. Each answer ends with a **`dashboard.html`** file. Click it to open or download it, and you see the bar and pie charts change.
5. **What proves it's multi-agent:** the chat shows each hand-off (Sales Assistant → Filter agent → …). **What proves it's tool-based, not the AI guessing:** the numbers match the table above every time, and the wrong column in row 5 is rejected by Python.

---

## Step 6: A form with a Run button (Flow) (10 min)

Quick builds flows from a description.

1. Choose **"Customize"**, then **"Flows"**, then **"Create"**.
2. Paste this into the flow chat and send:
   ```
   Create a flow named "Sales dashboard".
   Inputs:
   - sales_file: file, required, "CSV with a header row"
   - group_by: text, optional, default "region"
   - min_units: number, optional, default 0
   Steps (run one after another):
   1. Agent step "Check data" using only the agent "Data agent": show the columns of sales_file.
   2. Condition: if min_units is greater than 0, run agent step "Filter" using only "Filter agent":
      keep rows with units at least min_units. Otherwise skip it.
   3. Agent step "Group" using only "Grouping agent": group by group_by, metric units,
      keeping the filter from step 2 if it ran.
   4. Agent step "Dashboard" using only "Dashboard agent": render dashboard.html with all settings.
   Output: "dashboard" = the dashboard.html file and groups table from step 4.
   ```
3. Look at the flowchart Quick made: Check data, then a Condition branching to Filter, then Group, then Dashboard.
   - Click each agent step. Its capabilities should be **"Specific items"** with only that step's agent. If a step says **"All"**, change it to **"Specific items"**, pick the agent, and save.
   - If anything is wrong, just say so in the flow chat (e.g. "make min_units default 5"). Every change has **"Undo"**.
4. Choose **"Run"**. You get the form: upload `sales.csv`, type `group_by` = `product`, `min_units` = `10`, then choose **"Run"**.
   ✅ The **"Activity"** tab shows the run as **"Completed"**, and the output shows Coffee 41 · Juice 34 · Tea 24 plus `dashboard.html`.
5. Choose **"Publish"**, then **"Share"**, add colleagues as **"Viewer"**, then choose **"Share"**. They get the same form and Run button.

*(Optional, a schedule:)* In Chat type `Every Monday at 9:00 run the flow "Sales dashboard" with group_by region and post the result to my Feed.` The flow must be published.

---

## Step 7: A shared Space (5 min)

1. In the left menu choose **"Spaces"**, then **"Create space"**. Name it `Sales demo`.
2. Choose **"Add knowledge"**, then **"File uploads"**, then `sales.csv`. Wait until it shows **"Ready"**.
3. Click the **sparkle icon** (top left of the space) to chat in the space. Pick **Sales Assistant** in the agent switcher and ask `Show the dashboard by channel`.
4. Share the space: **"Share"** (top right), add people, and choose **"Viewer"**.

---

## Step 8: Share with your team (in this order)

Sharing an agent does **not** share the skill it uses. Share all of these, or colleagues see **"Resource unavailable"**:

1. **Skill** `sales-dashboard`: **Skills** page, then the skill's menu, then **"Share"**
2. **Agents** (all 5): **"Customize"**, **"Agents"**, the agent's menu, **"Share"**, role **"Viewer"**
3. **Flow** `Sales dashboard`: **"Customize"**, **"Flows"**, **"Share"**
4. **Space** `Sales demo`: open it, then **"Share"**

Colleagues then install the agent: **"Customize"** → **"Agents"** → **"Browse all"** → **Sales Assistant** → **"Install"**.

---

## Troubleshooting

| Problem | Fix |
|---|---|
| Upload of the zip fails | Use **"Create"**, **"From folder"** with the unzipped `sales-dashboard-skill` folder. |
| "I can't run code" in Step 2 | Code execution is off for your account. Ask your Quick admin. |
| Numbers differ from the expected table | The agent did math itself. Add to its instructions: "If you didn't run dashboard.py, say so instead of answering." Then re-publish. |
| The added row (Cocoa) is missing later | The next agent used the old file. Tell the assistant "use the updated data.csv from the Data agent", or attach the updated file again. |
| `A mentioned agent wasn't added` | Publish the specialist first, then type `@` again in Sales Assistant. |
| Colleague sees "Resource unavailable" | Share the **skill** and the 4 specialists too (Step 8). |
| No `dashboard.html` file in the answer | Ask "give me dashboard.html as a file". If your account can't attach files, ask for the groups table instead. |

---

## Can I do this with multiple agents? Yes.

Quick web supports agents handing work to other agents: in Step 4 you type `@Agent name` in the main agent's instructions. Limits from the docs:
- **Up to 20** helper agents per main agent.
- **One level deep:** a helper can't hand off again.
- **Published only:** helper agents must be published before you can `@` them.

## What about Quick Apps?

Not used here on purpose. According to the docs, a Quick App:
- can't run your Python
- can't load chart libraries from the internet
- can't call your agents or flows directly

Its charts come from Quick Sight datasets instead. The agent + skill + flow setup above is what works on Quick web today.

## Later: live dashboard + real MCP connector

When you get access to an AWS account, or a company server, or GitHub Codespaces is allowed:
- Your Python can run as an **MCP server**.
- Its web address goes into **"Customize"** → **"Connectors"** → **"Create"** → **"Cloud connector"** → **"Model Context Protocol (MCP)"** → **"MCP server endpoint"**.

That version (code plus guide) is saved in this repo's history at commit `5a701ce`, in the `hosted-mcp/` folder. Ask for it when you're ready.
