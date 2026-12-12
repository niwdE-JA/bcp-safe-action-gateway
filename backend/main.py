from pathlib import Path
from fastapi import FastAPI, Depends, HTTPException
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from backend.db import init_db
from backend.auth import require_admin
from backend.models import DecisionRequest
from backend.service import list_pending, get_transfer, decide_transfer, audit_events
from backend.mcp_server import create_mcp_app, mcp
from contextlib import asynccontextmanager

# Build the MCP app first. This initializes its session manager.
mcp_app = create_mcp_app()

@asynccontextmanager
async def lifespan(app: FastAPI):
    async with mcp.session_manager.run():
        yield

app = FastAPI(
    title="BCP Safe Action Gateway",
    version="1.0.0",
    lifespan=lifespan,
)

init_db()
STATIC = Path(__file__).parent / "static"

@app.get("/health")
def health():
    return {"status": "ok", "simulation_only": True}

@app.get("/", response_class=HTMLResponse)
def dashboard():
    return (STATIC / "index.html").read_text()

@app.get("/api/transfers")
def transfers(user=Depends(require_admin)):
    return list_pending()

@app.get("/api/transfers/{transfer_id}")
def transfer_detail(transfer_id: str, user=Depends(require_admin)):
    row = get_transfer(transfer_id)
    if not row:
        raise HTTPException(404, "Transfer not found")
    return {"transfer": row, "events": audit_events(transfer_id)}

@app.post("/api/transfers/{transfer_id}/decision")
def transfer_decision(transfer_id: str, body: DecisionRequest, user=Depends(require_admin)):
    try:
        return decide_transfer(transfer_id, body.decision, body.confirmation_phrase)
    except LookupError as e:
        raise HTTPException(404, str(e))
    except ValueError as e:
        raise HTTPException(409, str(e))

# FastMCP already serves its Streamable HTTP endpoint at /mcp. Mount at the
# root (after the FastAPI routes) so the endpoint is /mcp, not /mcp/mcp.
app.mount("/", mcp_app, name="mcp")
