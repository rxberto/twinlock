"""The Spanish report: what it must say, and what a hostile name must not do to it."""

import re
import time
from datetime import UTC, datetime
from html.parser import HTMLParser

from support.probes import intranet_probe
from support.scenarios import EXAMPLES

from twinlock.adapters.inventory_report import (
    DISCLAIMER,
    TO_COMPLETE,
    build,
    to_html,
    to_markdown,
)
from twinlock.core.inventory import Inventory
from twinlock.core.probe import CertificateInfo
from twinlock.core.verdict import Result
from twinlock.scan import scan

NOW = datetime(2026, 12, 8, 9, 0, tzinfo=UTC)
EVIL = '<script>alert(1)</script>"><img src=x onerror=alert(1)>[x](javascript:alert(1))|\x1b[31m'


def office() -> Inventory:
    inv = Inventory()
    inv.add_scan("office.pcapng", scan(EXAMPLES / "office.pcapng").results)
    return inv


def hostile() -> Inventory:
    inv = Inventory()
    inv.add_scan(
        EVIL,
        [
            Result(
                protocol="tls", client=EVIL, server="192.0.2.1", port=443, sni=EVIL,
                state="classical", reason="server", group=EVIL, group_code=None, version=EVIL,
                alert=EVIL,
            )
        ],
    )  # fmt: skip
    probe = intranet_probe()
    probe.address, probe.sni = "192.0.2.1", EVIL
    probe.certificates = [CertificateInfo(EVIL, EVIL, EVIL, EVIL, 256, EVIL, False, "classical")]
    inv.add_probe(EVIL, [probe])
    return inv


class Tags(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.tags: set[str] = set()
        self.attrs: set[str] = set()

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.tags.add(tag)
        self.attrs |= {name for name, _ in attrs}


def test_first_page_for_someone_who_decides() -> None:
    report = build(office(), NOW)
    assert (report.services, report.to_change, report.pq) == (8, 5, 2)
    assert len(report.urgent) == 5
    assert report.urgent[0].state == "classical"
    page = to_html(report)
    summary = page[: page.index("<h2>Inventario</h2>")]
    assert "Las cinco más urgentes" in summary
    assert "No es una certificación" in summary
    assert DISCLAIMER in page


def test_ccn_fields_and_what_twinlock_cannot_know() -> None:
    page = to_markdown(build(office(), NOW))
    for label in (
        "Tipo de activo", "Localización en la red", "Ubicación física", "Valor de los datos",
        "Clasificación", "Algoritmos y fortaleza", "Versiones de protocolo", "Dependencias",
    ):  # fmt: skip
        assert page.count(label) >= 8, label
    assert page.count(f"**Valor de los datos:** *{TO_COMPLETE}*") == 8
    assert "nivel NIST 3 (asumido" in page
    assert "medido" in page
    assert "regla asumida" in page


def test_two_axes_shown_apart() -> None:
    inv = office()
    inv.add_probe("probe.json", [intranet_probe()])
    page = to_markdown(build(inv, NOW))
    card = page[page.index("### intranet.example") :]
    card = card[: card.index("###", 4)]
    assert "Postcuántico" in card
    assert "firma clásica" in card


def test_html_is_self_contained_and_inert() -> None:
    page = to_html(build(hostile(), NOW))
    parser = Tags()
    parser.feed(page)
    assert parser.tags <= {
        "html", "head", "meta", "title", "style", "body", "section", "h1", "h2", "h3", "p",
        "b", "i", "br", "div", "small", "span", "ol", "ul", "li", "dl", "dt", "dd",
        "table", "tr", "th", "td",
    }  # fmt: skip
    assert not any(a.startswith("on") for a in parser.attrs)
    assert "default-src 'none'" in page
    assert "http://" not in page.replace('http-equiv="', "")
    assert "\x1b" not in page


def test_markdown_escapes_hostile_names() -> None:
    page = to_markdown(build(hostile(), NOW))
    assert re.findall(r"(?<!\\)<(?!br>)", page) == []  # every < from the network is escaped
    assert re.findall(r"(?<!\\)\]\(", page) == []  # no link can form
    assert "\x1b" not in page
    assert "\\<script\\>" in page


def test_the_example_report_takes_well_under_five_seconds() -> None:
    start = time.perf_counter()
    inv = office()
    inv.add_probe("probe.json", [intranet_probe()])
    report = build(inv)
    to_html(report), to_markdown(report)
    assert time.perf_counter() - start < 5


def _certificate_field(inv: Inventory, title: str) -> str:
    page = to_markdown(build(inv, NOW))
    card = page[page.index(f"### {title}") :]
    card = card[: card.index("- **Versiones")]
    return card[card.index("**Certificado") :]


def test_a_probed_service_never_says_it_was_not_probed() -> None:
    inv = office()
    inv.add_probe("probe.json", [intranet_probe()])
    field = _certificate_field(inv, "intranet.example")
    assert "CN=intranet.example" in field
    assert "no se sondeó" not in field
    assert "solo se leyó" not in field
    leaf_only = intranet_probe()
    leaf_only.chain_complete = False
    inv.add_probe("probe2.json", [leaf_only])
    field = _certificate_field(inv, "intranet.example")
    assert "solo se leyó el certificado final" in field
    assert "no se sondeó" not in field
    failed = intranet_probe()
    failed.certificates = []
    other = Inventory()
    other.add_probe("probe.json", [failed])
    field = _certificate_field(other, "intranet.example")
    assert "no pudo leer la cadena" in field
    assert "no se sondeó" not in field


def test_an_unprobed_service_says_what_is_missing() -> None:
    field = _certificate_field(office(), "mail.example")
    assert f"{TO_COMPLETE}: no se sondeó" in field
