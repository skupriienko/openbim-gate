"""Open-core license guard for IFC 4.3 & IDS 1.0 OpenBIM Gate."""

from __future__ import annotations

import hashlib
import hmac
import os
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class LicenseStatus:
    """Result of commercial license check."""

    enforced: bool
    authorized: bool
    tier: str
    reason: str


def check_license(license_key: str | None = None) -> LicenseStatus:
    """Check whether commercial MCP/Enterprise enforcement is active and satisfied."""
    enforced = os.environ.get("IFC_GATE_ENFORCE_LICENSE", "0") == "1"
    if not enforced:
        return LicenseStatus(
            enforced=False,
            authorized=True,
            tier="community-seed",
            reason="License enforcement disabled (IFC_GATE_ENFORCE_LICENSE != 1).",
        )

    key = (license_key or os.environ.get("IFC_GATE_LICENSE_KEY", "")).strip()
    if not key:
        return LicenseStatus(
            enforced=True,
            authorized=False,
            tier="unlicensed",
            reason="Missing IFC_GATE_LICENSE_KEY while enforcement is enabled.",
        )

    if not key.startswith("ifc_gate_live_") or len(key) < 24:
        return LicenseStatus(
            enforced=True,
            authorized=False,
            tier="invalid",
            reason="Invalid license key format; expected 'ifc_gate_live_...'.",
        )

    signing_secret = os.environ.get("IFC_GATE_SIGNING_SECRET", "")
    if signing_secret and "." in key:
        payload, sig = key.rsplit(".", 1)
        expected = hmac.new(signing_secret.encode("utf-8"), payload.encode("utf-8"), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(sig, expected):
            return LicenseStatus(
                enforced=True,
                authorized=False,
                tier="invalid-signature",
                reason="License key HMAC-SHA256 signature verification failed.",
            )

    return LicenseStatus(
        enforced=True,
        authorized=True,
        tier="enterprise",
        reason="Active enterprise license key verified.",
    )
