# Amazon Quick: tiny end-to-end multi-agent dashboard

A live sales dashboard (bar chart, pie chart, KPIs, data table, activity feed) that you can change from **two sides**:

- **Front end:** pick a group-by, set a filter, add a row, or upload a CSV in the dashboard.
- **Chat in Amazon Quick:** type for example *"group by product and only keep units ≥ 10"*. A Quick agent calls a tool, and the open dashboard redraws within 2 seconds.

Both sides call **the same 5 Python tools** in one Lambda. The tools do all the computing. The LLM only decides *which* tool to call and with which small arguments. The activity feed shows who made each change (`dashboard` or `Quick agent`).

```mermaid
flowchart LR
  subgraph Quick["Amazon Quick"]
    CH[Chat: Dashboard Assistant] -->|delegates| DA[Data agent]
    CH --> FA[Filter agent]
    CH --> GA[Grouping agent]
    CH --> RA[Reporter agent]
    FL[/Flow form: CSV + group_by + min/] --> DA
  end
  DA & FA & GA & RA -->|MCP| GW[AgentCore Gateway]
  GW --> L[Lambda: 5 Python tools]
  UI[Dashboard in browser<br/>bar + pie + controls] -->|Function URL<br/>POST /tool, GET /state every 2s| L
  L <--> S3[(S3: state.json)]
```

**How the agents depend on each other** (not a straight line):

| Agent | Tool(s) | Depends on |
|---|---|---|
| Data | `load_csv`, `add_row` | Nothing. It defines the columns. `add_row` is checked against them. |
| Filter | `set_filter` | Data's schema: the column must be numeric. |
| Grouping | `set_grouping` | Data's schema (valid column) **and** Filter's output (it groups only the kept rows). |
| Reporter | `get_dashboard` | Everything above. Read-only. Answers questions with computed numbers. |
| Dashboard Assistant (chat) | all | Decides which specialist to use. |

## Files

| File | What |
|---|---|
| `lambda_function.py` | The 5 tools, the filter → group pipeline, and two entry doors (Gateway for agents, Function URL for the dashboard). |
| `dashboard.html` | The front end: D3 bar and pie charts, controls, add-row form, CSV upload, activity feed. It polls every 2 seconds. |
| `tools.json` | Tool schemas you paste into AgentCore Gateway. |
| `sales.csv` | A second dataset to upload (it adds a `channel` column). The app starts with built-in sample data. |
| `test_local.py` | Runs the whole app on your laptop without AWS: self-checks, a local dashboard, and a fake "agent" call. |

---

# Part A: See it working on your laptop (5 min, no AWS)

```bash
python3 test_local.py
```
Expected output: `all checks passed`.

```bash
python3 test_local.py serve
```
Open http://localhost:8000/?key=demo. Change **Group by**, click **Apply filter**, add a row, and upload `sales.csv`.

While that page is open, run this in a second terminal. It pretends to be a Quick agent:
```bash
python3 test_local.py agent set_grouping group_by=product
```
Within 2 seconds the dashboard redraws, and the activity feed shows a yellow **Quick agent** tag. That is exactly what will happen with real Quick chat.

---

# Part B: Build it in AWS + Amazon Quick (about 60 min)

> **About the labels:** Quick's UI changes often. Labels come from the AWS docs as of Dec 2026. A step marked *(label may differ)* is one I could not confirm. Use **one region** for everything: the region of your Quick account, for example us-east-1.

## Step 1: S3 bucket (stores the dashboard state)
1. Go to **S3**, then **Create bucket**.
2. **Bucket name:** `quick-demo-<yourname>-123`. Keep **Block all public access** ON.
3. Click **Create bucket**.

## Step 2: Lambda (the 5 tools + the dashboard page)
1. Go to **Lambda**, then **Create function**, then **Author from scratch**.
   - **Function name:** `quick-demo-tools`
   - **Runtime:** Python 3.12 (or newer)
   - Click **Create function**.
2. **Code** tab:
   - Replace `lambda_function.py` with this repo's file.
   - In the file explorer, choose **New file**, name it `dashboard.html` and paste this repo's file into it.
   - Click **Deploy**.
3. Go to **Configuration**, then **General configuration**, then **Edit**. Set **Timeout** to `15 sec` and click **Save**.
4. Go to **Configuration**, then **Permissions**, and click the **Role name**. In IAM, choose **Add permissions**, then **Create inline policy**, then **JSON**. Paste the policy below, click **Next**, name it `quick-demo-s3` and click **Create policy**.
   ```json
   {"Version":"2012-10-17","Statement":[
     {"Effect":"Allow","Action":["s3:GetObject","s3:PutObject"],
      "Resource":"arn:aws:s3:::YOUR-BUCKET-NAME/dashboard/*"},
     {"Effect":"Allow","Action":"s3:ListBucket",
      "Resource":"arn:aws:s3:::YOUR-BUCKET-NAME"}]}
   ```
   (`ListBucket` lets the first run see "no state yet" instead of `AccessDenied`.)

## Step 3: Function URL (the dashboard's public address)
1. In the Lambda, go to **Configuration**, then **Function URL**, then **Create function URL**.
2. **Auth type:** `NONE`. Click **Save**. The `?key=` secret below protects it instead.
3. Copy the **Function URL**, for example `https://abc123.lambda-url.us-east-1.on.aws/`.
4. Go to **Configuration**, then **Environment variables**, then **Edit**, and add three variables:
   - `BUCKET` = your bucket name
   - `DASH_KEY` = any random string, for example `k7Qp2xZ9`
   - `DASHBOARD_URL` = `<Function URL>?key=<DASH_KEY>`

   Click **Save**.
5. Open `DASHBOARD_URL` in your browser. You should see the dashboard with sample data. Try the controls.

   **This is your front end.** Share the link with anyone who should see the dashboard.

## Step 4: AgentCore Gateway (makes the tools callable by Quick agents over MCP)
1. Open the **Amazon Bedrock AgentCore** console. Under **Resources** choose **Gateways**, then **Create gateway**.
2. **Inbound Auth configurations:** choose **Quick create configurations with Cognito**.
3. **Permissions:** choose **Use an IAM service role**, then **Create and use a new service role**.
4. **Target** section:
   - **Target name:** `tools`
   - **Target type:** Lambda *(label may differ)*. Select `quick-demo-tools`.
   - **Tool schema:** inline *(label may differ)*. Paste all of `tools.json`.
   - Keep the default **Outbound Auth**.
5. Click **Create gateway**. Open the gateway and copy its **Gateway URL** (it ends in `/mcp`). This is your **MCP_URL**.

## Step 5: Cognito credentials for Quick *(console path may differ)*
1. Go to **Cognito**, then **User pools**, and open the pool AgentCore just created.
2. Go to **App integration**, then **App clients**, and open the client. Copy the **Client ID** and **Client secret**.
3. Under **Domain**, copy the domain. Your **Token URL** is `https://<domain>/oauth2/token`.

## Step 6: Connect the tools to Quick
1. In Quick, go to **Customize**, then **Connectors**, then **Create**, then **Cloud connector**, then **Model Context Protocol (MCP)**.
2. Fill in the form:
   - **Name:** `Dashboard Tools`
   - **MCP server endpoint:** MCP_URL
   - **Connection type:** Public network
   - Click **Next**.
3. Choose **Service authentication**. Fill in **Client ID**, **Client Secret** and **Token URL**, then click **Create and continue**.
4. Turn on all 5 tools and click **Next**.

## Step 7: Create the 4 specialist agents
For each agent:
1. Go to **Customize**, then **Agents**, then **Create**.
2. **Instructions** tab: paste the agent's text from the table below.
3. **Capabilities** tab: turn **Web search** off. Under **Connectors**, choose `Dashboard Tools` and enable **only** the tools listed for that agent.
4. Click **Publish**.

| Name | Tools | Instructions |
|---|---|---|
| **Data agent** | `load_csv`, `add_row` | You manage the dashboard's data. To replace data, call load_csv with the CSV text exactly as given. To add a row, call add_row with values comma-separated in the column order the tool reports. Never compute numbers yourself. Reply with what changed and the dashboard_url. |
| **Filter agent** | `set_filter` | You set the dashboard filter. Call set_filter(column, min_value). "Remove the filter" means min_value 0. If the tool returns an error, show it. Never compute numbers yourself. Reply with the new kept count and the dashboard_url. |
| **Grouping agent** | `set_grouping` | You change what the dashboard groups by. Call set_grouping(group_by, metric). Never compute numbers yourself. Reply with the groups exactly as returned and the dashboard_url. |
| **Reporter agent** | `get_dashboard` | You answer questions about the dashboard. Always call get_dashboard first and use ONLY numbers it returns: never add, average or estimate yourself. Quote values exactly and finish with the dashboard_url. |

## Step 8: Create the chat agent (the one you talk to)
1. Go to **Customize**, then **Agents**, then **Create**, and name it **Dashboard Assistant**.
2. **Instructions:**
   ```
   You control a live sales dashboard. You never calculate anything yourself.
   Route each request to the right specialist:
   - new data / add a row        -> @Data agent
   - "only units >= N" / filters -> @Filter agent
   - "group by X" / "show by X"  -> @Grouping agent
   - questions about the numbers -> @Reporter agent
   A request can need several specialists; call them in this order: Data, Filter, Grouping, Reporter.
   Always end with the dashboard link.
   ```
   Type `@` and pick each agent so the names become real references *(label may differ)*.
3. **Capabilities:** if your Quick version does not let an agent hand work to other agents, give this agent all 5 `Dashboard Tools` instead. It will still work, just as a single agent.
4. Click **Publish**.

## Step 9 (optional): A Flow as a second front end
This gives teammates a form and a **Run** button inside Quick.
1. Go to **Customize**, then **Flows**, then **Create**.
2. **Inputs:**
   - `sales_file` (file)
   - `group_by` (text, default `region`)
   - `min_units` (number, default `0`)
3. **Agent steps.** For each step, set **Capabilities** to **Specific items** and pick that agent. Type `@` to insert inputs.
   1. **Data agent:** "Load this CSV: @sales_file"
   2. **Parallel** (flow logic) with two branches:
      - **Filter agent:** "column units, min_value @min_units"
      - **Grouping agent:** "group_by @group_by, metric units"
   3. **Reporter agent:** "Summarise the dashboard and give the link"
4. Click **Publish**, then **Share**, then pick **Viewer**.

## Step 10: Demo script (5 min)
1. Open the dashboard link on one side of the screen and Quick chat (**Dashboard Assistant**) on the other.
2. **Chat:** "Group by product." The Grouping agent runs, the charts animate, and the feed shows **Quick agent**.
3. **Chat:** "Only keep rows with at least 10 units, then tell me the top product." The Filter agent runs, then the Reporter. The answer quotes Python's numbers.
4. **Dashboard:** add the row `North, Cocoa, 40, 5`. Then **chat:** "Which product is top now?" The Reporter sees the row you added in the UI.
5. **Dashboard:** upload `sales.csv`. A new `channel` column appears. **Chat:** "group by channel".
6. **Error path:** in chat, "group by colour". You get a Python validation error listing the valid columns.

## Troubleshooting
| Symptom | Fix |
|---|---|
| Dashboard says `wrong or missing ?key=` | Open the link with `?key=<DASH_KEY>` on the end. |
| AWS returns `{"Message":"Forbidden"}` on the Function URL | The Function URL's resource-based policy is missing. Re-create the URL with auth `NONE` and let the console add the permission. |
| Dashboard shows `offline: …` | Check the Lambda's CloudWatch logs. Most often it is S3 `AccessDenied`: the Step 2.4 policy bucket name doesn't match. |
| Quick shows no tools | Check the gateway target is ready, then click **Sync** on the connector page. |
| Chat answers without calling a tool | Tighten the agent's instructions ("always call…"), and make sure only `Dashboard Tools` is enabled. |
| `KeyError: 'requestContext'` in Lambda logs | You used the Lambda console **Test** button. Use the dashboard or Quick instead. |

## Deliberately left out
- **Single shared dashboard:** everyone sees one state and the last write wins. Add a `dashboard_id` and DynamoDB if you need one per user.
- **Polling, not push:** the page polls every 2 seconds. Switch to WebSockets only if 2 seconds feels slow.
- **Quick Sight:** not used. The D3 page is the dashboard. If you need Quick Sight, point a dataset at the state in S3.
