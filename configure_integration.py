"""Register/enable the MCP integration in the assigned Hiring Lab project."""
import os, sys, requests

base = os.environ["HIRING_LAB_BASE_URL"].rstrip("/")
key = os.environ["HIRING_LAB_PROJECT_KEY"]
url = os.environ["PUBLIC_MCP_URL"].rstrip("/")
token = os.environ["MCP_INTEGRATION_TOKEN"]
if not url.startswith("https://"):
    raise SystemExit("PUBLIC_MCP_URL must use HTTPS")
if not token:
    raise SystemExit("MCP_INTEGRATION_TOKEN is required")
r = requests.post(base + "/integrations",
    headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
    json={"data":{"name":"action_gateway","url":url+"/mcp","token":token,"enabled":True}},
    timeout=30)
print("HTTP", r.status_code)
print(r.text)
r.raise_for_status()
