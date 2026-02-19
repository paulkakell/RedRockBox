import os
import sqlite3
from datetime import datetime

PDNS_DB_PATH = os.getenv("ISPBOX_PDNS_DB", "/data/pdns.db")

PDNS_SCHEMA = [
    # Minimal PowerDNS SQLite schema for gsqlite3 backend
    """CREATE TABLE IF NOT EXISTS domains (
        id INTEGER PRIMARY KEY,
        name VARCHAR(255) NOT NULL,
        master VARCHAR(128) DEFAULT NULL,
        last_check INTEGER DEFAULT NULL,
        type VARCHAR(6) NOT NULL,
        notified_serial INTEGER DEFAULT NULL,
        account VARCHAR(40) DEFAULT NULL
    );""",
    """CREATE UNIQUE INDEX IF NOT EXISTS name_index ON domains(name);""",
    """CREATE TABLE IF NOT EXISTS records (
        id INTEGER PRIMARY KEY,
        domain_id INTEGER DEFAULT NULL,
        name VARCHAR(255) DEFAULT NULL,
        type VARCHAR(10) DEFAULT NULL,
        content VARCHAR(65535) DEFAULT NULL,
        ttl INTEGER DEFAULT NULL,
        prio INTEGER DEFAULT NULL,
        change_date INTEGER DEFAULT NULL,
        disabled BOOLEAN DEFAULT 0,
        ordername VARCHAR(255),
        auth BOOLEAN DEFAULT 1
    );""",
    """CREATE INDEX IF NOT EXISTS rec_name_index ON records(name);""",
    """CREATE INDEX IF NOT EXISTS nametype_index ON records(name,type);""",
    """CREATE INDEX IF NOT EXISTS domain_id ON records(domain_id);""",
    """CREATE TABLE IF NOT EXISTS supermasters (
        ip VARCHAR(64) NOT NULL,
        nameserver VARCHAR(255) NOT NULL,
        account VARCHAR(40) NOT NULL
    );""",
    """CREATE TABLE IF NOT EXISTS comments (
        id INTEGER PRIMARY KEY,
        domain_id INTEGER NOT NULL,
        name VARCHAR(255) NOT NULL,
        type VARCHAR(10) NOT NULL,
        modified_at INT NOT NULL,
        account VARCHAR(40) NOT NULL,
        comment TEXT NOT NULL
    );""",
    """CREATE TABLE IF NOT EXISTS domainmetadata (
        id INTEGER PRIMARY KEY,
        domain_id INT NOT NULL,
        kind VARCHAR(32),
        content TEXT
    );""",
    """CREATE TABLE IF NOT EXISTS cryptokeys (
        id INTEGER PRIMARY KEY,
        domain_id INT NOT NULL,
        flags INT NOT NULL,
        active BOOL,
        content TEXT
    );""",
    """CREATE TABLE IF NOT EXISTS tsigkeys (
        id INTEGER PRIMARY KEY,
        name VARCHAR(255),
        algorithm VARCHAR(50),
        secret VARCHAR(255)
    );""",
]

def _connect():
    os.makedirs(os.path.dirname(PDNS_DB_PATH), exist_ok=True)
    conn = sqlite3.connect(PDNS_DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def ensure_schema():
    conn = _connect()
    try:
        cur = conn.cursor()
        for stmt in PDNS_SCHEMA:
            cur.execute(stmt)
        conn.commit()
    finally:
        conn.close()

def sync_zones(desired_zones: list[dict]):
    """
    desired_zones: [
      {
        "name": "example.com",
        "kind": "NATIVE",
        "records": [
          {"name":"example.com","type":"SOA","content":"ns1.example.com hostmaster.example.com 1 10800 3600 604800 3600","ttl":3600,"prio":None,"disabled":0},
          ...
        ]
      }, ...
    ]

    Prototype strategy:
    - Ensure schema
    - Upsert domains
    - Replace records for each domain with desired set
    """
    ensure_schema()
    now = int(datetime.utcnow().timestamp())
    conn = _connect()
    try:
        cur = conn.cursor()
        for z in desired_zones:
            name = z["name"].rstrip(".")
            kind = (z.get("kind") or "NATIVE").upper()

            cur.execute("SELECT id FROM domains WHERE name = ?", (name,))
            row = cur.fetchone()
            if row:
                domain_id = int(row["id"])
                cur.execute("UPDATE domains SET type=? WHERE id=?", (kind, domain_id))
            else:
                cur.execute("INSERT INTO domains(name, type) VALUES(?,?)", (name, kind))
                domain_id = cur.lastrowid

            # Replace records
            cur.execute("DELETE FROM records WHERE domain_id = ?", (domain_id,))
            for r in z.get("records", []):
                cur.execute(
                    """INSERT INTO records(domain_id,name,type,content,ttl,prio,change_date,disabled,auth)
                         VALUES(?,?,?,?,?,?,?,?,1)""",
                    (
                        domain_id,
                        r["name"].rstrip("."),
                        r["type"].upper(),
                        r["content"],
                        int(r.get("ttl") or 3600),
                        r.get("prio"),
                        now,
                        1 if r.get("disabled") else 0,
                    )
                )
        conn.commit()
    finally:
        conn.close()
