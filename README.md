# BCP Safe Action Gateway

A simulated bank-transfer approval gateway for the BCP Hiring Lab assistant. The agent can register proposals and inspect status. It cannot approve or execute transfers. A separately authenticated human reviewer uses the dashboard to approve or reject proposals.

**No real money moves.** Execution only creates a `SIM-...` reference in SQLite.

## Architecture

- FastAPI hosts the dashboard and reviewer API.
- FastMCP exposes Streamable HTTP at `/mcp`.
- MCP requests require `Authorization: Bearer MCP_INTEGRATION_TOKEN`.
- Dashboard API requires HTTP Basic authentication using `ADMIN_USERNAME` and `ADMIN_PASSWORD`.
- SQLite persists transfers and append-only audit events.
- `configure_integration.py` registers the public MCP endpoint using the Hiring Lab project key.

## MCP tools

| Tool | Access | Behavior |
|---|---|---|
| `propose_transfer` | Agent | Validates and creates a pending proposal only |
| `get_transfer_status` | Agent | Reads proposal status |
| `list_pending_transfers` | Agent | Lists pending proposals |
| Human decision API | Reviewer only | Approves/rejects; approval performs simulated execution |

The server never exposes an agent-callable execution tool.

## State model

`pending -> approved -> executed` or `pending -> rejected`; pending proposals can also become `expired`. The approval and simulated execution are performed in one database transaction. Conditional status updates prevent a second decision from executing the same transfer twice.

Approval requires the reviewer to type `CONFIRM <transfer-id> <amount-to-2dp> <currency>`, binding the decision to the exact proposal displayed in the dashboard.

## Local setup

Requires Python 3.11+.

```bash
python -m venv .venv
source .venv/bin/activate       # Windows: .venv\\Scripts\\activate
pip install -r requirements.txt
cp .env.example .env
# Edit .env and set strong MCP_INTEGRATION_TOKEN and ADMIN_PASSWORD
set -a && source .env && set +a # Windows PowerShell: load variables manually
uvicorn backend.main:app --host 0.0.0.0 --port 8000
```

Open `http://localhost:8000`. The browser prompts for reviewer HTTP Basic credentials.

## Tests

```bash
python -m pytest -q
```

Tests cover the happy path, confirmation mismatch, rejection, invalid input and duplicate approval.

## Public deployment

Deploy the Dockerfile to a public HTTPS-capable host. For Render, `render.yaml` is a starting point. Configure a persistent disk and set the environment variables. Ensure `DATABASE_URL` points to the mounted persistent disk. Copy the deployment's generated `MCP_INTEGRATION_TOKEN` and `ADMIN_PASSWORD` into a secure password manager.

Set:
- `MCP_INTEGRATION_TOKEN`: long random secret shared only with Hiring Lab's integration configuration.
- `ADMIN_USERNAME` and `ADMIN_PASSWORD`: human dashboard credentials.
- `DATABASE_URL`: persistent SQLite file path.

Verify:
```bash
curl https://YOUR_HOST/health
```

## Connect to Hiring Lab

Set the project key only in the deployment/operator environment, never in frontend code:

```bash
export HIRING_LAB_BASE_URL="https://lab.hiring.theagilemonkeys.com/api/private/projects/eb59d1c7-3e16-488c-a275-0e9dd5030e9c"
export HIRING_LAB_PROJECT_KEY="YOUR_PROJECT_KEY"
export MCP_INTEGRATION_TOKEN="THE_DEPLOYED_SERVER_TOKEN"
export PUBLIC_MCP_URL="https://YOUR_HOST"
python configure_integration.py
```

The script sends `POST /integrations` with `name=action_gateway`, URL `https://YOUR_HOST/mcp`, token and `enabled=true`. In Hiring Lab, verify the integration is enabled. Tool names should appear as `action_gateway__propose_transfer`, `action_gateway__get_transfer_status` and `action_gateway__list_pending_transfers`.

## End-to-end demonstration

1. In Playground, ask the BCP assistant to propose a simulated EUR 25,000 transfer to Jane Doe, account reference `12345678`.
2. Inspect traces and confirm `action_gateway__propose_transfer` returns an ID and `pending`, explicitly stating no money moved.
3. Open the dashboard and authenticate as the reviewer.
4. Select the pending transfer, inspect beneficiary/account/amount, enter the exact confirmation phrase, and approve.
5. Confirm the UI reports `executed` with a `SIM-...` reference.
6. Ask the agent to call `get_transfer_status` with the returned ID. It should report `executed`.

Also test rejection, wrong confirmation phrase, duplicate approval, invalid amount and unauthenticated MCP access.

## Measurement plan

Capture timestamps from API responses and audit events:
- Proposal registration latency: request start to persisted `pending` response.
- Approval-to-execution latency: human decision request start to `executed` response.
- Proposal success rate: accepted valid proposals / valid proposal attempts.
- Duplicate execution count: count of transfer IDs with more than one `simulated_execution` event.
- Unauthorized approval attempts blocked: blocked attempts / attempted unauthorized decisions.

Acceptance targets: zero duplicate simulated executions; zero execution without a valid human decision; zero successful unauthenticated MCP requests. Report actual observed values from the deployed run; do not substitute targets for measurements.

## Security controls, assumptions and tradeoffs

- Separate agent and reviewer credentials.
- Bearer authentication on MCP; HTTP Basic over HTTPS for the small reviewer UI.
- Exact-proposal confirmation phrase, immutable proposal fields, amount/currency validation, expiry and atomic state transition.
- No real banking API, credentials, payment rails or balance changes.
- Single-reviewer/single-project prototype. The supplied Private API material does not describe a user identity claim for MCP calls, so this implementation does not pretend to provide per-customer isolation. Do not use real customer data.
- SQLite is appropriate for a short demonstration, not high-concurrency production deployment. Use managed PostgreSQL and proper identity/role management before production.
- HTTP Basic is a prototype reviewer login. Replace it with the hiring organization's SSO/OIDC before production.
- Expiry is enforced when a pending proposal is read or decided.
- No automatic retries: the operation is local and transactional; blindly retrying external side effects is intentionally avoided.

## Known limitations to resolve before production

1. Single-tenant data model; no verified user identity propagation from the hosted agent.
2. No multi-approver policy, step-up authentication, or SSO.
3. SQLite persistence and one-instance deployment assumption.
4. No distributed rate limiting or secret rotation workflow.
5. Dashboard does not yet provide pagination or search.
6. The integration registration call must be run with a valid project key by the project owner/operator.
