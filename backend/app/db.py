"""Tiny persistence layer: SQLite locally, Postgres/Supabase in prod."""
import json
import time
from contextlib import contextmanager

from sqlalchemy import (
    Boolean,
    Column,
    Float,
    Integer,
    MetaData,
    String,
    Table,
    Text,
    create_engine,
    select,
    update,
)

from . import config

url = config.DATABASE_URL
if url.startswith("postgres://"):
    url = url.replace("postgres://", "postgresql+psycopg://", 1)
elif url.startswith("postgresql://"):
    url = url.replace("postgresql://", "postgresql+psycopg://", 1)

# prepare_threshold=None: Supabase's transaction pooler (pgbouncer) can't do server-side prepared statements.
connect_args = {"check_same_thread": False} if url.startswith("sqlite") else {"prepare_threshold": None}
engine = create_engine(url, pool_pre_ping=True, connect_args=connect_args)
meta = MetaData()

scans = Table(
    "scans",
    meta,
    Column("id", String(64), primary_key=True),  # unguessable; acts as access token
    Column("domain", String(255), nullable=False),
    Column("status", String(16), nullable=False),  # queued|running|done|failed
    Column("progress_done", Integer, default=0),
    Column("progress_total", Integer, default=0),
    Column("stage", String(64), default=""),
    Column("unlocked", Boolean, default=False),
    Column("plan", String(32)),
    Column("result", Text),  # JSON
    Column("error", Text),
    Column("client_ip", String(64)),
    Column("created_at", Float, default=time.time),
)

payments = Table(
    "payments",
    meta,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("provider", String(16), nullable=False),
    Column("provider_ref", String(128), nullable=False, unique=True),
    Column("scan_id", String(64)),
    Column("plan", String(32)),
    Column("email", String(255)),
    Column("amount", Integer),
    Column("currency", String(8)),
    Column("created_at", Float, default=time.time),
)

meta.create_all(engine)


@contextmanager
def conn():
    with engine.begin() as c:
        yield c


def create_scan(scan_id: str, domain: str, client_ip: str) -> None:
    with conn() as c:
        c.execute(
            scans.insert().values(
                id=scan_id,
                domain=domain,
                status="queued",
                client_ip=client_ip,
                created_at=time.time(),
                unlocked=False,
            )
        )


def update_scan(scan_id: str, **fields) -> None:
    if "result" in fields and not isinstance(fields["result"], str):
        fields["result"] = json.dumps(fields["result"])
    with conn() as c:
        c.execute(update(scans).where(scans.c.id == scan_id).values(**fields))


def get_scan(scan_id: str) -> dict | None:
    with conn() as c:
        row = c.execute(select(scans).where(scans.c.id == scan_id)).mappings().first()
    if not row:
        return None
    d = dict(row)
    d["result"] = json.loads(d["result"]) if d.get("result") else None
    return d


def fail_stale_scans() -> None:
    """Scans left 'running' by a previous process can never finish."""
    with conn() as c:
        c.execute(
            update(scans)
            .where(scans.c.status.in_(["queued", "running"]))
            .values(status="failed", error="Scan interrupted by a server restart. Please re-run.")
        )


def record_payment(provider, provider_ref, scan_id, plan, email, amount, currency) -> bool:
    """Idempotent. Returns True if this payment was newly recorded."""
    with conn() as c:
        exists = c.execute(
            select(payments.c.id).where(payments.c.provider_ref == provider_ref)
        ).first()
        if exists:
            return False
        c.execute(
            payments.insert().values(
                provider=provider,
                provider_ref=provider_ref,
                scan_id=scan_id,
                plan=plan,
                email=email,
                amount=amount,
                currency=currency,
                created_at=time.time(),
            )
        )
    return True


def unlock_scan(scan_id: str, plan: str) -> None:
    update_scan(scan_id, unlocked=True, plan=plan)
