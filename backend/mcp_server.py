import secrets
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse
from mcp.server.fastmcp import FastMCP
from backend.config import settings
from backend.db import init_db
from backend.models import TransferProposal
from backend.service import propose_transfer as register_transfer, get_transfer, list_pending
from mcp.server.transport_security import TransportSecuritySettings

mcp = FastMCP(
    "BCP Safe Action Gateway",
    transport_security=TransportSecuritySettings(
        enable_dns_rebinding_protection=True,
        allowed_hosts=[
            "localhost:*",
            "127.0.0.1:*",
            settings.public_mcp_url.removeprefix("https://"),
            f"{settings.public_mcp_url.removeprefix("https://")}:*",
        ],
    ),
)

@mcp.tool()
def propose_transfer(beneficiary: str, account_reference: str, amount: float,
                     currency: str, reference: str = "") -> dict:
    """Register a simulated bank transfer proposal for human review. This tool NEVER executes a transfer.
    Returns the proposal ID and pending status. The agent must not claim money was sent."""
    payload = TransferProposal(beneficiary=beneficiary, account_reference=account_reference,
                               amount=amount, currency=currency, reference=reference or None)
    row = register_transfer(payload)
    return {"id": row["id"], "status": row["status"], "amount": row["amount"],
            "currency": row["currency"], "beneficiary": row["beneficiary"],
            "expires_at": row["expires_at"],
            "message": "Transfer proposal registered. Human approval is required; no money has moved."}

@mcp.tool()
def get_transfer_status(transfer_id: str) -> dict:
    """Get the status of a previously proposed transfer by its exact ID."""
    row = get_transfer(transfer_id)
    if not row:
        return {"error": "not_found", "transfer_id": transfer_id}
    return {k: row[k] for k in ("id","beneficiary","account_reference","amount","currency",
                                "status","created_at","expires_at","approved_at","executed_at",
                                "execution_reference")}

@mcp.tool()
def list_pending_transfers() -> list:
    """List transfers awaiting human review. Does not approve or execute them."""
    return [{k: row[k] for k in ("id","beneficiary","account_reference","amount","currency",
                                 "status","created_at","expires_at")} for row in list_pending()]

class BearerAuthMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request, call_next):
        expected = settings.mcp_integration_token
        supplied = request.headers.get("authorization", "")
        token = supplied.removeprefix("Bearer ").strip() if supplied.startswith("Bearer ") else ""
        if not expected or not secrets.compare_digest(token, expected):
            return JSONResponse({"error": "unauthorized"}, status_code=401)
        return await call_next(request)

def create_mcp_app():
    if not settings.mcp_integration_token:
        raise RuntimeError("MCP_INTEGRATION_TOKEN must be configured")
    init_db()
    app = mcp.streamable_http_app()
    app.add_middleware(BearerAuthMiddleware)
    return app
