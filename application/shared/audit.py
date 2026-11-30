"""Small PostgreSQL audit writer used by the authenticated API boundary."""

from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy import (
    BigInteger,
    Column,
    DateTime,
    MetaData,
    String,
    Table,
    Text,
    create_engine,
    func,
    insert,
    text,
)

from shared.config import settings

engine = create_engine(settings.database_url.get_secret_value(), pool_pre_ping=True)
metadata = MetaData()
access_audit_events = Table(
    "access_audit_events",
    metadata,
    Column("id", BigInteger, primary_key=True),
    Column("issuer", Text, nullable=False),
    Column("subject", Text, nullable=False),
    Column("email", Text, nullable=False),
    Column("action", String, nullable=False),
    Column("request_method", String, nullable=False),
    Column("request_path", Text, nullable=False),
    Column("created_at", DateTime(timezone=True), server_default=func.now(), nullable=False),
)


@dataclass(frozen=True)
class AuditIdentity:
    issuer: str
    subject: str
    email: str


def record_access(identity: AuditIdentity, action: str, method: str, path: str) -> None:
    statement = insert(access_audit_events).values(
        issuer=identity.issuer,
        subject=identity.subject,
        email=identity.email,
        action=action,
        request_method=method,
        request_path=path,
    )
    with engine.begin() as connection:
        connection.execute(statement)


def check_database() -> None:
    with engine.connect() as connection:
        connection.execute(text("SELECT 1"))
