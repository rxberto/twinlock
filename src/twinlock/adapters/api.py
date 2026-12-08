"""The twin's local API, for the interface of version 0.5.

Read-only, and only for this machine:

- it listens on 127.0.0.1 and nowhere else (HOST is not configurable);
- it refuses requests whose Host header is not 127.0.0.1 or localhost, so a
  web page cannot reach it by pointing a name of its own at 127.0.0.1
  (DNS rebinding);
- it allows no cross-origin requests: no CORS headers, and any request that
  says it comes from another origin is refused;
- it only answers GET, except /api/v1/scan, which reads a capture the user
  drops on the page: that POST needs a custom header (which a page from
  another origin cannot send without a CORS preflight, never granted), is
  limited in size, and nothing it reads is kept;
- /api/v1/chat (POST, same custom header) exists only when the user started
  it with --chat: it sends pseudonymised questions and tool answers to
  Anthropic's API with the user's own credentials (adapters/chat.py);
- with `static`, it also serves the built interface (web/) from this machine,
  under a Content-Security-Policy that allows nothing from elsewhere.

The contract is docs/schema/twin-api.json (OpenAPI); a test keeps it in step.
"""

import json
import threading
import uuid
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Annotated, Any

from twinlock import __version__
from twinlock.core import simulate as sim
from twinlock.core.links import Links, Value, default_links
from twinlock.core.priority import Weights, parse_weights, score
from twinlock.core.twin import Aliases, differences, service_id

HOST = "127.0.0.1"
ALLOWED_HOSTS = ["127.0.0.1", "localhost"]
_LOCAL_ORIGINS = ("http://127.0.0.1", "http://localhost")
SECURITY_HEADERS = {
    "Cache-Control": "no-store",
    "Content-Security-Policy": "default-src 'none'; frame-ancestors 'none'",
    "Referrer-Policy": "no-referrer",
    "X-Content-Type-Options": "nosniff",
}
# The interface: its own scripts, styles and data only. Nothing from elsewhere.
UI_CSP = (
    "default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self' data:; "
    "connect-src 'self'; frame-src 'self'; manifest-src 'self'; base-uri 'none'; "
    "form-action 'none'; frame-ancestors 'none'"
)
# The report has its styles inline and no scripts; the interface shows it in a frame.
REPORT_CSP = "default-src 'none'; style-src 'unsafe-inline'; frame-ancestors 'self'"
SCAN_HEADER = "X-Twinlock-Request"
MAX_CAPTURE = 100 * 1024 * 1024
MAX_QUESTION = 2000
MAX_CONVERSATIONS = 20


class ChatSettings:
    """The chat, when the user turned it on: how to make Anthropic's client, the cap."""

    def __init__(self, client: Callable[[], Any], cap_usd: float, model: str) -> None:
        self.client, self.cap_usd, self.model = client, cap_usd, model


class APIMissingError(RuntimeError):
    pass


def create_app(
    db: Path,
    aliases: Aliases | None = None,
    weights: Weights | None = None,
    port: int | None = None,
    static: Path | None = None,
    scanner: Callable[[Path], str] | None = None,
    link_profiles: Links | None = None,
    chat: "ChatSettings | None" = None,
) -> Any:
    """The app. With a port, only pages served from that port count as this origin.

    `scanner` reads a capture file and returns its scan JSON; without it there is
    no /api/v1/scan (the pipeline is given by the command, not imported here).
    """
    try:
        from fastapi import FastAPI, HTTPException, Query, Request
        from fastapi.responses import JSONResponse, Response
        from pydantic import BaseModel, Field
        from starlette.middleware.trustedhost import TrustedHostMiddleware
        from starlette.staticfiles import StaticFiles
    except ImportError as err:
        raise APIMissingError(
            "the local API needs FastAPI and Uvicorn, which come with Twinlock: reinstall it"
        ) from err

    from twinlock.adapters.store.twin_db import Twin

    aliases = aliases or Aliases()
    weights = weights or parse_weights()
    link_profiles = link_profiles or default_links()
    forget = timedelta(days=weights.forget_days)

    class Summary(BaseModel):
        at: datetime
        forget_after_days: float
        machines_active: int
        machines_inactive: int
        services: dict[str, int]
        links_active: int
        origins: dict[str, str]  # where each number comes from: measured or assumed

    class Machine(BaseModel):
        key: str
        label: str
        kind: str | None
        addresses: list[str]
        names: list[str]
        first_seen: datetime | None
        last_seen: datetime | None
        active: bool

    class Service(BaseModel):
        id: str  # stable: machine key, port, transport and protocol
        machine: str
        machine_key: str
        port: int
        transport: str
        protocol: str
        state: str
        versions: list[str]
        groups: list[str]
        certificate: str | None
        reasons: list[str]
        profiles: list[str]
        clients: int

    class Link(BaseModel):
        client: str
        service: str
        client_key: str
        client_kind: str | None
        service_id: str
        profile: str

    class Dependent(BaseModel):
        machine: str
        depth: int
        via: str

    class Change(BaseModel):
        kind: str
        subject: str
        before: str | None
        after: str | None

    class Term(BaseModel):
        name: str
        value: float
        why: str
        origin: str

    class Priority(BaseModel):
        subject: str
        score: float
        explanation: str
        terms: list[Term]

    class Number(BaseModel):
        name: str
        value: float
        origin: str  # measured, modelled or assumed
        source: str

    class Timing(BaseModel):
        median_ms: float | None  # None: never gets through
        p95_ms: float | None  # None: more than 5% of attempts fail
        failure: float
        bytes_up: int
        bytes_down: int
        round_trips: int
        origin: str

    class Case(BaseModel):
        id: str
        profile: str
        kind: str | None
        transport: str
        links: int
        result: str  # works, slower, breaks, unknown
        cause: str
        explanation: str
        today: Timing | None
        after: Timing | None
        inputs: list[Number]

    class SimulatedLink(BaseModel):
        client_key: str
        service_id: str
        case: str

    class Figure(BaseModel):
        value: float
        origin: str  # measured, modelled or assumed
        source: str

    class SatHour(BaseModel):
        hour: int  # local hour
        today: float  # share of the hour a new connection gets through today
        after: float
        result: str  # works, partial, breaks, no_link
        cause: str
        why: str
        passes: int
        longest_minutes: float
        today_s: float | None
        after_s: float | None

    class Elements(BaseModel):
        source: str
        epoch: str
        age_days: float
        stale: bool

    class SatRemedy(BaseModel):
        name: str  # short_chain, resumption, compression, keep_open
        cost: int
        cost_origin: str
        works_hours: int
        hours_with_link: int
        after: list[float]

    class LowOrbit(BaseModel):
        constellation: str
        profile: str
        satellites: int
        elements: Elements
        processing_ms: Figure
        min_elevation_deg: float
        timeout_s: Figure
        hours: list[SatHour]
        remedies: list[SatRemedy]
        remedy_needed: bool  # some hour breaks or works only partly after the change
        recommended: str | None  # None with remedy_needed: no remedy on the list helps

    class Geo(BaseModel):
        orbital_slot_deg: float
        range_km: float
        elevation_deg: float
        visible: bool
        round_trip_ms: Figure

    class SatNetwork(BaseModel):
        network: str
        cidr: str
        kind: str | None
        latitude: float
        longitude: float
        timezone: str
        day: str
        change: str
        geo: Geo | None = None
        low_orbit: LowOrbit | None = None

    class SatelliteView(BaseModel):
        day: str
        change: str
        description: str
        networks: list[SatNetwork]

    class PlanTask(BaseModel):
        id: str
        action: str  # server, client, fix, check
        subject: str
        priority: float
        after: list[str]  # tasks of earlier waves it waits for
        why: str

    class PlanWave(BaseModel):
        number: int
        tasks: list[PlanTask]

    class MigrationPlan(BaseModel):
        at: datetime
        change: str
        budget: Figure  # tasks per wave
        tasks: int
        counts: dict[str, int]  # tasks by action
        waves: list[PlanWave]

    class Simulation(BaseModel):
        at: datetime
        change: str
        description: str
        client_cert: bool
        split_hellos_dropped: bool
        counts: dict[str, int]  # links by result
        thresholds: list[Number]
        cases: list[Case]
        links: list[SimulatedLink]
        origin: str

    app = FastAPI(
        title="Twinlock twin",
        version=__version__,
        description="Read-only API of the local twin. Listens on 127.0.0.1 only.",
        docs_url=None,
        redoc_url=None,
    )
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=ALLOWED_HOSTS)

    @app.middleware("http")
    async def local_only(request: Request, call_next: Any) -> Any:
        origin = request.headers.get("origin")
        if origin is not None and not _local_origin(origin, port):
            return JSONResponse({"detail": "cross-origin requests are not allowed"}, 403)
        posted = {"/api/v1/scan": "scan", "/api/v1/chat": "chat"}.get(request.url.path)
        if posted == "chat" and request.method == "GET":
            posted = None  # GET /api/v1/chat: whether the chat is on
        if request.method != ("POST" if posted else "GET"):
            return JSONResponse({"detail": "the twin API is read-only"}, 405)
        if posted and request.headers.get(SCAN_HEADER) != posted:
            return JSONResponse({"detail": f"{SCAN_HEADER}: {posted} is required"}, 403)
        response = await call_next(request)
        for name, value in SECURITY_HEADERS.items():
            response.headers.setdefault(name, value)
        if not request.url.path.startswith("/api/"):
            response.headers["Content-Security-Policy"] = UI_CSP
        return response

    def open_twin() -> Twin:
        if not db.exists():
            raise HTTPException(404, "the twin file does not exist")
        return Twin(db, aliases)

    def moment(twin: Twin, at: datetime | None) -> datetime:
        when = at or twin.latest()
        if when is None:
            raise HTTPException(404, "the twin is empty")
        return when if when.tzinfo else when.replace(tzinfo=UTC)

    description = "look at the twin as on this moment"
    At = Annotated[datetime | None, Query(description=description)]  # noqa: N806 (type alias)

    @app.get("/api/v1/summary")
    def summary(at: At = None) -> Summary:
        with open_twin() as twin:
            when = moment(twin, at)
            snap = twin.snapshot(when, forget)
            machines = twin.machines(when, forget)
        states: dict[str, int] = {"pq": 0, "classical": 0, "unknown": 0}
        for view in snap.services.values():
            states[view.state] += 1
        return Summary(
            at=when,
            forget_after_days=weights.forget_days,
            machines_active=len(snap.machines),
            machines_inactive=sum(1 for m in machines if not m.active and m.last_seen),
            services=states,
            links_active=len(snap.links),
            origins={
                "machines_active": "measured",
                "machines_inactive": "measured",
                "services": "measured",
                "links_active": "measured",
                "forget_after_days": f"assumed ({weights.source})",
            },
        )

    @app.get("/api/v1/machines")
    def machines(at: At = None) -> list[Machine]:
        with open_twin() as twin:
            rows = twin.machines(moment(twin, at), forget)
        return [
            Machine(
                key=m.key, label=m.label, kind=m.kind, addresses=list(m.addresses),
                names=list(m.names), first_seen=m.first_seen, last_seen=m.last_seen,
                active=m.active,
            )
            for m in rows
        ]  # fmt: skip

    @app.get("/api/v1/services")
    def services(at: At = None) -> list[Service]:
        with open_twin() as twin:
            snap = twin.snapshot(moment(twin, at), forget)
        clients: dict[tuple[str, int, str, str], int] = {}
        for _, key in snap.links:
            clients[key] = clients.get(key, 0) + 1
        return [
            Service(
                id=service_id(key),
                machine=v.machine,
                machine_key=v.machine_key,
                port=v.port,
                transport=v.transport,
                protocol=v.protocol,
                state=v.state,
                versions=list(v.versions),
                groups=list(v.groups),
                certificate=v.certificate,
                reasons=list(v.reasons),
                profiles=list(v.profiles),
                clients=clients.get(key, 0),
            )
            for key, v in sorted(snap.services.items(), key=lambda kv: kv[1].name)
        ]

    @app.get("/api/v1/links")
    def links(at: At = None) -> list[Link]:
        with open_twin() as twin:
            snap = twin.snapshot(moment(twin, at), forget)
            kinds = twin.kinds()
        return sorted(
            (
                Link(
                    client=snap.machines[c],
                    service=snap.services[s].name,
                    client_key=c,
                    client_kind=kinds.get(c),
                    service_id=service_id(s),
                    profile=snap.profiles.get((c, s), "unknown"),
                )
                for c, s in snap.links
            ),
            key=lambda link: (link.client, link.service),
        )

    @app.get("/api/v1/dependents")
    def dependents(target: Annotated[str, Query(max_length=300)], at: At = None) -> list[Dependent]:
        with open_twin() as twin:
            when = moment(twin, at)
            found = twin.find(target)
            if not found:
                raise HTTPException(404, "no service matches")
            out = [d for s in found for d in twin.dependents(s, when, forget)]
        return [Dependent(machine=d.machine, depth=d.depth, via=d.via) for d in out]

    @app.get("/api/v1/changes")
    def changes(since: datetime, until: At = None) -> list[Change]:
        with open_twin() as twin:
            end = moment(twin, until)
            start = since if since.tzinfo else since.replace(tzinfo=UTC)
            found = differences(twin.snapshot(start, forget), twin.snapshot(end, forget))
        return [Change(kind=c.kind, subject=c.subject, before=c.before, after=c.after)
                for c in found]  # fmt: skip

    @app.get("/api/v1/priorities")
    def priorities(at: At = None, top: Annotated[int, Query(ge=1, le=1000)] = 20) -> list[Priority]:
        with open_twin() as twin:
            facts = twin.facts(moment(twin, at), forget)
        scores = sorted((score(f, weights) for f in facts), key=lambda s: (-s.total, s.subject))
        return [
            Priority(
                subject=s.subject, score=s.total, explanation=s.explain(),
                terms=[Term(name=t.name, value=t.value, why=t.why, origin=t.origin)
                       for t in s.terms],
            )
            for s in scores if s.total > 0
        ][:top]  # fmt: skip

    @app.get("/api/v1/simulate")
    def simulate(
        change: Annotated[str, Query(pattern="^(" + "|".join(sim.PRESETS) + ")$")] = "hybrid",
        client_cert: bool = False,
        split_hellos_dropped: bool = False,
        at: At = None,
    ) -> Simulation:
        preset = sim.PRESETS[change]
        chosen = sim.Change(preset.kem, preset.signature, preset.chain, client_cert)
        with open_twin() as twin:
            when = moment(twin, at)
            snap = twin.snapshot(when, forget)
            kinds = twin.kinds()
        results = sim.what_if(snap, kinds, link_profiles, chosen,
                              split_hello_dropped=split_hellos_dropped)  # fmt: skip
        found, which = sim.cases(results)
        counts = {"works": 0, "slower": 0, "breaks": 0, "unknown": 0}
        for r in results:
            counts[r.verdict.result] += 1
        return Simulation(
            at=when,
            change=change,
            description=sim.describe(chosen, split_hello_dropped=split_hellos_dropped),
            client_cert=client_cert,
            split_hellos_dropped=split_hellos_dropped,
            counts=counts,
            thresholds=[
                _number("slower_when", link_profiles.slower_when),
                _number("breaks_when", link_profiles.breaks_when),
                _number("model_margin", link_profiles.model_margin),
            ],
            cases=[
                Case(
                    id=c.id,
                    profile=c.profile,
                    kind=c.kind,
                    transport=c.transport,
                    links=c.links,
                    result=c.verdict.result,
                    cause=c.verdict.cause,
                    explanation=sim.CAUSES.get(c.verdict.cause, c.verdict.cause),
                    today=_timing(c.verdict.today),
                    after=_timing(c.verdict.after),
                    inputs=[_number(k, v) for k, v in c.verdict.detail.items()],
                )
                for c in found
            ],
            links=[
                SimulatedLink(client_key=k, service_id=s, case=c)
                for (k, s), c in sorted(which.items())
            ],
            origin="modelled: worked out by Twinlock's simulator, checked against a lab "
            "(docs/simulator/README.md)",
        )

    def _number(name: str, v: Value) -> Number:
        return Number(name=name, value=v.value, origin=v.origin, source=v.source)

    def _timing(o: sim.Outcome | None) -> Timing | None:
        if o is None:
            return None
        d = o.as_dict()
        median = None if o.median_ms == float("inf") else d["median_ms"]
        return Timing(median_ms=median, p95_ms=d["p95_ms"], failure=o.failure,  # type: ignore[arg-type]
                      bytes_up=o.bytes_up, bytes_down=o.bytes_down, round_trips=o.round_trips,
                      origin=o.origin)  # fmt: skip

    @app.get("/api/v1/plan")
    def migration_plan(
        budget: Annotated[int, Query(ge=1, le=1000)] = 10, at: At = None
    ) -> MigrationPlan:
        from twinlock.adapters.plan_report import build

        with open_twin() as twin:
            when = moment(twin, at)
            out = build(twin, when, forget, weights, link_profiles, budget)
        return MigrationPlan.model_validate(out)

    class ChatStatus(BaseModel):
        enabled: bool
        model: str | None
        cap_usd: Figure | None  # per conversation
        sends: str  # what leaves the machine when it is on

    class ChatQuestion(BaseModel):
        model_config = {"extra": "forbid"}
        question: Annotated[str, Field(min_length=1, max_length=MAX_QUESTION)]
        conversation: Annotated[str | None, Field(max_length=64)] = None

    class ChatPreview(BaseModel):
        question_sent: str
        pseudonyms: dict[str, str]  # pseudonym -> real, shown here and never sent

    class ChatCall(BaseModel):
        name: str
        arguments: dict[str, Any]

    class ChatAnswer(BaseModel):
        conversation: str
        answer: str
        answer_sent: str
        tools: list[ChatCall]
        cost_usd: Figure
        spent_usd: Figure  # this conversation so far
        unsupported: list[str]  # figures of the answer no tool gave
        stop: str
        sent: list[dict[str, Any]]  # the requests of this answer, exactly as sent

    conversations: dict[str, Any] = {}
    chat_lock = threading.Lock()
    sends = ("Off. With --chat: your question and the answers of Twinlock's read-only tools, "
             "with every address and name replaced by a pseudonym, to Anthropic's API "
             "with your own credentials.")  # fmt: skip

    def _chat_for(conversation: str | None, keep: bool = True) -> tuple[str, Any]:
        from twinlock.adapters.agent_tools import ToolError, TwinTools
        from twinlock.adapters.chat import Chat

        if chat is None:
            raise HTTPException(404, "the chat is off: start Twinlock with `twinlock ui --chat`")
        if conversation and conversation in conversations:
            return conversation, conversations[conversation]
        try:
            tools = TwinTools(db, aliases, weights, link_profiles)
        except ToolError:
            raise HTTPException(404, "the twin file does not exist") from None
        new = Chat(tools, chat.client(), model=chat.model, cap_usd=chat.cap_usd)
        key = uuid.uuid4().hex
        if not keep:  # a preview: nothing is kept, so it cannot push a conversation out
            return key, new
        conversations[key] = new
        while len(conversations) > MAX_CONVERSATIONS:
            conversations.pop(next(iter(conversations)))
        return key, new

    @app.get("/api/v1/chat")
    def chat_status() -> ChatStatus:
        if chat is None:
            return ChatStatus(enabled=False, model=None, cap_usd=None, sends=sends)
        cap = Figure(value=chat.cap_usd, origin="assumed",
                     source="spending cap per conversation, set with --chat-cap")  # fmt: skip
        return ChatStatus(enabled=True, model=chat.model, cap_usd=cap,
                          sends=sends.replace("Off. With --chat: your", "Your"))  # fmt: skip

    @app.get("/api/v1/chat/preview")
    def chat_preview(
        question: Annotated[str, Query(min_length=1, max_length=MAX_QUESTION)],
        conversation: Annotated[str | None, Query(max_length=64)] = None,
    ) -> ChatPreview:
        from twinlock.adapters.agent_tools import ToolError

        with chat_lock:
            _, talk = _chat_for(conversation, keep=False)
            try:
                hidden = talk.preview(question)
            except ToolError:
                raise HTTPException(409, "the twin is empty") from None
            used = {t: r for t, r in talk.names.real.items() if t in hidden}
        return ChatPreview(question_sent=hidden, pseudonyms=used)

    @app.post("/api/v1/chat")
    def chat_ask(body: ChatQuestion) -> ChatAnswer:
        from twinlock.adapters.agent_tools import ToolError
        from twinlock.adapters.chat import PRICES_SOURCE, ChatError

        with chat_lock:
            key, talk = _chat_for(body.conversation)
            before = len(talk.sent)
            try:
                answer = talk.ask(body.question)
            except ToolError:
                raise HTTPException(409, "the twin is empty") from None
            except ChatError as err:
                raise HTTPException(409, CHAT_MESSAGES.get(_chat_kind(err), CHAT_MESSAGES["other"])
                                    ) from None  # fmt: skip
            except Exception as err:  # the API's own errors: say which kind, nothing else
                raise HTTPException(502, _api_message(err)) from None
            sent = talk.sent[before:]
        return ChatAnswer(
            conversation=key, answer=answer.text, answer_sent=answer.sent_text,
            tools=[ChatCall.model_validate(c) for c in answer.tools],
            cost_usd=Figure(value=answer.cost_usd, origin="assumed",
                            source=f"usage reported by the API at {PRICES_SOURCE}"),
            spent_usd=Figure(value=answer.spent_usd, origin="assumed",
                             source=f"this conversation so far, at {PRICES_SOURCE}"),
            unsupported=answer.unsupported, stop=answer.stop,
            sent=sent,
        )  # fmt: skip

    @app.get("/api/v1/satellite")
    def satellite_view(
        change: Annotated[str, Query(pattern="^(" + "|".join(sim.PRESETS) + ")$")] = "hybrid",
        client_cert: bool = False,
        day: Annotated[str | None, Query(pattern=r"^\d{4}-\d{2}-\d{2}$")] = None,
    ) -> SatelliteView:
        from datetime import date as date_type

        from twinlock.adapters.satellite_report import report

        preset = sim.PRESETS[change]
        chosen = sim.Change(preset.kem, preset.signature, preset.chain, client_cert)
        try:
            when = date_type.fromisoformat(day) if day else datetime.now(UTC).date()
        except ValueError:
            raise HTTPException(422, "day must be a date, YYYY-MM-DD") from None
        if not 2000 <= when.year <= 2100:
            raise HTTPException(422, "day must be between 2000 and 2100")
        found = report(aliases, link_profiles, chosen, when)
        return SatelliteView(
            day=when.isoformat(),
            change=change,
            description=chosen.name,
            networks=[SatNetwork.model_validate(r) for r in found],
        )

    @app.get("/api/v1/report")
    def report(
        fmt: Annotated[str, Query(alias="format", pattern="^(html|md)$")] = "html",
        at: At = None,
    ) -> Response:
        from twinlock.adapters import inventory_report

        with open_twin() as twin:
            when = moment(twin, at)
            built = inventory_report.build(twin.inventory(when, forget), now=when)
        if fmt == "md":
            return Response(
                inventory_report.to_markdown(built),
                media_type="text/markdown; charset=utf-8",
                headers={"Content-Disposition": 'attachment; filename="informe-twinlock.md"'},
            )
        return Response(
            inventory_report.to_html(built),
            media_type="text/html; charset=utf-8",
            headers={"Content-Security-Policy": REPORT_CSP},
        )

    @app.post("/api/v1/scan")
    async def scan_capture(request: Request) -> Response:
        """Read a capture the user dropped on the page. Nothing is kept."""
        import shutil
        import tempfile

        from starlette.concurrency import run_in_threadpool

        from twinlock.adapters.capture.files import CaptureError

        if scanner is None:
            raise HTTPException(404, "reading captures is only available in twinlock ui")
        folder = Path(tempfile.mkdtemp(prefix="twinlock-"))  # readable by its owner only
        path = folder / "capture"
        try:
            size = 0
            with path.open("wb") as out:
                async for chunk in request.stream():
                    size += len(chunk)
                    if size > MAX_CAPTURE:
                        raise HTTPException(413, "the capture is larger than 100 MB")
                    out.write(chunk)
            if size == 0:
                raise HTTPException(422, "the file is empty")
            try:
                text = await run_in_threadpool(scanner, path)
            except CaptureError as err:
                raise HTTPException(422, f"not a capture Twinlock can read: {err}") from err
            return Response(text, media_type="application/json")
        finally:
            shutil.rmtree(folder, ignore_errors=True)

    if static is not None:
        app.mount("/", StaticFiles(directory=static, html=True), name="interface")

    return app


CHAT_MESSAGES = {
    "cap": "this conversation would pass its spending cap: start a new one",
    "rounds": "no answer after several rounds of tools: ask a narrower question",
    "other": "the chat could not answer",
}


def _chat_kind(err: Exception) -> str:
    text = str(err)
    return "cap" if "spending cap" in text else "rounds" if "rounds" in text else "other"


def _api_message(err: Exception) -> str:
    kinds = {
        "AuthenticationError": "Anthropic's API did not accept your credentials "
        "(ant auth login, or set ANTHROPIC_API_KEY)",
        "PermissionDeniedError": "your credentials cannot use this model",
        "RateLimitError": "Anthropic's API asks to wait: try again later",
        "APIConnectionError": "Anthropic's API cannot be reached from this machine",
        "APITimeoutError": "Anthropic's API took too long",
    }
    return kinds.get(type(err).__name__, "Anthropic's API refused the request")


def _local_origin(origin: str, port: int | None = None) -> bool:
    for local in _LOCAL_ORIGINS:
        if not origin.startswith(local):
            continue
        rest = origin[len(local) :]
        if port is not None:
            if rest == f":{port}":
                return True
        elif rest == "" or (rest[0] == ":" and rest[1:].isdigit()):
            return True
    return False


def serve(
    db: Path,
    aliases: Aliases,
    weights: Weights,
    port: int,
    static: Path | None = None,
    browser: bool = False,
    scanner: Callable[[Path], str] | None = None,
    chat: ChatSettings | None = None,
) -> None:
    app = create_app(
        db, aliases, weights, port, static, scanner, chat=chat
    )  # explains what to install if missing
    try:
        import uvicorn
    except ImportError as err:
        raise APIMissingError(
            "the local API needs FastAPI and Uvicorn, which come with Twinlock: reinstall it"
        ) from err
    url = f"http://{HOST}:{port}/" if static else f"http://{HOST}:{port}/api/v1/summary"
    if chat is None:
        print(f"Twinlock on {url} (Ctrl-C to stop). Nothing leaves this machine.")
    else:
        print(f"Twinlock on {url} (Ctrl-C to stop). Chat on: questions you ask leave this "
              f"machine for Anthropic's API, pseudonymised; at most ${chat.cap_usd:.2f} "
              "per conversation.")  # fmt: skip
    if browser:
        import threading
        import webbrowser

        threading.Timer(1.0, webbrowser.open, (url,)).start()
    uvicorn.run(
        app, host=HOST, port=port, log_level="warning", server_header=False, proxy_headers=False
    )


def contract() -> str:
    """The OpenAPI contract, as committed in docs/schema/twin-api.json."""
    return json.dumps(create_app(Path("twin.db")).openapi(), indent=2, sort_keys=True) + "\n"


if __name__ == "__main__":
    print(contract(), end="")
