# Amazon Quick: tiny multi-agent demo (CSV → group by → D3 report)

This demo shows four agents in Amazon Quick, each calling one deterministic Python tool. The input comes from a front-end form: a CSV file, a group-by column and a minimum value. The output is a rendered D3 page. A chat agent can then re-run any tool from chat.

**The rule this demo shows:** the LLM only passes small parameters (`run_id`, column names, numbers). Python does every calculation. Data moves between agents through S3, not through the LLM.

## Files

| File | What it is |
|---|---|
| `lambda_function.py` | The 4 tools (about 10 lines each) plus the Lambda entry point. Paste it into the Lambda console. |
| `tools.json` | Tool schemas. Paste them into AgentCore Gateway. |
| `sales.csv` | 10-row sample input. |
| `test_local.py` | Runs all 4 tools on your laptop without AWS and writes the report. |

## How the agents depend on each other (not a straight line)

```mermaid
flowchart LR
  F[/Flow form: CSV file, group_by, min_units/] --> L
  L[Loader agent<br/>load_csv] -->|run_id + schema| FI[Filter agent<br/>filter_rows]
  L -->|schema: valid columns?| G[Grouper agent<br/>group_sum]
  FI -->|filtered rows| G
  L -->|row count| R[Renderer agent<br/>render_report]
  FI -->|kept / dropped| R
  G -->|groups| R
  R --> OUT[/D3 report URL + markdown table/]
  C[Chat agent<br/>all 4 tools] -. re-run by run_id .-> FI & G & R
```

- The **Filter** agent needs the **Loader's** schema. It refuses a non-numeric column.
- The **Grouper** needs **both** the Loader (column check) and the Filter (it reads the filtered rows). Calling it before Filter returns `call filter_rows first`.
- The **Renderer** fans in from all three.
- The **Chat** agent can jump back into the middle. For example, "same run, group by product" re-calls only Grouper and Renderer.

---

# Step-by-step build (about 45 minutes)

> **About the labels:** Quick's UI changes often. The labels below come from the AWS docs as of Dec 2026. Where I could not confirm a label, the step is marked *(label may differ)*. Use one AWS region for everything, for example **us-east-1**, and make sure it is the region where your Quick account lives.

## Step 0 — Try it locally (2 min, optional)

```bash
python3 test_local.py
```
Expected output: `all checks passed` followed by a `file://…/report.html` path. Open that path in a browser to see the report you will get from Quick.

## Step 1 — S3 bucket (stores each run's data and the report)

1. Open the AWS Console and go to **S3**, then **Create bucket**.
2. Set **Bucket name** to `quick-demo-<yourname>-123`. It must be globally unique.
3. Leave **Block all public access** ON. The report is shared through a presigned link, so the bucket stays private.
4. Click **Create bucket**.

## Step 2 — Lambda function (the 4 tools)

1. Go to **Lambda**, then **Create function**, then **Author from scratch**.
   - **Function name:** `quick-demo-tools`
   - **Runtime:** Python 3.12 (or newer)
   - Click **Create function**.
2. In the **Code** tab, open `lambda_function.py`, delete its contents and paste in this repo's `lambda_function.py`. Click **Deploy**.
3. Go to **Configuration**, then **General configuration**, then **Edit**. Set **Timeout** to `15 sec` and click **Save**.
4. Go to **Configuration**, then **Environment variables**, then **Edit**, then **Add environment variable**. Set key `BUCKET` to your bucket name and click **Save**.
5. Go to **Configuration**, then **Permissions**, and click the **Role name** link. In IAM, choose **Add permissions**, then **Create inline policy**, then **JSON**. Paste the policy below with your bucket name, click **Next**, name it `quick-demo-s3`, then click **Create policy**.

```json
{
  "Version": "2012-10-17",
  "Statement": [{
    "Effect": "Allow",
    "Action": ["s3:GetObject", "s3:PutObject"],
    "Resource": "arn:aws:s3:::YOUR-BUCKET-NAME/*"
  }]
}
```

> Don't use the Lambda console **Test** button. The function reads the tool name from the gateway's context, so a console test returns an error. Test from Step 5 instead.

## Step 3 — AgentCore Gateway (turns the Lambda into an MCP server Quick can call)

1. Open the **Amazon Bedrock AgentCore** console. Under **Resources** choose **Gateways**, then **Create gateway**.
2. **Gateway details:** keep the generated name, or use `quick-demo-gateway`.
3. **Inbound Auth configurations:** choose **Quick create configurations with Cognito**.
4. **Permissions:** choose **Use an IAM service role**, then **Create and use a new service role**.
5. **Target** section:
   - **Target name:** `tools`. Use exactly this name; the Lambda strips the `tools___` prefix from tool names.
   - **Target type:** Lambda *(label may differ)*. Pick the `quick-demo-tools` function ARN.
   - **Tool schema:** choose inline / define inline *(label may differ)* and paste the whole of `tools.json`.
   - **Outbound Auth configurations:** keep the default (IAM role of the gateway).
6. Click **Create gateway**.
7. Open the gateway and copy its **Gateway URL / endpoint**. It ends in `/mcp`. Save it in a notepad as **MCP_URL**.

> If Quick later shows an invoke-permission error, open the gateway's service role in IAM and make sure it allows `lambda:InvokeFunction` on `quick-demo-tools`.

## Step 4 — Get the Cognito credentials Quick will use

The quick-create in Step 3 made a Cognito user pool for you. *(The exact console path may differ.)*

1. Open the **Cognito** console, then **User pools**, and pick the pool AgentCore just created (its name contains your gateway name or "agentcore").
2. Go to **App integration**, then **App clients**, and open the client. Copy the **Client ID** and **Client secret**.
3. Open **Domain** (under App integration or Branding) and copy the domain, for example `https://xxxx.auth.us-east-1.amazoncognito.com`.
   Your **Token URL** is that domain followed by `/oauth2/token`.

You now have four values: **MCP_URL**, **Client ID**, **Client secret** and **Token URL**.

## Step 5 — Connect the tools to Quick

1. In Amazon Quick, go to **Customize**, then the **Connectors** tab, then **Create**, then **Cloud connector**, then choose **Model Context Protocol (MCP)**.
2. Fill in the form:
   - **Name:** `Demo Tools`
   - **MCP server endpoint:** MCP_URL
   - **Connection type:** Public network
   - Click **Next**.
3. Auth method: **Service authentication (Service-to-Service)**. Fill in **Client ID**, **Client Secret** and **Token URL**, then click **Create and continue**.
4. Review the tool list. You should see `load_csv`, `filter_rows`, `group_sum` and `render_report`, possibly with a `tools___` prefix. Turn all 4 on and click **Next**.

**Smoke test:** open Quick chat, attach the `Demo Tools` connector, paste the contents of `sales.csv` and type: *"call load_csv with this CSV"*. You should get back a `run_id` and `row_count: 10`.

## Step 6 — Create the 4 agents (each allowed only ONE tool)

For each agent below:
1. Go to **Customize**, then the **Agents** tab, then **Create**, then **From chat**, and type "skip". Or open the editor directly.
2. **Instructions** tab: fill in **Name**, **Description** and **Instructions** from the table below.
3. **Capabilities** tab: turn **Web search** OFF. Under **Connectors**, choose `Demo Tools` and enable **only the one tool** listed for that agent.
4. Click **Publish**.

| Agent | Tool | Instructions (paste) |
|---|---|---|
| **Loader** | `load_csv` | You load data. Call `load_csv` with the exact CSV text you are given, unchanged. Never summarize or compute anything yourself. Reply with the tool's JSON only. |
| **Filter** | `filter_rows` | You filter data. Call `filter_rows` with the run_id, column and min_value you are given. If the tool returns an error, reply with the error. Never compute anything yourself. Reply with the tool's JSON only. |
| **Grouper** | `group_sum` | You group data. Call `group_sum` with the run_id, group_by and metric you are given. Never add, sort or round numbers yourself. Reply with the tool's JSON only. |
| **Renderer** | `render_report` | You publish the report. Call `render_report` with the run_id and title. Reply with the `report_url` as a clickable link, then the `markdown` table exactly as returned. |

Then create a fifth agent for chat:

| Agent | Tools | Instructions |
|---|---|---|
| **Sales Chat** | all 4 | You answer questions about a sales CSV using ONLY the Demo Tools. Never calculate numbers yourself. Order of calls: load_csv → filter_rows → group_sum → render_report. If the user gives a run_id, reuse it and only re-run the steps that change (e.g. new group_by → group_sum then render_report). Always end with the report link. |

## Step 7 — Build the Flow (the front-end form plus multi-agent run)

1. Go to **Customize**, then the **Flows** tab, then **Create**.
2. **Inputs** (these become the form the user fills in):
   - `sales_file`: type **file**, required
   - `group_by`: type **text**, default `region`
   - `min_units`: type **number**, default `5`
3. Add the steps. They are **Agent steps**. In each step, set **Capabilities** to **Specific items** and pick only that step's agent. Type `@` in a prompt to insert an input or the output of an earlier step *(the reference syntax may look like `@{step_id}`)*.

   | # | Step name | Agent | Prompt |
   |---|---|---|---|
   | 1 | Load | Loader | Load this CSV: @sales_file |
   | 2 | Filter | Filter | run_id from @Load. column = `units`, min_value = @min_units |
   | 3 | Check | **Condition** (flow logic) | If @Filter says `kept` is 0, go to step 5 with title "No rows matched". Otherwise continue. |
   | 4 | Group | Grouper | run_id from @Load, group_by = @group_by, metric = `units` |
   | 5 | Render | Renderer | run_id from @Load, title = "Units by @group_by (units ≥ @min_units)" |

   The Group step reads from **both** Load (run_id and schema) and Filter (filtered rows): that is the interdependency. The Condition step lets the flow skip an agent.
4. *(Optional)* **Validations** on the Group step: add the rule "output contains `groups`" and set **Max retries** to 1.
5. **Outputs:** add one output, `report`, mapped to @Render.
6. Click **Run**. Upload `sales.csv`, keep `region` and `5`, then click **Run**.
   Expected result: a link to the report, plus this table: South 23, East 20, West 20, North 18.
7. Click **Publish**, then **Share**. Add teammates as **Viewer** and click **Share**. They get the same form and **Run** button.

## Step 8 — Demo script (3 minutes)

1. **Flow:** upload the CSV, choose group_by `region` and min_units `5`, and click Run. Show each agent step light up, then open the D3 link.
2. **Determinism:** run again with the same inputs. You get the same numbers, and a new run_id.
3. **Error handling:** run with group_by `colour`. The Grouper returns `'colour' not a column`, which is a Python error, not an LLM guess.
4. **Chat:** open **Sales Chat** and say: "run_id <id>, now group by product". Only Grouper and Renderer re-run.
5. **Proof:** open the S3 bucket and go to `runs/<run_id>/`. You'll see `meta.json`, `filtered.json`, `groups.json` and `report.html`: one file per agent's work.

## Troubleshooting

| Symptom | Fix |
|---|---|
| Quick lists no tools | Check the gateway target status, then open the connector page in Quick and click **Sync**. |
| `KeyError: 'bedrockAgentCoreToolName'` | You used the Lambda Test button. Test through Quick instead. |
| `AccessDenied` on S3 | Check the Step 2.5 policy: the bucket name must match exactly and end with `/*`. |
| Report link expired | Presigned links last about 1 hour. Re-run `render_report`, or use CloudFront for a permanent link. |
| LLM "summarized" the CSV in Load | Keep the CSV small, or tighten the Loader instruction: "pass the text unchanged". This is the only step where data passes through the LLM. |
| Task timed out | Raise the Lambda timeout (Step 2.3). |

## What was skipped on purpose
- **CloudFront and permanent links:** add them if the report must live longer than about an hour.
- **Quick Sight dashboard:** for a native dashboard, point a Quick Sight dataset at `runs/*/groups.json` in S3.
- **Quick Flows "Deterministic steps" (code steps):** these could replace Lambda for pure-Python logic, but their docs were not reachable when this was written, so this demo uses Lambda tools.
