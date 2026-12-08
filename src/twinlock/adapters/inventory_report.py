"""The inventory report in Spanish, as one self-contained HTML file or Markdown.

The first page is for someone who decides: how many services, how many need
changing, and the five most urgent. Then one card per service with the fields
of the Spanish post-quantum roadmap (CCN): asset type, location, data value,
classification, algorithms and strength, protocol versions and dependencies.
What Twinlock cannot know is written as "por completar", never guessed.

Every name in here came from the network and was written by a stranger: it is
reduced to printable ASCII and then escaped for HTML or Markdown. The HTML has
no scripts, no external resources and a Content-Security-Policy that forbids
them. Only metadata: no key, certificate body or traffic content.
"""

import html
import re
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from datetime import UTC, datetime

from twinlock import __version__
from twinlock.adapters.report import safe
from twinlock.core.inventory import Asset, Inventory, needs_change
from twinlock.core.registry import quantum_level
from twinlock.core.verdict import CLASSICAL, PQ, UNKNOWN

TO_COMPLETE = "por completar"
DISCLAIMER = (
    "Este informe no certifica el cumplimiento de ninguna norma ni guía (ni el ENS, "
    "ni la hoja de ruta del CCN, ni la guía CCN-TEC 009). Describe lo que Twinlock vio "
    "en las fuentes indicadas, en el momento en que se tomaron. Lo que no vio no aparece, "
    "y lo que no puede saber queda «por completar»."
)
ORIGIN = {
    "measured": "medido",
    "assumed": "asumido",
    "modelled": "modelado",
}
STATE = {PQ: "Postcuántico", CLASSICAL: "Clásico", UNKNOWN: "Desconocido"}
PROTOCOL = {"tls": "TLS", "ssh": "SSH", "quic": "QUIC"}

# Why a service is in the state it is, and what to do about it, in plain words.
ACTIONS = {
    "server": "El servidor rechaza el intercambio postcuántico que le ofrecen los clientes. "
    "Hay que actualizarlo o activar un método postcuántico (por ejemplo {example}).",
    "client": "Los clientes no piden intercambio postcuántico. Hay que actualizar los "
    "programas o equipos que se conectan.",
    "old_protocol": "Usa TLS 1.2 o anterior, que no admite intercambio postcuántico. "
    "Hay que pasar a TLS 1.3.",
    "mixed": "Responde distinto según la vez, como un balanceador con servidores mezclados. "
    "Hay que revisar todos los servidores que hay detrás.",
    "partial": "Es clásico, pero la captura empieza a mitad de conexión y no se ve quién lo "
    "impide. Hay que capturar el inicio de una conexión.",
    "failed": "La conexión no llega a establecerse. Hay que averiguar por qué antes de migrar.",
    "invalid": "El servidor eligió algo que el cliente no ofreció. Hay que revisarlo.",
    "unsupported": "Usa un método que Twinlock no conoce. Hay que revisarlo a mano.",
    "no_answer": "No se vio la respuesta del servidor. Hay que capturar o sondear de nuevo.",
    "resumed": "Solo se vieron sesiones reanudadas. Hay que capturar una conexión nueva.",
    "unstable": "Cuando contestó eligió postcuántico, pero algunas veces no contestó. "
    "Hay que sondear de nuevo antes de darlo por bueno.",
    "not_tls": "Contestó, pero no con TLS. Hay que revisar qué servicio hay en ese puerto.",
    "unresolved": "El nombre no se pudo resolver y no se contactó. Hay que revisar la lista.",
    "ok": "Ya usa intercambio de claves postcuántico.",
}
_PRIORITY = {
    CLASSICAL: ("server", "client", "old_protocol", "mixed", "partial"),
    UNKNOWN: (
        "failed",
        "invalid",
        "not_tls",
        "unsupported",
        "unstable",
        "no_answer",
        "partial",
        "resumed",
        "unresolved",
    ),
    PQ: ("ok",),
}
HINTS = {
    "pq_only": "el cliente solo ofreció grupos postcuánticos, y un servidor sin ellos "
    "tiene que rechazarlo",
    "large_hello": "la oferta no cabía en un paquete y nadie confirmó haberla recibido; "
    "algunos equipos antiguos descartan lo que no cabe en uno",
}
CERTIFICATE = {
    PQ: "firma postcuántica",
    CLASSICAL: "firma clásica (lo normal hoy; se cambiará cuando haya autoridades "
    "de certificación postcuánticas)",
    UNKNOWN: "no se pudo leer",
}


def _name(text: str) -> str:
    """A name from the network, reduced to printable ASCII (escaped later)."""
    return safe(text)


@dataclass(slots=True)
class Field:
    label: str
    values: list[str]  # already safe text; escaped by the renderer
    origin: str | None = None  # measured, assumed, modelled; None for "por completar"


@dataclass(slots=True)
class Card:
    title: str
    state: str
    action: str
    hints: list[str]
    fields: list[Field] = field(default_factory=list)


def reason(a: Asset) -> str:
    return next((r for r in _PRIORITY[a.state] if r in a.reasons), "no_answer")


def title(a: Asset) -> str:
    names = sorted(_name(n) for n in a.names)
    where = f"{_name(a.address)}:{a.port}"
    return f"{names[0]} ({where})" if names else where


def strength(name: str) -> str:
    """The algorithm was seen (measured); its strength comes from the standards (assumed)."""
    level = quantum_level(name)
    if level is None:
        return f"{_name(name)} (medido): fortaleza desconocida"
    if level == 0:
        return f"{_name(name)} (medido): clásico, no resiste un ordenador cuántico (asumido)"
    return f"{_name(name)} (medido): postcuántico, nivel NIST {level} (asumido, FIPS 203-205)"


def card(a: Asset) -> Card:
    why = reason(a)
    example = "mlkem768x25519-sha256" if a.protocols == {"ssh"} else "X25519MLKEM768"
    action = ACTIONS[why].format(example=example)
    if a.state == UNKNOWN and "ok" in a.reasons:
        action += " Otras conexiones sí eran postcuánticas, pero no todas se pudieron juzgar."
    if a.alerts:
        action += " El servidor respondió: " + ", ".join(sorted(_name(x) for x in a.alerts)) + "."
    protocols = ", ".join(PROTOCOL.get(p, _name(p)) for p in sorted(a.protocols))
    algorithms = [strength(g) for g in sorted(a.groups)]
    certificate: list[str] = []
    if a.probe and a.probe.certificates:
        for c in a.probe.certificates:
            size = f" de {c.key_size} bits" if c.key_size else ""
            expired = " CADUCADO" if c.expired else ""
            certificate.append(
                f"{_name(c.subject)}: firma {_name(c.signature_algorithm)}, clave "
                f"{_name(c.key_algorithm)}{size}, caduca {_name(c.not_after)}{expired} "
                f"({CERTIFICATE.get(c.state, CERTIFICATE[UNKNOWN])})"
            )
    elif a.probe:
        certificate.append("la sonda no pudo leer la cadena de certificados")
    if a.probe and a.probe.chain_complete is False and a.probe.certificates:
        certificate.append(
            "solo se leyó el certificado final, no los intermedios (Python anterior a 3.13)"
        )
    else:
        certificate.append(
            f"{TO_COMPLETE}: SSH no usa certificados X.509"
            if a.protocols == {"ssh"}
            else f"{TO_COMPLETE}: no se sondeó (twinlock probe lo lee)"
        )
    clients = sorted(_name(c) for c in a.clients)
    shown = clients[:20] + ([f"y {len(clients) - 20} más"] if len(clients) > 20 else [])
    sources = ", ".join(sorted(_name(s) for s in a.sources))
    return Card(
        title=title(a),
        state=a.state,
        action=action,
        hints=[HINTS[h] for h in sorted(a.hints) if h in HINTS],
        fields=[
            Field(
                "Tipo de activo",
                [f"servicio de red ({protocols}, {a.transport.upper()})"],
                "measured",
            ),
            Field("Localización en la red", [f"{_name(a.address)}, puerto {a.port}"], "measured"),
            Field("Ubicación física", [TO_COMPLETE]),
            Field("Valor de los datos", [TO_COMPLETE]),
            Field("Clasificación", [TO_COMPLETE]),
            Field("Intercambio de claves", [STATE[a.state]], "measured"),
            Field("Algoritmos y fortaleza", algorithms or ["no se vio ninguno"]),
            Field("Certificado", certificate, "measured" if a.probe else None),
            Field(
                "Versiones de protocolo",
                sorted(_name(v) for v in a.versions) or ["no se vio ninguna"],
                "measured",
            ),
            Field(
                "Dependencias (quién se conecta)", shown or ["no se vio ningún cliente"], "measured"
            ),
            Field("Conexiones vistas", [str(a.connections)], "measured"),
            Field("Fuentes", [sources], "measured"),
        ],
    )


@dataclass(slots=True)
class Report:
    generated: str
    sources: list[str]
    services: int
    connections: int
    to_change: int
    pq: int
    unknown: int
    urgent: list[Card]
    cards: list[Card]
    dependencies: list[tuple[str, list[str]]]


def build(inventory: Inventory, now: datetime | None = None) -> Report:
    ordered = inventory.ordered()
    cards = [card(a) for a in ordered]
    urgent = [c for a, c in zip(ordered, cards, strict=True) if a.state != PQ][:5]
    by_client: dict[str, list[str]] = {}
    for a, c in zip(ordered, cards, strict=True):
        for client in a.clients:
            by_client.setdefault(_name(client), []).append(c.title)
    when = (now or datetime.now(UTC)).astimezone(UTC).strftime("%Y-%m-%d %H:%M UTC")
    return Report(
        generated=when,
        sources=[_name(s) for s in inventory.sources],
        services=len(ordered),
        connections=sum(a.connections for a in ordered),
        to_change=sum(needs_change(a) for a in ordered),
        pq=sum(a.state == PQ for a in ordered),
        unknown=sum(a.state == UNKNOWN for a in ordered),
        urgent=urgent,
        cards=cards,
        dependencies=sorted((k, sorted(v)) for k, v in by_client.items()),
    )


# The rule of twinlock.core.inventory.URGENCY, in Spanish.
URGENCY_ES = (
    "primero el intercambio de claves clásico, porque lo que se graba hoy podrá "
    "descifrarse mañana; luego lo que falla, luego lo desconocido y al final lo "
    "postcuántico. Dentro de cada grupo, lo más usado primero."
)

# ---------------------------------------------------------------- HTML

CSS = """
:root{--fg:#1f2328;--muted:#59636e;--line:#d1d9e0;--bg:#fff;--pq:#1a7f37;--cl:#bc4c00;
--un:#9a6700;--box:#f6f8fa}
*{box-sizing:border-box}
body{font:16px/1.5 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;color:var(--fg);
font-feature-settings:"calt" 0;background:var(--bg);margin:0 auto;max-width:60rem;padding:1rem}
h1{font-size:1.6rem;margin:.2rem 0}h2{font-size:1.3rem;margin-top:2rem;
border-bottom:1px solid var(--line)}h3{font-size:1.05rem;margin:0 0 .4rem;overflow-wrap:anywhere}
.muted{color:var(--muted)}.note{background:var(--box);border-left:4px solid var(--un);
padding:.6rem .8rem;margin:1rem 0}
.tiles{display:grid;grid-template-columns:repeat(auto-fit,minmax(9rem,1fr));gap:.6rem;
margin:1rem 0}
.tile{border:1px solid var(--line);border-radius:8px;padding:.6rem .8rem}
.tile b{display:block;font-size:1.8rem;line-height:1.2}
.tile small,.origin{color:var(--muted);font-size:.8rem}
.state{display:inline-block;font-weight:600;font-size:.8rem;padding:0 .5rem;border-radius:1rem;
color:#fff;vertical-align:middle}
.pq{background:var(--pq)}.classical{background:var(--cl)}.unknown{background:var(--un)}
.card{border:1px solid var(--line);border-radius:8px;padding:.8rem;margin:.8rem 0;
break-inside:avoid}
dl{display:grid;grid-template-columns:minmax(8rem,14rem) 1fr;gap:.2rem .8rem;margin:.6rem 0 0}
dt{color:var(--muted)}dd{margin:0;overflow-wrap:anywhere}
dd ul{margin:0;padding-left:1.1rem}
.todo{font-style:italic;color:var(--un)}
ol li{margin:.4rem 0;overflow-wrap:anywhere}
table{border-collapse:collapse;width:100%}td,th{border-bottom:1px solid var(--line);
text-align:left;padding:.3rem .4rem;vertical-align:top;overflow-wrap:anywhere}
@media (max-width:36rem){dl{grid-template-columns:1fr}dt{margin-top:.4rem}
body{padding:.6rem}}
@media print{body{max-width:none;font-size:11pt;padding:0}
.summary{break-after:page}h2{break-after:avoid}
.state{color:#000;border:1px solid #000;background:none}a{color:inherit}}
"""


def _h(text: str) -> str:
    return html.escape(text, quote=True)


def _state(state: str) -> str:
    return f'<span class="state {_h(state)}">{_h(STATE[state])}</span>'


def _origin(origin: str | None) -> str:
    return f' <span class="origin">({ORIGIN[origin]})</span>' if origin else ""


def _value(text: str) -> str:
    if text.startswith(TO_COMPLETE):
        return f'<span class="todo">{_h(text)}</span>'
    return _h(text)


def _field_html(f: Field) -> str:
    values = (
        _value(f.values[0])
        if len(f.values) == 1
        else "<ul>" + "".join(f"<li>{_value(v)}</li>" for v in f.values) + "</ul>"
    )
    return f"<dt>{_h(f.label)}</dt><dd>{values}{_origin(f.origin)}</dd>"


def _card_html(c: Card) -> str:
    hints = "".join(f"<p>Causa probable: {_h(h)}.</p>" for h in c.hints)
    fields = "".join(_field_html(f) for f in c.fields)
    return (
        f'<section class="card"><h3>{_h(c.title)} {_state(c.state)}</h3>'
        f"<p>{_h(c.action)}</p>{hints}<dl>{fields}</dl></section>"
    )


def _tile(value: int, label: str) -> str:
    return f'<div class="tile"><b>{value}</b>{_h(label)}<br><small>medido</small></div>'


def to_html(report: Report) -> str:
    r = report
    urgent = "".join(
        f"<li><b>{_h(c.title)}</b> {_state(c.state)}<br>{_h(c.action)}</li>" for c in r.urgent
    )
    urgent_block = (
        f'<ol>{urgent}</ol><p class="muted">Orden de urgencia (regla asumida): {_h(URGENCY_ES)}</p>'
        if r.urgent
        else "<p>Ningún servicio necesita cambios según lo observado.</p>"
    )
    deps = "".join(
        f"<tr><td>{_h(client)}</td><td>{'<br>'.join(_h(s) for s in services)}</td></tr>"
        for client, services in r.dependencies
    )
    sources = "".join(f"<li>{_h(s)}</li>" for s in r.sources)
    return f"""<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'">
<meta name="referrer" content="no-referrer">
<meta name="generator" content="Twinlock {_h(__version__)}">
<title>Inventario criptográfico</title>
<style>{CSS}</style>
</head>
<body>
<section class="summary">
<h1>Inventario criptográfico</h1>
<p class="muted">Generado el {_h(r.generated)} por Twinlock {_h(__version__)}.</p>
<p class="note"><b>No es una certificación.</b> {_h(DISCLAIMER)}</p>
<h2>Resumen</h2>
<div class="tiles">
{_tile(r.services, "servicios")}
{_tile(r.connections, "conexiones vistas")}
{_tile(r.to_change, "por cambiar")}
{_tile(r.pq, "ya postcuánticos")}
{_tile(r.unknown, "sin datos suficientes")}
</div>
<p>Un servicio está <b>por cambiar</b> si su intercambio de claves es clásico (lo que viaja
hoy podrá descifrarse cuando exista un ordenador cuántico) o si la conexión ni siquiera
llega a establecerse.</p>
<h2>Las cinco más urgentes</h2>
{urgent_block}
</section>
<h2>Inventario</h2>
<p class="muted">Un apartado por servicio, con los campos de la hoja de ruta del CCN. Cada dato
dice de dónde sale: <i>medido</i> (visto en las fuentes) o <i>asumido</i> (una regla
elegida). Los campos «por completar» los tiene que rellenar quien conoce el negocio.</p>
{"".join(_card_html(c) for c in r.cards)}
<h2>Mapa de dependencias</h2>
<p class="muted">Quién se conecta a qué, según lo visto en las capturas (medido).</p>
{
        f"<table><tr><th>Cliente</th><th>Servicios</th></tr>{deps}</table>"
        if deps
        else "<p>Las fuentes no muestran clientes (las sondas no ven quién se conecta).</p>"
    }
<h2>Fuentes</h2>
<ul>{sources}</ul>
<p class="muted">Twinlock solo guarda metadatos: no contiene claves, certificados completos
ni contenido de las comunicaciones. Los nombres que aparecen los envió la red y se muestran
tal cual, sin confiar en ellos.</p>
</body>
</html>
"""


# ---------------------------------------------------------------- Markdown

_MD_SPECIAL = re.compile(r"([\\`*_\[\]<>#!|~&])")


def _m(text: str) -> str:
    """Escape Markdown and the HTML that Markdown renderers let through."""
    return _MD_SPECIAL.sub(r"\\\1", text)


def _md_value(text: str) -> str:
    return f"*{_m(text)}*" if text.startswith(TO_COMPLETE) else _m(text)


def _md_origin(origin: str | None) -> str:
    return f" ({ORIGIN[origin]})" if origin else ""


def _md_card(c: Card) -> Iterable[str]:
    yield f"### {_m(c.title)}: {STATE[c.state]}"
    yield ""
    yield _m(c.action)
    yield ""
    for h in c.hints:
        yield f"Causa probable: {_m(h)}."
        yield ""
    for f in c.fields:
        if len(f.values) == 1:
            yield f"- **{_m(f.label)}:** {_md_value(f.values[0])}{_md_origin(f.origin)}"
        else:
            yield f"- **{_m(f.label)}**{_md_origin(f.origin)}:"
            yield from (f"  - {_md_value(v)}" for v in f.values)
    yield ""


def to_markdown(report: Report) -> str:
    r = report
    lines = [
        "# Inventario criptográfico",
        "",
        f"Generado el {_m(r.generated)} por Twinlock {_m(__version__)}.",
        "",
        f"> **No es una certificación.** {_m(DISCLAIMER)}",
        "",
        "## Resumen",
        "",
        "| Dato | Valor | Origen |",
        "|---|---|---|",
        f"| Servicios | {r.services} | medido |",
        f"| Conexiones vistas | {r.connections} | medido |",
        f"| Por cambiar | {r.to_change} | medido |",
        f"| Ya postcuánticos | {r.pq} | medido |",
        f"| Sin datos suficientes | {r.unknown} | medido |",
        "",
        "## Las cinco más urgentes",
        "",
    ]
    if r.urgent:
        for n, c in enumerate(r.urgent, 1):
            lines.append(f"{n}. **{_m(c.title)}** ({STATE[c.state]}): {_m(c.action)}")
        lines += ["", f"Orden de urgencia (regla asumida): {_m(URGENCY_ES)}", ""]
    else:
        lines += ["Ningún servicio necesita cambios según lo observado.", ""]
    lines += ["## Inventario", ""]
    for c in r.cards:
        lines += list(_md_card(c))
    lines += ["## Mapa de dependencias", "", "Quién se conecta a qué (medido).", ""]
    if r.dependencies:
        lines += ["| Cliente | Servicios |", "|---|---|"]
        lines += [
            f"| {_m(client)} | {'<br>'.join(_m(s) for s in services)} |"
            for client, services in r.dependencies
        ]
    else:
        lines.append("Las fuentes no muestran clientes.")
    lines += ["", "## Fuentes", ""]
    lines += [f"- {_m(s)}" for s in r.sources]
    return "\n".join(lines) + "\n"


RENDERERS: dict[str, Callable[[Report], str]] = {"html": to_html, "md": to_markdown}
