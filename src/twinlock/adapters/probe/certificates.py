"""Describe certificates with the cryptography library: algorithms, sizes, dates."""

from datetime import UTC, datetime

from cryptography import x509
from cryptography.hazmat.primitives.asymmetric import ec, rsa

from twinlock.core.probe import CertificateInfo, kind_state
from twinlock.core.registry import public_key_algorithm, signature_algorithm


def describe(der: bytes, now: datetime | None = None) -> CertificateInfo:
    cert = x509.load_der_x509_certificate(der)
    now = now or datetime.now(UTC)
    sig_name, sig_kind = signature_algorithm(cert.signature_algorithm_oid.dotted_string)
    key_name, _ = public_key_algorithm(cert.public_key_algorithm_oid.dotted_string)
    return CertificateInfo(
        subject=cert.subject.rfc4514_string(),
        issuer=cert.issuer.rfc4514_string(),
        signature_algorithm=sig_name,
        key_algorithm=key_name,
        key_size=_key_size(cert),
        not_after=cert.not_valid_after_utc.isoformat().replace("+00:00", "Z"),
        expired=cert.not_valid_after_utc < now,
        state=kind_state(sig_kind),
    )


def _key_size(cert: x509.Certificate) -> int | None:
    try:
        key = cert.public_key()
    except Exception:
        return None
    if isinstance(key, rsa.RSAPublicKey | ec.EllipticCurvePublicKey):
        return key.key_size
    return None
