# Sources

Every number and code in Twinlock says where it comes from. These are the primary sources.

## Standards

| Topic | Source |
|---|---|
| ML-KEM | [FIPS 203](https://doi.org/10.6028/NIST.FIPS.203) (public key sizes: table 3) |
| ML-DSA | [FIPS 204](https://doi.org/10.6028/NIST.FIPS.204) (signature sizes: table 2) |
| TLS 1.3 | [RFC 8446](https://www.rfc-editor.org/rfc/rfc8446) (HelloRetryRequest 4.1.3, alerts 6) |
| TLS 1.2 | [RFC 5246](https://www.rfc-editor.org/rfc/rfc5246), ECDHE curves [RFC 8422](https://www.rfc-editor.org/rfc/rfc8422) |
| Hybrid key exchange in TLS | [draft-ietf-tls-ecdhe-mlkem](https://datatracker.ietf.org/doc/draft-ietf-tls-ecdhe-mlkem/), [draft-ietf-tls-mlkem](https://datatracker.ietf.org/doc/draft-ietf-tls-mlkem/) |
| QUIC Initial packets | [RFC 9000](https://www.rfc-editor.org/rfc/rfc9000), [RFC 9001](https://www.rfc-editor.org/rfc/rfc9001) (keys and test vectors, appendix A), [RFC 9369](https://www.rfc-editor.org/rfc/rfc9369) (QUIC v2) |
| SSH key exchange | [RFC 4253](https://www.rfc-editor.org/rfc/rfc4253) 7.1 (the client's order decides), [draft-ietf-sshm-mlkem-hybrid-kex](https://datatracker.ietf.org/doc/draft-ietf-sshm-mlkem-hybrid-kex/), [draft-ietf-sshm-ntruprime-ssh](https://datatracker.ietf.org/doc/draft-ietf-sshm-ntruprime-ssh/) |
| Encrypted Client Hello | [draft-ietf-tls-esni](https://datatracker.ietf.org/doc/draft-ietf-tls-esni/) |
| Capture formats | [pcap](https://www.ietf.org/archive/id/draft-ietf-opsawg-pcap-04.html), [pcapng](https://www.ietf.org/archive/id/draft-ietf-opsawg-pcapng-02.html), [link types](https://www.tcpdump.org/linktypes.html) |

## Registries

- IANA [TLS Supported Groups](https://www.iana.org/assignments/tls-parameters/tls-parameters.xhtml#tls-parameters-8): checked against `core/registry.py` on every CI run by `tools/check_iana.py`.
- IANA [TLS Alerts](https://www.iana.org/assignments/tls-parameters/tls-parameters.xhtml#tls-parameters-6).
- IANA [SSH Key Exchange Method Names](https://www.iana.org/assignments/ssh-parameters/ssh-parameters.xhtml#ssh-parameters-16).

## Implementations used as the reference

Expected results in the tests come from these, never from Twinlock: Go 1.26 `crypto/tls`, `golang.org/x/crypto/ssh` v0.60.0, `quic-go` v0.66.0, and Wireshark's `tshark`.

## Why a large ClientHello matters

A post-quantum ClientHello is about 1.5 KB (1,501 bytes for Go's default offer in our scenarios), more than one TCP segment on an ordinary Ethernet link (1,460 bytes). Some servers and middleboxes assume the first packet holds the whole ClientHello and drop or reset the connection. That is the "large_hello" hint. Background: [tldr.fail](https://tldr.fail/).

## Policy

- Spain: "Hoja de ruta de la transición a criptografía postcuántica" and guide CCN-TEC 009, from [ccn.cni.es](https://www.ccn.cni.es/). The report (`twinlock report`) follows their inventory fields: asset type, location, data value, classification, algorithms and strength, protocol versions and dependency map. The site could not be reached from the development sandbox, so the fields come from the project plan and still have to be checked against the current documents (see decision 29 in `docs/plan/DECISIONES.md`).

## Formats and levels

- CBOM: [CycloneDX 1.6](https://cyclonedx.org/docs/1.6/json/), written and validated with `cyclonedx-python-lib`.
- NIST quantum security levels: ML-KEM in [FIPS 203](https://doi.org/10.6028/NIST.FIPS.203) (section 8), ML-DSA in [FIPS 204](https://doi.org/10.6028/NIST.FIPS.204) (section 4), SLH-DSA in [FIPS 205](https://doi.org/10.6028/NIST.FIPS.205) (section 11). A hybrid takes the level of its ML-KEM part; a classical algorithm is level 0.
- Signature algorithm OIDs: ML-DSA `2.16.840.1.101.3.4.3.17`–`.19` and SLH-DSA `.20`–`.31`, from the NIST Computer Security Objects Register.
- HelloRetryRequest without a key share: [RFC 8446](https://www.rfc-editor.org/rfc/rfc8446), section 4.1.4: a server that supports a group the client named but sent no key for must ask for it, which tells us the group it prefers.
