"""Which key exchanges resist a quantum computer, and the names of the IANA registries.

TLS codes follow the IANA "TLS Supported Groups" registry. They were checked
against Go 1.26's crypto/tls and the IETF drafts they come from; CI compares
them with the live IANA registry (tools/check_iana.py).
"""

from dataclasses import dataclass
from enum import Enum


class Kind(Enum):
    PQ = "pq"  # resists a quantum computer (hybrid or pure ML-KEM)
    PQ_DRAFT = "pq_draft"  # pre-standard Kyber code points: pq, but flagged
    CLASSICAL = "classical"


@dataclass(frozen=True, slots=True)
class Group:
    code: int
    name: str
    kind: Kind


_TLS_GROUPS = [
    # Classical elliptic curves (RFC 8422, RFC 7748, RFC 8734, RFC 8998)
    Group(0x0017, "secp256r1", Kind.CLASSICAL),
    Group(0x0018, "secp384r1", Kind.CLASSICAL),
    Group(0x0019, "secp521r1", Kind.CLASSICAL),
    Group(0x001D, "x25519", Kind.CLASSICAL),
    Group(0x001E, "x448", Kind.CLASSICAL),
    Group(0x001A, "brainpoolP256r1", Kind.CLASSICAL),
    Group(0x001B, "brainpoolP384r1", Kind.CLASSICAL),
    Group(0x001C, "brainpoolP512r1", Kind.CLASSICAL),
    Group(0x001F, "brainpoolP256r1tls13", Kind.CLASSICAL),
    Group(0x0020, "brainpoolP384r1tls13", Kind.CLASSICAL),
    Group(0x0021, "brainpoolP512r1tls13", Kind.CLASSICAL),
    Group(0x0029, "curveSM2", Kind.CLASSICAL),
    # Finite-field Diffie-Hellman (RFC 7919)
    Group(0x0100, "ffdhe2048", Kind.CLASSICAL),
    Group(0x0101, "ffdhe3072", Kind.CLASSICAL),
    Group(0x0102, "ffdhe4096", Kind.CLASSICAL),
    Group(0x0103, "ffdhe6144", Kind.CLASSICAL),
    Group(0x0104, "ffdhe8192", Kind.CLASSICAL),
    # ML-KEM alone (draft-ietf-tls-mlkem)
    Group(0x0200, "MLKEM512", Kind.PQ),
    Group(0x0201, "MLKEM768", Kind.PQ),
    Group(0x0202, "MLKEM1024", Kind.PQ),
    # Hybrids (draft-ietf-tls-ecdhe-mlkem and later IANA registrations)
    Group(0x11E9, "SecP256r1MLKEM512", Kind.PQ),
    Group(0x11EA, "MLKEM512X25519", Kind.PQ),
    Group(0x11EB, "SecP256r1MLKEM768", Kind.PQ),
    Group(0x11EC, "X25519MLKEM768", Kind.PQ),
    Group(0x11ED, "SecP384r1MLKEM1024", Kind.PQ),
    Group(0x11EE, "curveSM2MLKEM768", Kind.PQ),
    Group(0x11EF, "MLKEM1024X448", Kind.PQ),
    # Pre-standard Kyber, still seen on older clients and servers
    Group(0x6399, "X25519Kyber768Draft00", Kind.PQ_DRAFT),
    Group(0x639A, "SecP256r1Kyber768Draft00", Kind.PQ_DRAFT),
    Group(0xFE30, "X25519Kyber512Draft00", Kind.PQ_DRAFT),
    Group(0xFE31, "X25519Kyber768Draft00 (obsolete)", Kind.PQ_DRAFT),
]

TLS_GROUPS: dict[int, Group] = {g.code: g for g in _TLS_GROUPS}


def tls_group(code: int) -> Group | None:
    """The group for a code, or None if we do not know it (and so cannot judge it)."""
    return TLS_GROUPS.get(code)


def tls_group_name(code: int) -> str:
    group = TLS_GROUPS.get(code)
    return group.name if group else f"0x{code:04x}"


# SSH key exchange methods (RFC 9142, draft-ietf-sshm-mlkem-hybrid-kex,
# draft-ietf-sshm-ntruprime-ssh). Anything not listed is treated as unknown.
_SSH_PQ = {
    "mlkem768x25519-sha256",
    "mlkem768nistp256-sha256",
    "mlkem1024nistp384-sha384",
    "sntrup761x25519-sha512",
    "sntrup761x25519-sha512@openssh.com",
}
_SSH_PQ_DRAFT = {
    "x25519-kyber-512r3-sha256-d00@amazon.com",
    "ecdh-nistp256-kyber-512r3-sha256-d00@openquantumsafe.org",
}
_SSH_CLASSICAL_PREFIXES = (
    "curve25519-sha256",
    "curve448-sha512",
    "ecdh-sha2-",
    "diffie-hellman-group",
    "sm2kep-sha2-",
    "gss-",
    "rsa1024-sha1",
    "rsa2048-sha256",
)
# Markers that advertise protocol features, not key exchanges (RFC 8308, OpenSSH PROTOCOL).
_SSH_MARKERS = ("ext-info-", "kex-strict-")


def ssh_is_marker(name: str) -> bool:
    return name.startswith(_SSH_MARKERS)


def ssh_kex_kind(name: str) -> Kind | None:
    if name in _SSH_PQ:
        return Kind.PQ
    if name in _SSH_PQ_DRAFT:
        return Kind.PQ_DRAFT
    if name.startswith(_SSH_CLASSICAL_PREFIXES):
        return Kind.CLASSICAL
    return None


def is_pq(kind: Kind | None) -> bool:
    return kind in (Kind.PQ, Kind.PQ_DRAFT)


# TLS versions and alerts, by their codes on the wire (RFC 8446, IANA "TLS Alerts").
TLS_VERSIONS = {0x0304: "TLS 1.3", 0x0303: "TLS 1.2", 0x0302: "TLS 1.1", 0x0301: "TLS 1.0"}
TLS_VERSIONS[0x0300] = "SSL 3.0"
ALERTS = {
    0: "close_notify",
    10: "unexpected_message",
    20: "bad_record_mac",
    22: "record_overflow",
    40: "handshake_failure",
    42: "bad_certificate",
    43: "unsupported_certificate",
    44: "certificate_revoked",
    45: "certificate_expired",
    46: "certificate_unknown",
    47: "illegal_parameter",
    48: "unknown_ca",
    49: "access_denied",
    50: "decode_error",
    51: "decrypt_error",
    70: "protocol_version",
    71: "insufficient_security",
    80: "internal_error",
    86: "inappropriate_fallback",
    90: "user_canceled",
    109: "missing_extension",
    110: "unsupported_extension",
    112: "unrecognized_name",
    113: "bad_certificate_status_response",
    115: "unknown_psk_identity",
    116: "certificate_required",
    120: "no_application_protocol",
    121: "ech_required",
}


def alert_name(code: int) -> str:
    return ALERTS.get(code, f"alert_{code}")


# Certificate algorithms, by OID. Signatures: RFC 5758, RFC 4055, RFC 8410,
# FIPS 204 (ML-DSA) and FIPS 205 (SLH-DSA) with the OIDs NIST registered in
# its Computer Security Objects Register. Anything else is unknown.
_ML_DSA = {f"2.16.840.1.101.3.4.3.{17 + i}": f"ML-DSA-{n}" for i, n in enumerate((44, 65, 87))}
_SLH_DSA = {
    f"2.16.840.1.101.3.4.3.{20 + i}": f"SLH-DSA-{name}"
    for i, name in enumerate(
        f"{h}-{bits}{speed}"
        for h in ("SHA2", "SHAKE")
        for bits in (128, 192, 256)
        for speed in "sf"
    )
}
SIGNATURE_ALGORITHMS: dict[str, tuple[str, Kind]] = {
    "1.2.840.113549.1.1.5": ("sha1WithRSAEncryption", Kind.CLASSICAL),
    "1.2.840.113549.1.1.11": ("sha256WithRSAEncryption", Kind.CLASSICAL),
    "1.2.840.113549.1.1.12": ("sha384WithRSAEncryption", Kind.CLASSICAL),
    "1.2.840.113549.1.1.13": ("sha512WithRSAEncryption", Kind.CLASSICAL),
    "1.2.840.113549.1.1.10": ("rsassa-pss", Kind.CLASSICAL),
    "1.2.840.10045.4.1": ("ecdsa-with-SHA1", Kind.CLASSICAL),
    "1.2.840.10045.4.3.2": ("ecdsa-with-SHA256", Kind.CLASSICAL),
    "1.2.840.10045.4.3.3": ("ecdsa-with-SHA384", Kind.CLASSICAL),
    "1.2.840.10045.4.3.4": ("ecdsa-with-SHA512", Kind.CLASSICAL),
    "1.3.101.112": ("Ed25519", Kind.CLASSICAL),
    "1.3.101.113": ("Ed448", Kind.CLASSICAL),
    **{oid: (name, Kind.PQ) for oid, name in {**_ML_DSA, **_SLH_DSA}.items()},
}
PUBLIC_KEY_ALGORITHMS: dict[str, tuple[str, Kind]] = {
    "1.2.840.113549.1.1.1": ("rsa", Kind.CLASSICAL),
    "1.2.840.113549.1.1.10": ("rsa-pss", Kind.CLASSICAL),
    "1.2.840.10045.2.1": ("ecdsa", Kind.CLASSICAL),
    "1.3.101.112": ("ed25519", Kind.CLASSICAL),
    "1.3.101.113": ("ed448", Kind.CLASSICAL),
    **{oid: (name.lower(), Kind.PQ) for oid, name in {**_ML_DSA, **_SLH_DSA}.items()},
}


def signature_algorithm(oid: str) -> tuple[str, Kind | None]:
    """Name and kind of a signature algorithm OID; unknown OIDs keep their number."""
    name, kind = SIGNATURE_ALGORITHMS.get(oid, (oid, None))
    return name, kind


def public_key_algorithm(oid: str) -> tuple[str, Kind | None]:
    name, kind = PUBLIC_KEY_ALGORITHMS.get(oid, (oid, None))
    return name, kind


# NIST post-quantum security category of each algorithm (0 = broken by a
# quantum computer). ML-KEM: FIPS 203, section 8; ML-DSA: FIPS 204, section 4;
# SLH-DSA: FIPS 205, section 11. A hybrid takes the category of its ML-KEM part.
def quantum_level(name: str) -> int | None:
    lowered = name.lower()
    for marker, level in (
        ("mlkem512", 1), ("mlkem768", 3), ("mlkem1024", 5),
        ("ml-dsa-44", 2), ("ml-dsa-65", 3), ("ml-dsa-87", 5),
        ("slh-dsa-sha2-128", 1), ("slh-dsa-shake-128", 1),
        ("slh-dsa-sha2-192", 3), ("slh-dsa-shake-192", 3),
        ("slh-dsa-sha2-256", 5), ("slh-dsa-shake-256", 5),
    ):  # fmt: skip
        if marker in lowered:
            return level
    group = next((g for g in TLS_GROUPS.values() if g.name == name), None)
    if group is not None and group.kind is Kind.CLASSICAL:
        return 0
    if SIGNATURE_ALGORITHMS_BY_NAME.get(name) is Kind.CLASSICAL:
        return 0
    if ssh_kex_kind(name) is Kind.CLASSICAL:
        return 0
    return None


SIGNATURE_ALGORITHMS_BY_NAME = {name: kind for name, kind in SIGNATURE_ALGORITHMS.values()}
