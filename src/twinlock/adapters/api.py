"""The twin's local API, for the interface of version 0.5.

Read-only, and only for this machine:

- it listens on 127.0.0.1 and nowhere else (HOST is not configurable);
- it refuses requests whose Host header is not 127.0.0.1 or localhost, so a
  web page cannot reach it by pointing a name of its own at 127.0.0.1
  (DNS rebinding);
- it allows no cross-origin requests: no CORS headers, and any request that
  says it comes from another origin is refused;
- it only answers GET.

The contract is docs/schema/twin-api.json (OpenAPI); a test keeps it in step.
"""

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Annotated, Any

from twinlock import __version__
from twinlock.core.priority import Weights, parse_weights, score
from twinlock.core.twin import Aliases, differences

HOST = "127.0.0.1"
ALLOWED_HOSTS = ["127.0.0.1", "localhost"]
_LOCAL_ORIGINS = ("http://127.0.0.1", "http://localhost")
SECURITY_HEADERS = {
    "Cache-Control": "no-store",
    "Content-Security-Policy": "default-src 'none'; frame-ancestors 'none'",
    "Referrer-Policy": "no-referrer",
    "X-Content-Type-Options": "nosniff",
}


class APIMissingError(RuntimeError):
    pass


def create_app(
    db: Path,
    aliases: Aliases | None = None,
    weights: Weights | None = None,
    port: int | None = None,
) -> Any:
    """The app. With a port, only pages served from that port count as this origin."""
    try:
        from fastapi import FastAPI, HTTPException, Query, Request
        from fastapi.responses import JSONResponse
        from pydantic import BaseModel
        from starlette.middleware.trustedhost import TrustedHostMiddleware
    except ImportError as err:
        raise APIMissingError(
            "the local API needs: uv sync --extra api (or pip install twinlock[api])"
        ) from err

    from twinlock.adapters.store.twin_db import Twin

    aliases = aliases or Aliases()
    weights = weights or parse_weights()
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
        machine: str
        machine_key: str
        port: int
        transport: str
        protocol: str
        state: str
        versions: list[str]
        groups: list[str]
        certificate: str | None

    class Link(BaseModel):
        client: str
        service: str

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
        if request.method != "GET":
            return JSONResponse({"detail": "the twin API is read-only"}, 405)
        response = await call_next(request)
        response.headers.update(SECURITY_HEADERS)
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
        return [
            Service(
                machine=v.machine, machine_key=v.machine_key, port=v.port, transport=v.transport,
                protocol=v.protocol, state=v.state, versions=list(v.versions),
                groups=list(v.groups), certificate=v.certificate,
            )
            for v in sorted(snap.services.values(), key=lambda v: v.name)
        ]  # fmt: skip

    @app.get("/api/v1/links")
    def links(at: At = None) -> list[Link]:
        with open_twin() as twin:
            snap = twin.snapshot(moment(twin, at), forget)
        return sorted(
            (Link(client=snap.machines[c], service=snap.services[s].name) for c, s in snap.links),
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

    return app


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


def serve(db: Path, aliases: Aliases, weights: Weights, port: int) -> None:
    app = create_app(db, aliases, weights, port)  # explains what to install if FastAPI is missing
    try:
        import uvicorn
    except ImportError as err:
        raise APIMissingError(
            "the local API needs: uv sync --extra api (or pip install twinlock[api])"
        ) from err

    print(f"Twin API on http://{HOST}:{port}/api/v1/summary (Ctrl-C to stop)")
    uvicorn.run(
        app, host=HOST, port=port, log_level="warning", server_header=False, proxy_headers=False
    )


def contract() -> str:
    """The OpenAPI contract, as committed in docs/schema/twin-api.json."""
    return json.dumps(create_app(Path("twin.db")).openapi(), indent=2, sort_keys=True) + "\n"


if __name__ == "__main__":
    print(contract(), end="")
