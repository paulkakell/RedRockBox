import os
from fastapi import FastAPI, Request, Form
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from .db import init_panel_db, SessionLocal
from .security import (
    get_current_user,
    require_owner,
    verify_password,
    hash_password,
    new_session_token,
)
from .models import User
from .routes import tenants, dns

app = FastAPI(title="RedRockBox")
templates = Jinja2Templates(directory=os.path.join(os.path.dirname(__file__), "templates"))

app.mount("/static", StaticFiles(directory=os.path.join(os.path.dirname(__file__), "static")), name="static")

@app.on_event("startup")
def _startup():
    init_panel_db()

def _base_url():
    return os.getenv("ISPBOX_BASE_URL", "http://localhost:8080")


@app.get("/", response_class=HTMLResponse)
def index(request: Request):
    user = get_current_user(request)
    # If no owner exists, force setup
    db = SessionLocal()
    try:
        owner_exists = db.query(User).filter(User.role == "owner").first() is not None
    finally:
        db.close()

    if not owner_exists:
        return RedirectResponse("/setup", status_code=302)

    if not user:
        return RedirectResponse("/login", status_code=302)

    return templates.TemplateResponse("dashboard.html", {
        "request": request,
        "user": user,
        "base_url": _base_url(),
    })


@app.get("/setup", response_class=HTMLResponse)
def setup_get(request: Request):
    db = SessionLocal()
    try:
        owner_exists = db.query(User).filter(User.role == "owner").first() is not None
    finally:
        db.close()

    if owner_exists:
        return RedirectResponse("/login", status_code=302)

    return templates.TemplateResponse("setup.html", {"request": request})


@app.post("/setup")
def setup_post(
    request: Request,
    email: str = Form(...),
    password: str = Form(...),
):
    db = SessionLocal()
    try:
        owner_exists = db.query(User).filter(User.role == "owner").first() is not None
        if owner_exists:
            return RedirectResponse("/login", status_code=302)

        u = User(
            email=email.strip().lower(),
            password_hash=hash_password(password),
            role="owner",
            tenant_id=None,
            is_active=True,
        )
        db.add(u)
        db.commit()
    finally:
        db.close()

    return RedirectResponse("/login", status_code=302)


@app.get("/login", response_class=HTMLResponse)
def login_get(request: Request):
    user = get_current_user(request)
    if user:
        return RedirectResponse("/", status_code=302)
    return templates.TemplateResponse("login.html", {"request": request})


@app.post("/login")
def login_post(
    request: Request,
    email: str = Form(...),
    password: str = Form(...),
):
    db = SessionLocal()
    try:
        u = db.query(User).filter(User.email == email.strip().lower(), User.is_active == True).first()
        if not u or not verify_password(password, u.password_hash):
            return templates.TemplateResponse("login.html", {"request": request, "error": "Invalid credentials"})

        token = new_session_token()
        u.session_token = token
        db.commit()
    finally:
        db.close()

    resp = RedirectResponse("/", status_code=302)
    resp.set_cookie("redrockbox_session", token, httponly=True, samesite="lax")
    return resp


@app.post("/logout")
def logout_post(request: Request):
    user = get_current_user(request)
    if user:
        db = SessionLocal()
        try:
            u = db.query(User).filter(User.id == user["id"]).first()
            if u:
                u.session_token = None
                db.commit()
        finally:
            db.close()
    resp = RedirectResponse("/login", status_code=302)
    resp.delete_cookie("redrockbox_session")
    return resp


# Routers
app.include_router(tenants.router)
app.include_router(dns.router)
