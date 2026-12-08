"""Export the inventory as a CycloneDX 1.6 CBOM (cryptographic bill of materials).

CycloneDX describes algorithms, certificates and protocols, but not what two
machines agreed on a given day; that goes in properties named `twinlock:...`.
Only metadata: no key, certificate body or traffic content is ever written.
"""

from datetime import UTC, datetime

from cyclonedx.model import Property
from cyclonedx.model.bom import Bom
from cyclonedx.model.bom_ref import BomRef
from cyclonedx.model.component import Component, ComponentType
from cyclonedx.model.crypto import (
    AlgorithmProperties,
    CertificateProperties,
    CryptoAssetType,
    CryptoPrimitive,
    CryptoProperties,
    ProtocolProperties,
    ProtocolPropertiesType,
)
from cyclonedx.model.tool import ToolRepository
from cyclonedx.output import make_outputter
from cyclonedx.schema import OutputFormat, SchemaVersion

from twinlock import __version__
from twinlock.core.inventory import Asset, Inventory
from twinlock.core.registry import quantum_level

SCHEMA = SchemaVersion.V1_6
_PROTOCOL = {"tls": ProtocolPropertiesType.TLS, "ssh": ProtocolPropertiesType.SSH,
             "quic": ProtocolPropertiesType.QUIC}  # fmt: skip


def _prop(name: str, value: object) -> Property:
    return Property(name=f"twinlock:{name}", value=str(value))


class _Builder:
    def __init__(self) -> None:
        self.components: dict[str, Component] = {}

    def algorithm(self, name: str, primitive: CryptoPrimitive) -> BomRef:
        ref = f"algorithm:{name}"
        if ref not in self.components:
            self.components[ref] = Component(
                name=name,
                type=ComponentType.CRYPTOGRAPHIC_ASSET,
                bom_ref=ref,
                crypto_properties=CryptoProperties(
                    asset_type=CryptoAssetType.ALGORITHM,
                    algorithm_properties=AlgorithmProperties(
                        primitive=primitive,
                        nist_quantum_security_level=quantum_level(name),
                    ),
                ),
                properties=[  # seen on the network; its level comes from the standards
                    _prop("seen_origin", "measured"),
                    _prop("nist_quantum_security_level_origin", "assumed"),
                ],
            )
        ref_obj = self.components[ref].bom_ref
        return ref_obj

    def asset(self, a: Asset) -> None:
        refs = [self.algorithm(g, _kex_primitive(g)) for g in sorted(a.groups)]
        cert_refs = []
        if a.probe is not None:
            for n, c in enumerate(a.probe.certificates):
                ref = f"certificate:{a.address}:{a.port}:{n}"
                sig = self.algorithm(c.signature_algorithm, CryptoPrimitive.SIGNATURE)
                self.components[ref] = Component(
                    name=c.subject or "(no subject)",
                    type=ComponentType.CRYPTOGRAPHIC_ASSET,
                    bom_ref=ref,
                    crypto_properties=CryptoProperties(
                        asset_type=CryptoAssetType.CERTIFICATE,
                        certificate_properties=CertificateProperties(
                            subject_name=c.subject,
                            issuer_name=c.issuer,
                            not_valid_after=datetime.fromisoformat(c.not_after),
                            signature_algorithm_ref=sig,
                            certificate_format="X.509",
                        ),
                    ),
                    properties=[
                        _prop("key_algorithm", c.key_algorithm),
                        _prop("key_size", c.key_size if c.key_size else "unknown"),
                        _prop("expired", str(c.expired).lower()),
                        _prop("state", c.state),
                        _prop("origin", "measured"),
                        _prop("chain_complete", str(a.probe.chain_complete).lower()),
                    ],
                )
                cert_refs.append(self.components[ref].bom_ref)
        for protocol in sorted(a.protocols):
            ref = f"protocol:{protocol}:{a.transport}:{a.address}:{a.port}"
            versions = sorted(a.versions)
            props = [
                _prop("address", a.address),
                _prop("port", a.port),
                _prop("transport", a.transport),
                _prop("key_exchange_state", a.state),
                _prop("certificate_state", a.certificate_state),
                _prop("reasons", ",".join(sorted(a.reasons))),
                _prop("connections_seen", a.connections),
                _prop("connections_seen_origin", "measured"),
                _prop("sources", ",".join(sorted(a.sources))),
            ]
            props += [_prop("server_name", n) for n in sorted(a.names)]
            props += [_prop("client", c) for c in sorted(a.clients)]
            props += [_prop("version_seen", v) for v in versions]
            props += [_prop("alert", x) for x in sorted(a.alerts)]
            props += [_prop("hint", x) for x in sorted(a.hints)]
            self.components[ref] = Component(
                name=f"{protocol.upper()} {a.address}:{a.port}",
                type=ComponentType.CRYPTOGRAPHIC_ASSET,
                bom_ref=ref,
                crypto_properties=CryptoProperties(
                    asset_type=CryptoAssetType.PROTOCOL,
                    protocol_properties=ProtocolProperties(
                        type=_PROTOCOL.get(protocol, ProtocolPropertiesType.UNKNOWN),
                        version=_version(versions),
                        crypto_refs=[*refs, *cert_refs],
                    ),
                ),
                properties=props,
            )


def _kex_primitive(name: str) -> CryptoPrimitive:
    lowered = name.lower()
    if "mlkem" in lowered or "kyber" in lowered or "sntrup" in lowered:
        return CryptoPrimitive.KEM
    return CryptoPrimitive.KEY_AGREE


def _version(versions: list[str]) -> str | None:
    """The newest version number seen, without the protocol name ("1.3")."""
    numbers = [v.split()[-1].lstrip("v") for v in versions]
    return max(numbers) if numbers else None


def to_json(inventory: Inventory, now: datetime | None = None) -> str:
    builder = _Builder()
    for asset in inventory.ordered():
        builder.asset(asset)
    bom = Bom(components=builder.components.values())
    bom.metadata.timestamp = now or datetime.now(UTC)
    bom.metadata.tools = ToolRepository(
        components=[Component(name="twinlock", version=__version__, type=ComponentType.APPLICATION)]
    )
    bom.metadata.properties = [_prop("sources", s) for s in inventory.sources]
    return make_outputter(bom, OutputFormat.JSON, SCHEMA).output_as_string(indent=2)
