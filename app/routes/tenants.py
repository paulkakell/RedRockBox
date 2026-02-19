from fastapi import APIRouter, Request, Form
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates

from ..db import SessionLocal
from ..models import Tenant, User
from ..security import get_current_user, require_owner, hash_password

router = APIRouter(prefix="/tenants")
templates = Jinja2Templates(directory="app/templates")


def _owner_or_redirect(request: Request):
    user = get_current_user(request)
    if not require_owner(user):
        return None, RedirectResponse("/login", status_code=302)
    return user, None


@router.get("", response_class=HTMLResponse)
def list_tenants(request: Request):
    user, redir = _owner_or_redirect(request)
    if redir:
        return redir

    db = SessionLocal()
    try:
        tenants = db.query(Tenant).order_by(Tenant.name.asc()).all()
    finally:
        db.close()

    return templates.TemplateResponse("tenants.html", {
        "request": request,
        "user": user,
        "tenants": tenants,
    })


@router.post("/create")
def create_tenant(
    request: Request,
    name: str = Form(...),
    admin_email: str = Form(...),
    admin_password: str = Form(...),
):
    user, redir = _owner_or_redirect(request)
    if redir:
        return redir

    db = SessionLocal()
    try:
        t = Tenant(name=name.strip())
        db.add(t)
        db.commit()
        db.refresh(t)

        u = User(
            email=admin_email.strip().lower(),
            password_hash=hash_password(admin_password),
            role="tenant_admin",
            tenant_id=t.id,
            is_active=True,
        )
        db.add(u)
        db.commit()
    finally:
        db.close()

    return RedirectResponse("/tenants", status_code=302)
