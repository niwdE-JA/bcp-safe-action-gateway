import os, tempfile, pytest
os.environ["DATABASE_URL"] = "sqlite:///" + tempfile.mktemp(suffix=".db")
os.environ["MCP_INTEGRATION_TOKEN"] = "test-mcp-token"
os.environ["ADMIN_PASSWORD"] = "test-admin-password"
from backend.db import init_db
@pytest.fixture(autouse=True)
def setup_db():
    init_db()
    yield
