"""Probe results written by hand, to feed reports and CBOMs without a network."""

from twinlock.core.probe import CertificateInfo, HelloAnswer, ProbeResult


def intranet_probe() -> ProbeResult:
    """intranet.example, also seen in examples/office.pcapng (198.51.100.10:443)."""
    return ProbeResult(
        host="intranet.example",
        port=443,
        sni="intranet.example",
        address="198.51.100.10",
        tls13=True,
        tls12=True,
        answers=[HelloAnswer("hello_retry_request", 0x0304, 0x11EC)] * 2,
        pq_only=HelloAnswer("hello_retry_request", 0x0304, 0x11EC),
        certificates=[
            CertificateInfo(
                subject="CN=intranet.example",
                issuer="CN=Example Internal CA",
                signature_algorithm="ecdsa-with-SHA256",
                key_algorithm="ecdsa",
                key_size=256,
                not_after="2027-06-30T00:00:00Z",
                expired=False,
                state="classical",
            )
        ],
        state="pq",
        reason="ok",
        group="X25519MLKEM768",
        group_code=0x11EC,
        pq_supported=True,
        certificate_state="classical",
        chain_complete=True,
    )
