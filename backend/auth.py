import secrets
from fastapi import HTTPException, Depends
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from backend.config import settings

basic = HTTPBasic(auto_error=False)

def require_admin(credentials: HTTPBasicCredentials = Depends(basic)):
    if not settings.admin_password:
        raise HTTPException(503, "Dashboard authentication is not configured")
    if not credentials:
        raise HTTPException(401, "Human reviewer authentication required",
                            headers={"WWW-Authenticate": "Basic"})
    ok_user = secrets.compare_digest(credentials.username, settings.admin_username)
    ok_pass = secrets.compare_digest(credentials.password, settings.admin_password)
    if not (ok_user and ok_pass):
        raise HTTPException(401, "Invalid reviewer credentials",
                            headers={"WWW-Authenticate": "Basic"})
    return credentials.username
