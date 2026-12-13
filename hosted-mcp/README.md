# Hosted version: live dashboard + MCP connector (needs a server or AWS)

> Start with the main [README](../README.md). This folder is only for when someone can host a server for you.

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

## Start here

- **No AWS access (typical inside an organization)?** Go to **[QUICK_CONNECTOR_GUIDE.md](QUICK_CONNECTOR_GUIDE.md)** and follow **Path A**. The Quick desktop app runs `mcp_server.py` on your laptop, so you need no endpoint, no S3 and no Lambda.
- **Teammates need it without your laptop?** Follow **Path B** in the same guide. It explains what an MCP server endpoint is and three ways to get one.
- **You have an AWS account and want it hosted there?** Part B below (Lambda + AgentCore).

## Files

| File | What |
|---|---|
| `lambda_function.py` | The 5 tools, the filter → group pipeline, and two entry doors (Gateway for agents, Function URL for the dashboard). |
| `mcp_server.py` | MCP server + dashboard in one file, standard library only. The Quick desktop app runs it locally (Path A); `--http` mode gives you an endpoint (Path B). |
| `dashboard.html` | The front end: D3 bar and pie charts, controls, add-row form, CSV upload, activity feed. It polls every 2 seconds. |
| `tools.json` | Tool schemas you paste into AgentCore Gateway. |
| `sales.csv` | A second dataset to upload (it adds a `channel` column). The app starts with built-in sample data. |
| `QUICK_CONNECTOR_GUIDE.md` | Click-by-click Amazon Quick UI steps (connector, agents, chat, flow, space, sharing). |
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

## Step 6 onward: everything inside Amazon Quick
Continue in **[QUICK_CONNECTOR_GUIDE.md](QUICK_CONNECTOR_GUIDE.md)**: screen-by-screen clicks for the MCP connector, the 4 specialist agents, the orchestrator chat agent (multi-agent hand-off), chatting while the dashboard updates, the Flow form, a Space, and sharing.

## Troubleshooting
| Symptom | Fix |
|---|---|
| Dashboard says `wrong or missing ?key=` | Open the link with `?key=<DASH_KEY>` on the end. |
| AWS returns `{"Message":"Forbidden"}` on the Function URL | The Function URL's resource-based policy is missing. Re-create the URL with auth `NONE` and let the console add the permission. |
| Dashboard shows `offline: …` | Check the Lambda's CloudWatch logs. Most often it is S3 `AccessDenied`: the Step 2.4 policy bucket name doesn't match. |
| `KeyError: 'requestContext'` in Lambda logs | You used the Lambda console **Test** button. Use the dashboard or Quick instead. |

## Deliberately left out
- **Single shared dashboard:** everyone sees one state and the last write wins. Add a `dashboard_id` and DynamoDB if you need one per user.
- **Polling, not push:** the page polls every 2 seconds. Switch to WebSockets only if 2 seconds feels slow.
- **Quick Sight:** not used. The D3 page is the dashboard. If you need Quick Sight, point a dataset at the state in S3.
