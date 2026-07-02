"""Domain read endpoints (Bearer-auth, org-scoped)."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlmodel import Session, select

from ..auth import require_api_key
from ..cli import _inbound_host, format_dns_records
from ..db import get_session
from ..errors import AgentinboxError
from ..models import Domain, Organization

router = APIRouter(prefix="/v1/domains", tags=["domains"])


def _owned_domain(session: Session, org: Organization, domain_id: str) -> Domain:
    domain = session.get(Domain, domain_id)
    if domain is None or domain.org_id != org.id:
        raise AgentinboxError(type="not_found", message="Domain not found.", status_code=404)
    return domain


@router.get("")
def list_domains(
    org: Organization = Depends(require_api_key),
    session: Session = Depends(get_session),
) -> dict[str, list[dict]]:
    """List the org's sending domains."""
    domains = session.exec(
        select(Domain)
        .where(Domain.org_id == org.id)
        .order_by(Domain.created_at.desc())  # type: ignore[union-attr]
    ).all()
    return {
        "data": [
            {
                "id": d.id,
                "name": d.name,
                "verified": d.verified,
                "created_at": d.created_at.isoformat(),
            }
            for d in domains
        ]
    }


@router.get("/{domain_id}/dns")
def get_domain_dns(
    domain_id: str,
    org: Organization = Depends(require_api_key),
    session: Session = Depends(get_session),
) -> dict:
    """Return the formatted MX/SPF/DKIM/DMARC records block for a domain."""
    domain = _owned_domain(session, org, domain_id)
    records = format_dns_records(
        domain.name,
        domain.dkim_selector,
        domain.dkim_public_key,
        _inbound_host(domain.name),
    )
    return {"records": records}
