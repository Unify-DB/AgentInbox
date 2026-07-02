"""Domain provisioning helpers."""

from __future__ import annotations

from sqlmodel import Session, select

from .config import get_settings
from .email.dkim import generate_dkim_keypair
from .models import Domain, Organization


def ensure_default_domain(session: Session, org_id: str) -> Domain:
    """Return the org's Domain for ``settings.default_domain``, creating it if needed.

    When created, an RSA-2048 DKIM keypair is generated and stored (PEM private +
    base64 DER public).
    """
    settings = get_settings()
    name = settings.default_domain

    existing = session.exec(
        select(Domain).where(Domain.org_id == org_id, Domain.name == name)
    ).first()
    if existing is not None:
        return existing

    private_pem, public_b64 = generate_dkim_keypair()
    domain = Domain(
        org_id=org_id,
        name=name,
        dkim_private_key=private_pem,
        dkim_public_key=public_b64,
    )
    session.add(domain)
    session.commit()
    session.refresh(domain)
    return domain


def ensure_named_domain(session: Session, name: str) -> Domain:
    """Find-or-create a Domain by ``name``, attaching it to the first org.

    Used by ``print-dns`` so DNS records (including the real DKIM public key) can
    be produced for any domain, creating an org/keypair on demand if needed.
    """
    existing = session.exec(select(Domain).where(Domain.name == name)).first()
    if existing is not None:
        return existing

    org = session.exec(select(Organization)).first()
    if org is None:
        org = Organization(name="default")
        session.add(org)
        session.commit()
        session.refresh(org)

    private_pem, public_b64 = generate_dkim_keypair()
    domain = Domain(
        org_id=org.id,
        name=name,
        dkim_private_key=private_pem,
        dkim_public_key=public_b64,
    )
    session.add(domain)
    session.commit()
    session.refresh(domain)
    return domain
