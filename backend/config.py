import os
from dataclasses import dataclass

@dataclass(frozen=True)
class Settings:
    database_url: str = os.getenv("DATABASE_URL", "sqlite:///./gateway.db")
    mcp_integration_token: str = os.getenv("MCP_INTEGRATION_TOKEN", "")
    admin_username: str = os.getenv("ADMIN_USERNAME", "reviewer")
    admin_password: str = os.getenv("ADMIN_PASSWORD", "")
    hiring_lab_base_url: str = os.getenv(
        "HIRING_LAB_BASE_URL",
        "https://lab.hiring.theagilemonkeys.com/api/private/projects/eb59d1c7-3e16-488c-a275-0e9dd5030e9c",
    )
    public_mcp_url: str = os.getenv("PUBLIC_MCP_URL", "https://bcp-safe-action-gateway.onrender.com")
    hiring_lab_project_key: str = os.getenv("HIRING_LAB_PROJECT_KEY", "")
    proposal_ttl_minutes: int = int(os.getenv("PROPOSAL_TTL_MINUTES", "15"))
    max_transfer_amount: float = float(os.getenv("MAX_TRANSFER_AMOUNT", "1000000"))

settings = Settings()
