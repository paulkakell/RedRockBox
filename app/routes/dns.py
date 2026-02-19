from fastapi import APIRouter, Request, Form
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates

from ..db import SessionLocal
from ..models import Tenant, DnsZone, DnsRecord
from ..security import get_current_user, require_owner
from ..pdns_sync import sync_zones

router = APIRouter(prefix="/dns")
templates = Jinja2Templates(directory="app/templates")


def _owner_or_redirect(request: Request):
    user = get_current_user(request)
    if not require_owner(user):
        return None, RedirectResponse("/login", status_code=302)
    return user, None


@router.get("", response_class=HTMLResponse)
def dns_home(request: Request):
    user, redir = _owner_or_redirect(request)
    if redir:
        return redir

    db = SessionLocal()
    try:
        tenants = db.query(Tenant).order_by(Tenant.name.asc()).all()
        zones = db.query(DnsZone).order_by(DnsZone.name.asc()).all()
    finally:
        db.close()

    return templates.TemplateResponse("dns.html", {
        "request": request,
        "user": user,
        "tenants": tenants,
        "zones": zones,
    })


@router.post("/zones/create")
def create_zone(
    request: Request,
    tenant_id: int = Form(...),
    name: str = Form(...),
):
    user, redir = _owner_or_redirect(request)
    if redir:
        return redir

    zname = name.strip().lower().rstrip(".")
    db = SessionLocal()
    try:
        z = DnsZone(tenant_id=int(tenant_id), name=zname, kind="NATIVE", is_active=True)
        db.add(z)
        db.commit()
    finally:
        db.close()

    return RedirectResponse("/dns", status_code=302)


@router.get("/zones/{zone_id}", response_class=HTMLResponse)
def zone_detail(request: Request, zone_id: int):
    user, redir = _owner_or_redirect(request)
    if redir:
        return redir

    db = SessionLocal()
    try:
        zone = db.query(DnsZone).filter(DnsZone.id == int(zone_id)).first()
        if not zone:
            return RedirectResponse("/dns", status_code=302)
        tenant = db.query(Tenant).filter(Tenant.id == zone.tenant_id).first()
        records = db.query(DnsRecord).filter(DnsRecord.zone_id == zone.id).order_by(DnsRecord.name.asc()).all()
    finally:
        db.close()

    return templates.TemplateResponse("dns_zone.html", {
        "request": request,
        "user": user,
        "zone": zone,
        "tenant": tenant,
        "records": records,
    })


@router.post("/zones/{zone_id}/records/create")
def create_record(
    request: Request,
    zone_id: int,
    name: str = Form(...),
    rtype: str = Form(...),
    content: str = Form(...),
    ttl: int = Form(3600),
    prio: str = Form(""),
):
    user, redir = _owner_or_redirect(request)
    if redir:
        return redir

    db = SessionLocal()
    try:
        zone = db.query(DnsZone).filter(DnsZone.id == int(zone_id)).first()
        if not zone:
            return RedirectResponse("/dns", status_code=302)

        rec = DnsRecord(
            zone_id=zone.id,
            name=name.strip().lower().rstrip("."),
            type=rtype.strip().upper(),
            content=content.strip(),
            ttl=int(ttl or 3600),
            prio=int(prio) if prio.strip().isdigit() else None,
            disabled=False,
        )
        db.add(rec)
        db.commit()
    finally:
        db.close()

    return RedirectResponse(f"/dns/zones/{zone_id}", status_code=302)


@router.post("/sync")
def sync_dns(request: Request):
    user, redir = _owner_or_redirect(request)
    if redir:
        return redir

    db = SessionLocal()
    try:
        zones = db.query(DnsZone).filter(DnsZone.is_active == True).all()
        desired = []
        for z in zones:
            recs = db.query(DnsRecord).filter(DnsRecord.zone_id == z.id, DnsRecord.disabled == False).all()
            # Ensure SOA + NS exist if user did not add them
            base = z.name.rstrip(".")
            default_ns1 = f"ns1.{base}"
            default_ns2 = f"ns2.{base}"
            soa_content = f"{default_ns1} hostmaster.{base} 1 10800 3600 604800 3600"

            has_soa = any(r.type.upper() == "SOA" and r.name.rstrip(".") == base for r in recs)
            has_ns = any(r.type.upper() == "NS" and r.name.rstrip(".") == base for r in recs)

            zone_records = []
            if not has_soa:
                zone_records.append({"name": base, "type": "SOA", "content": soa_content, "ttl": 3600, "prio": None, "disabled": 0})
            if not has_ns:
                zone_records.append({"name": base, "type": "NS", "content": default_ns1 + ".", "ttl": 3600, "prio": None, "disabled": 0})
                zone_records.append({"name": base, "type": "NS", "content": default_ns2 + ".", "ttl": 3600, "prio": None, "disabled": 0})

            # Add user records
            for r in recs:
                zone_records.append({
                    "name": r.name,
                    "type": r.type,
                    "content": r.content,
                    "ttl": r.ttl,
                    "prio": r.prio,
                    "disabled": 0,
                })

            desired.append({"name": base, "kind": z.kind, "records": zone_records})
    finally:
        db.close()

    sync_zones(desired)
    return RedirectResponse("/dns", status_code=302)
