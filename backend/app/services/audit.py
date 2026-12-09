from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy.orm import Session

from app.auth.permissions import Principal
from app.core.logging.setup import redact
from app.db.models import AuditEvent


def record_audit(
    db: Session,
    action: str,
    *,
    principal: Principal | None = None,
    workspace_id: uuid.UUID | None = None,
    actor_id: uuid.UUID | None = None,
    resource_type: str | None = None,
    resource_id: uuid.UUID | str | None = None,
    outcome: str = "success",
    ip_address: str | None = None,
    details: dict[str, Any] | None = None,
) -> AuditEvent:
    event = AuditEvent(
        workspace_id=principal.workspace_id if principal else workspace_id,
        actor_id=principal.user_id if principal else actor_id,
        actor_type=principal.actor_type if principal else "user",
        action=action,
        resource_type=resource_type,
        resource_id=str(resource_id) if resource_id else None,
        outcome=outcome,
        ip_address=ip_address,
        details=redact(details or {}),
    )
    if principal and principal.api_key_id:
        event.details = {**event.details, "api_key_id": str(principal.api_key_id)}
    db.add(event)
    return event
