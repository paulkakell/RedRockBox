# RedRockBox

RedRockBox is a single-container, plug-and-play ISP control panel inspired by ISPConfig, designed for small-scale deployments.
It runs a web UI for configuration and manages bundled services inside the same container.

Current scope (this repository)
- Owner + multi-tenant accounts
- Built-in authoritative DNS (PowerDNS + SQLite backend)
- DNS zone + record management from the web UI
- Minimal “Apply/Sync” engine that reconciles desired state into the PowerDNS database
- Foundation for adding web hosting, mail, and database provisioning in the same pattern

This is an initial project scaffold you can extend. It is intentionally conservative and easy to understand.

## Quick start

1. Build and run:

```bash
docker compose up -d --build
```

2. Open the panel:

- http://localhost:8080

3. First-run setup:
- Create the Owner account on the setup page
- Add tenants
- Add zones and DNS records
- Click “Sync DNS” to push desired state into PowerDNS

## Ports

- 8080: panel (nginx reverse proxy to the app)
- 53/tcp, 53/udp: authoritative DNS (PowerDNS)

## Data persistence

- ./data/panel.db: panel state (SQLite)
- ./data/pdns.db: PowerDNS zone database (SQLite)
- ./data/logs/: logs

## Notes

- PowerDNS is configured as an authoritative nameserver with the gsqlite3 backend.
- PowerDNS reads the SQLite DB directly; in most cases it does not require reloads after record changes.
- “Sync DNS” currently recreates zone contents from desired state (safe for a prototype). You can evolve it into a diff-based reconciler later.

## Roadmap suggestions

- Web hosting: Nginx vhosts + ACME + per-tenant document roots
- Mail: Postfix + Dovecot + Rspamd (with careful resource toggles)
- Database provisioning: MariaDB with per-tenant DB/user creation
- Quotas and billing hooks
- 2FA for Owner, IP allowlists, and stronger audit trails

## Development

```bash
docker compose up --build
docker compose logs -f
```

App code lives in `app/`.
Templates live in `app/templates/`.
Static assets live in `app/static/`.
