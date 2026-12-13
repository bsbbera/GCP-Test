# Amazon Quick UI: click-by-click guide

This page covers **only the Amazon Quick screens**. By the end you will have:

- **Dashboard Assistant**: a chat agent that hands work to 4 specialist agents. Each specialist calls your Python tools.
- A **Flow** with a form and a **Run** button.
- A **Space** your team can open and chat in.

Every change shows up live on the D3 dashboard.

> **Labels.** UI labels in "quotes" are taken from the AWS Quick user guide (Dec 2026). Lines marked ⚠️ are not described in the docs; follow what your screen shows.
> **Needs:** the Quick **desktop app** for Path A. Path B's cloud MCP connectors need a Quick **Enterprise** subscription. You also need permission to create agents. **No AWS access is needed** for Path A.

---

## 0. First, what is an "MCP server endpoint", and do you even need one?

An **MCP server** is the program that holds your tools; here, `mcp_server.py`. Quick's agents ask it for its tool list, then call the tools. Quick can reach your MCP server in two ways:

| | **Path A: Local connector** (start here) | **Path B: Cloud connector** |
|---|---|---|
| What Quick needs from you | A **command** to start the server: `python3 /path/to/mcp_server.py` | An **MCP server endpoint**: a public `https://…/mcp` URL |
| Who runs the server | The Quick **desktop app** starts it on your laptop | Some machine on the internet |
| AWS / S3 / Lambda needed? | **No** | Only if you choose to host it on AWS |
| Who can use it | Only you, while the desktop app is open | Anyone you share the connector with |
| Good for | Building and demoing | Sharing with your team |

> **Why no URL in Path A:** the endpoint is only needed when **Quick's cloud** has to reach your server over the internet. In Path A the desktop app on your own laptop starts the server and talks to it directly, so there is no URL.

Do **Path A** first. Do **Path B** only when teammates need to use it without your laptop.

---

## Phase 1A: Local connector (no endpoint, no cloud) · ~10 min

### 1. Get the files onto your laptop
1. Open https://github.com/bsbbera/GCP-Test, click the green **Code** button, then **Download ZIP**.
2. Unzip it and move the folder somewhere simple, for example your home folder, renamed to `quick-demo`.
3. Open **Terminal** (Mac) or **PowerShell** (Windows) and run:
   ```bash
   cd ~/quick-demo
   python3 --version
   python3 test_local.py
   ```
   - You need Python **3.9 or newer**. On Windows the command may be `python` or `py`.
   - Expected output: `all checks passed` and `mcp stdio checks passed`.
   - Nothing needs installing: the code uses only Python's built-in modules.
4. Write down two **full paths**. Quick needs full paths, not `~`-shortcuts it might not expand.
   ```bash
   which python3        # e.g. /usr/bin/python3   (Windows: where python)
   pwd                  # e.g. /Users/you/quick-demo
   ```
   - **Command** = the output of `which python3`
   - **Arguments** = `<pwd output>/mcp_server.py`, for example `/Users/you/quick-demo/mcp_server.py`

### 2. Install and open the Quick desktop app
Local connectors only exist in the **desktop app**, not the browser version. ⚠️ The docs don't say where the download lives. Look for "Download desktop app" in Quick's menus, or ask your Quick admin or IT. Sign in with your normal org login.

### 3. Create the local connector
1. In the desktop app, choose **"Customize"**, then the **"Connectors"** tab.
2. Choose **"Create"**, then **"Local connector"**.
3. The dialog offers three types: **"Local"**, **"Import"**, **"Remote"**. Choose **"Local"**.
4. Fill in:
   - **"Name":** `Dashboard Tools`
   - **"Command":** your `which python3` output, for example `/usr/bin/python3`
   - **"Arguments":** `/Users/you/quick-demo/mcp_server.py`
   - **"Description":** `Python tools behind the live sales dashboard`
   - **"Environment variables":** leave empty. *(Optional: `DASH_PORT` = `8001` if port 8000 is already used on your laptop.)*
   - **"Timeout (seconds)":** `30`
5. Save. The connector appears in the list with **Type: Local**. Make sure its status toggle is **on**.
6. In the connector's actions menu, choose **"Try it"**. Quick opens a chat with the connector attached. Type:
   `Use Dashboard Tools get_dashboard and show me view.groups`
   ✅ You get a table: South 23 · East 22 · West 20 · North 15 (the built-in sample data).
7. Open **http://localhost:8000** in your browser. That's your live dashboard, served by the same program. Keep this tab open.
   - The data is saved in a `quick-demo-data` folder in your home folder.
   - To start fresh, delete that folder.

**Path A limits:**
- **Only you can use it**, and only while the desktop app is open. A local connector belongs to you and can't be shared.
- **Agents and flows:** the docs promise local tools for agents **in chat** and in **scheduled tasks**. ⚠️ They don't say whether custom agents (Phase 2) and flows (Phase 5) can pick a local connector. If `Dashboard Tools` doesn't appear in an agent's **"Connectors"** picker, demo with plain Quick chat plus the connector (step 6 above), or switch to Path B.

---

## Phase 1B: Cloud connector (you need an endpoint) · ~20 min

Quick's cloud runs inside AWS, so it **can't see `localhost` on your laptop**. It needs a public `https://` URL. Pick one of three ways to get it:

### Option B1: Ask your platform / cloud team (best inside an organization)
Send them `mcp_server.py`, `lambda_function.py`, `dashboard.html` and `tools.json`, with this message:

> *"Please host this Python 3 app (standard library only, no packages) behind HTTPS. Start command: `DASH_KEY=<a secret> python3 mcp_server.py --http`. It listens on `127.0.0.1:8000`, so please put your reverse proxy / load balancer in front of it. I need the public URL. It serves `/mcp` (an MCP endpoint for Amazon Quick, authenticated by the header `X-API-Key: <secret>`) and `/` (a dashboard, `?key=<secret>`). It writes its data to `~/quick-demo-data`."*

They give you back a URL, for example `https://quick-demo.internal.example.com`.
- **Your MCP server endpoint** = that URL + `/mcp`
- **Your dashboard** = that URL + `/?key=<secret>`

### Option B2: Tunnel from your own laptop (quick demo; **check your org's policy first**)
A tunnel gives your laptop a temporary public `https://` address. Many organizations forbid tunnels, so ask before you use one.
1. Start the server in HTTP mode, with a long random secret:
   ```bash
   cd ~/quick-demo
   DASH_KEY=change-me-to-a-long-random-string python3 mcp_server.py --http
   ```
   It prints `MCP endpoint: http://localhost:8000/mcp`. Leave this window open.
2. In a **second** terminal, start a tunnel. Cloudflare's is free and needs no account. Install it with `brew install cloudflared` on Mac, or download it from Cloudflare's site.
   ```bash
   cloudflared tunnel --url http://localhost:8000
   ```
   It prints a line like `https://random-words.trycloudflare.com`.
   - **Your MCP server endpoint** = `https://random-words.trycloudflare.com/mcp`
   - **Your dashboard** = `https://random-words.trycloudflare.com/?key=<your DASH_KEY>`
3. Both windows must stay open. The URL changes every time you restart `cloudflared`.

### Option B3: Host it on AWS yourself
If you do get an AWS account, follow **README Part B** (Lambda + AgentCore Gateway). It uses Cognito service authentication instead of an API key.

### Create the cloud connector in Quick (for B1 or B2)
1. Choose **"Customize"**, then the **"Connectors"** tab, then **"Create"**, then **"Cloud connector"**, then **"Model Context Protocol (MCP)"**.
2. On the **"Create Integration"** page, fill in:
   - **"Name":** `Dashboard Tools`
   - **"MCP server endpoint":** your `https://…/mcp` URL
   - **"Connection type":** **"Public network"**
   - **"Auth server connection type":** **"Public network"**
   - Choose **"Next"**.
3. Authentication: choose **custom header** authentication.
   - Header name: `X-API-Key`
   - Header value: your `DASH_KEY`
   - Choose **"Create and continue"**.
   - *(Using B3/AWS instead? Choose service authentication and enter the Cognito **"Client ID"**, **"Client Secret"** and **"Token URL"**.)*
4. **Review integration:** you should see 5 actions: `load_csv`, `add_row`, `set_filter`, `set_grouping`, `get_dashboard`. Turn them on and choose **"Next"**.
5. Test: open the connector's details page. Under **Actions**, use **"Test action APIs"** to run `get_dashboard`.
   ✅ You get JSON with `"view"` in it. The server window also prints `tool get_dashboard -> ok`.

> **If you change `tools.json` later:** for a cloud connector, choose **"Sync"** on its details page. For a local connector, turn its toggle off and on again.

---

## Phase 2: Create the 4 specialist agents · ~15 min

Repeat steps A–F below once for each agent in the table that follows.

**A.** Choose **"Customize"**, then the **"Agents"** tab, then **"Create"**, then **"From chat"**.
**B.** In the chat box, paste the agent's **creation prompt** (below) and send it. Quick drafts the name, description and instructions.
**C.** Open the editor's **"Instructions"** tab. Replace the fields with the exact text below:
   - **"Name"**
   - **"Description"**
   - **"Instructions"**
   - **"Welcome message and starter prompts"**
**D.** Open the **"Capabilities"** tab and set:
   - **"Web search":** off
   - **"Connectors":** add `Dashboard Tools`. ⚠️ If the picker lets you choose single actions, enable only the ones listed for this agent. If it doesn't, the instructions keep the agent to its own tool.
   - **"Spaces"**, **"Reference documents":** leave empty
**E.** Test it: open the agent in chat and send its starter prompt (see Phase 4 for how to switch agents). The first time a tool runs, Quick may **pause for consent**. Choose **"Always allow"** for this demo connector.
**F.** Choose **"Publish"**. Release notes are optional.

### Agent 1: Data agent
- **Creation prompt:** `Create an agent that loads CSV data or adds rows to a live dashboard using only the Dashboard Tools connector actions load_csv and add_row.`
- **Name:** `Data agent`
- **Description:** `Loads a CSV or adds a row to the live sales dashboard.`
- **Instructions:**
  ```
  You own the dashboard's data. You never calculate anything yourself.
  - To replace the data: call load_csv with the CSV text exactly as given (header row first, unchanged).
    If the user attached a CSV file, pass its full text.
  - To add one row: call add_row with the values comma-separated in the dashboard's column order.
    If you don't know the column order, ask the user, or tell them the order from the last tool result.
  - If a tool returns "error", show the error text as-is.
  Reply in 1-2 lines: what changed, plus the dashboard_url from the tool result.
  ```
- **Starter prompts:** `Add the row North, Cocoa, 40, 5` · `Load this CSV into the dashboard`
- **Tools:** `load_csv`, `add_row`

### Agent 2: Filter agent
- **Creation prompt:** `Create an agent that sets a minimum-value filter on a live dashboard using only the Dashboard Tools action set_filter.`
- **Name:** `Filter agent`
- **Description:** `Filters the dashboard to rows where a numeric column is at least a value.`
- **Instructions:**
  ```
  You set the dashboard filter. You never calculate anything yourself.
  Call set_filter(column, min_value). "Remove the filter" means min_value 0.
  The column must be numeric; if the tool returns an error, show it as-is.
  Reply: the filter now applied, view.kept rows kept out of view.rows, and the dashboard_url.
  ```
- **Starter prompts:** `Only keep rows with at least 10 units` · `Remove the filter`
- **Tools:** `set_filter`

### Agent 3: Grouping agent
- **Creation prompt:** `Create an agent that changes the group-by column and metric of a live dashboard using only the Dashboard Tools action set_grouping.`
- **Name:** `Grouping agent`
- **Description:** `Changes what the dashboard charts group by and sum.`
- **Instructions:**
  ```
  You change the dashboard grouping. You never calculate, sort or round numbers yourself.
  Call set_grouping(group_by, metric). Omit metric to keep the current one.
  Reply with view.groups as a two-column markdown table exactly as returned, then the dashboard_url.
  ```
- **Starter prompts:** `Group by product` · `Group by region, sum of price`
- **Tools:** `set_grouping`

### Agent 4: Reporter agent
- **Creation prompt:** `Create a read-only agent that answers questions about a live dashboard using only the Dashboard Tools action get_dashboard.`
- **Name:** `Reporter agent`
- **Description:** `Answers questions about the dashboard using only numbers computed by the backend.`
- **Instructions:**
  ```
  You answer questions about the live dashboard.
  Always call get_dashboard first. Use ONLY numbers in its result (view.groups, view.total,
  view.kept, view.rows, filter, group, log). Never add, average, estimate or extrapolate.
  If the question needs a number that isn't in the result, say which setting would produce it
  (e.g. "ask to group by product").
  Quote values exactly. End with the dashboard_url.
  ```
- **Starter prompts:** `What's the top group right now?` · `What changed recently?`
- **Tools:** `get_dashboard`

✅ After Phase 2, the **"Agents"** tab lists 4 agents, all published.

---

## Phase 3: Create the orchestrator chat agent (multi-agent) · ~5 min

Quick supports **multi-agent orchestration**: an agent can hand tasks to other agents and bring their results back into the same conversation. You set this up by typing `@` and an agent's name in the **"Instructions"** field. Only **published** agents can be added, up to 20.

1. Choose **"Customize"**, then **"Agents"**, then **"Create"**, then **"From chat"**. Send:
   `Create an agent called Dashboard Assistant that routes dashboard requests to specialist agents.`
2. **"Instructions"** tab:
   - **"Name":** `Dashboard Assistant`
   - **"Description":** `Chat with the live sales dashboard. Routes your request to the right specialist.`
   - **"Instructions":** type the text below. Where it says `@Data agent` and so on, **type `@` and pick the agent from the popup** so it becomes a real reference, not plain text.
     ```
     You control a live sales dashboard through specialists. You never calculate anything yourself.
     Hand off to:
     - @Data agent      — load a CSV (including an attached file) or add a row
     - @Filter agent    — "only/at least/above N", "remove the filter"
     - @Grouping agent  — "group by X", "show by X", "sum of Y"
     - @Reporter agent  — any question about the numbers, "what's top", "what changed"
     A request can need several specialists. Always use this order: Data, Filter, Grouping, Reporter.
     After any change, finish by handing off to @Reporter agent for a one-line summary.
     Always end with the dashboard link.
     ```
   - **"Welcome message":** `Hi! Tell me how to change the sales dashboard, or ask about the numbers. Keep the dashboard open to watch it update.`
   - **Starter prompts:**
     - `Group by product and only keep at least 10 units`
     - `Add the row West, Tea, 25, 4.5`
     - `What's the top region?`
3. **"Capabilities"** tab: turn **"Web search"** off. Leave **"Connectors"** empty, because the specialists own the tools.
4. Choose **"Publish"**.

**If you see these messages:**
- *"A mentioned agent wasn't added"*: that specialist isn't published, or isn't shared with you. Publish it, then type the `@` reference again.
- *"This agent's delegation is turned off"*: the owner turned hand-offs off for that agent. Turn them back on, or make sure you own it.
- **One level only:** a specialist can't hand off again. That's fine here, because each specialist only calls tools.

---

## Phase 4: Chat with it and watch the dashboard · ~5 min

1. Open **Chat**. To pick the agent, use any one of these:
   - Choose the agent name at the top of the chat to open the **agent switcher**, then choose **Dashboard Assistant**.
   - Type `@Dashboard Assistant` in the message box.
   - Go to **"Customize"**, then **"Agents"**, hover the agent row and choose the **"Chat"** icon.
2. Put the chat and the **dashboard tab** side by side.
3. Send each prompt below and check the result:

| You type | Quick should | Dashboard should (within 2 s) |
|---|---|---|
| `Group by product` | Hand off to the Grouping agent and show a table: Coffee / Juice / Tea | Bars and pie switch to products. Activity shows a yellow **Quick agent** row. |
| `Only keep at least 10 units, then tell me the top product` | Hand off to Filter, then Reporter, and answer with Python's number | The "Kept after filter" card drops. Charts redraw. |
| `Add the row North, Cocoa, 40, 5` | Hand off to the Data agent | Rows +1. Cocoa appears in both charts. |
| *(click **+**, then **"Upload files"**, attach `sales.csv`)* `Load this into the dashboard` | The Data agent calls `load_csv` with the file text | A new `channel` column appears in the Group-by list and the table. |
| `Group by colour` | Show the Python error listing the valid columns | No change. |

4. **Consent prompts:** every tool except `get_dashboard` changes data, so Quick treats it as a *write* action. The default is to **ask each time**. When the prompt appears, choose **"Always allow"** so the demo runs smoothly.
   - Under the connector's settings, the owner can also choose **"Let users choose"** (default), **"Always ask"** or **"Disabled"**.
5. **Change from the other side:** in the dashboard tab, switch **Group by** to `region`, then ask the chat `What's the top region?`. The Reporter sees the change you made in the UI.

---

## Phase 5: Flow with a form and Run button · ~10 min

Flows are **built by describing them in chat**. Quick generates the steps, and you adjust them.

1. Choose **"Customize"**, then **"Flows"**, then **"Create"**.
2. Paste this description and send it:
   ```
   Create a flow named "Refresh sales dashboard".
   Inputs:
   - sales_file: file, required, description "CSV with a header row"
   - group_by: text, optional, default "region"
   - min_units: number, optional, default 0
   Steps:
   1. Agent step "Load" using only the agent "Data agent": load the full text of sales_file into the dashboard with load_csv.
   2. Condition: if min_units is greater than 0, run agent step "Filter" using only the agent "Filter agent":
      set_filter with column "units" and min_value = min_units. Otherwise skip it.
   3. Agent step "Group" using only the agent "Grouping agent": set_grouping with group_by = group_by and metric "units".
   4. Agent step "Report" using only the agent "Reporter agent": call get_dashboard and return a markdown table
      of view.groups plus the dashboard_url.
   Output: "report" = the result of step Report.
   ```
   *(Steps run one after another on purpose. All of them write to the same dashboard, so running them in parallel could overwrite each other.)*
3. Check what Quick built:
   - The flowchart should show Load, then a Condition branching to Filter, then Group, then Report.
   - Open each agent step. Under capabilities, the choice should be **"Specific items"** with only that step's agent selected. If it shows **"All"**, switch it to **"Specific items"**, pick the agent, and save to draft.
   - *(Optional)* On the Group step, add a validation rule such as `the result contains groups`. Keep **"Max retries"** at 1.
   - If anything is wrong, say so in the flow chat, for example "make min_units default 5". Every chat change has **"Undo"**.
4. **Test:** choose **"Run"**. A form shows the 3 inputs. Upload `sales.csv`, set `group_by` = `channel` and `min_units` = `8`, then choose **"Run"**.
   - ⚠️ A test run **takes real actions**: your dashboard will change. That's what you want here.
   - If a step pauses with status **"Needs input"**, it is waiting for tool consent. Approve it.
5. Open the flow's **"Activity"** tab. The run should reach **"Completed"**.
   ✅ The dashboard shows Online vs Store. The output `report` holds the table and the link.
6. Choose **"Publish"**. This clears the draft history; use **"Copy to draft"** to edit again later.
7. Choose **"Share"**, enter teammates, set the role to **"Viewer"** (they can run it), then choose **"Share"**.

*(Optional routine)* In Chat, type: `Every weekday at 9:00, run the flow "Refresh sales dashboard" with group_by region and post the result to my Feed`. Scheduled flows must be published and run at most every 15 minutes.

---

## Phase 6: A Space your team opens · ~5 min

1. In the left navigation, choose **"Spaces"**, then **"Create space"**.
2. Enter a name and description:
   - **Name:** `Sales dashboard demo`
   - **Description:** `Live dashboard link: <your dashboard link>`
3. Choose **"Add knowledge"**, then **"File uploads"**. Upload `sales.csv` and a short `README.md` containing the dashboard link. Wait until both show **"Ready"**.
4. Choose **"Add knowledge"**, then **"Actions"**, then **"All actions"**. Add the `Dashboard Tools` actions.
5. Select the **sparkle icon** (top left) to chat inside the space. Pick **Dashboard Assistant** in the agent switcher.
6. To make it the space's main agent: open **Dashboard Assistant**, then **"Capabilities"**, then **"Spaces"**, add `Sales dashboard demo`, and choose **"Publish"** again.

---

## Phase 7: Share everything (in this order)

Sharing an agent does **not** share its connector or space. If you skip one, teammates see **"Resource unavailable"**.

| # | What | Where | Role |
|---|---|---|---|
| 1 | Connector `Dashboard Tools` (**cloud only**; a local connector can't be shared) | **"Customize"** → **"Connectors"** → ⋮ → **"Share"** | (use) |
| 2 | The 4 specialist agents | **"Customize"** → **"Agents"** → agent menu → **"Share"** | **"Viewer"** |
| 3 | `Dashboard Assistant` | same | **"Viewer"** |
| 4 | Flow `Refresh sales dashboard` | **"Customize"** → **"Flows"** → **"Share"** | **"Viewer"** |
| 5 | Space `Sales dashboard demo` | open the space → **"Share"** (top right) → **"Share space"** | **"Viewer"** |
| 6 | Dashboard link | paste into Slack or email (Path B only; `localhost` works only on your laptop) | (has the `?key=`) |

**What teammates do:** **"Customize"** → **"Agents"** → **"Browse all"** → **Dashboard Assistant** → **"Install"**. Then they chat with it. Flows install the same way from **"Customize"** → **"Discover"**.

---

## Troubleshooting (Quick side)

| You see | Do |
|---|---|
| Local connector shows an error or no tools | Run `python3 test_local.py` in the folder. Use **full** paths for Command and Arguments. Raise **"Timeout (seconds)"** to 60. |
| `localhost:8000` doesn't open | The desktop app starts the server only when the connector is on. Toggle it off and on. If port 8000 is taken, set env var `DASH_PORT=8001` on the connector and open `localhost:8001`. |
| No actions after creating the connector | Check the endpoint ends in `/mcp` and the Token URL ends in `/oauth2/token`. Then choose **"Sync"** on the connector page. |
| Agent answers without calling a tool | Remove other connectors and web search from that agent. Make the instructions say "Always call …". |
| `A mentioned agent wasn't added` | Publish the specialist first, then type the `@` reference again in the orchestrator. |
| Flow step status **"Needs input"** | It is waiting for tool consent. Open the run and approve. |
| Flow step status **"Skipped"** | Expected for the Filter step when `min_units` is 0 (the Condition). |
| Teammate sees **"Resource unavailable"** | Share the connector and the specialist agents (Phase 7, rows 1–2). |
| Dashboard doesn't change after chat | Look for an `error` in the reply. Check the dashboard tab says `live · version N`. Refresh the tab. |
| `Data agent` mangles a big CSV | This is the one step where data passes through the LLM. Keep demo CSVs small (under about 200 rows). |
