"""HTTP for the simulated key server, with the paths of ETSI GS QKD 014 V1.1.1.

The standard identifies the calling application by its TLS client
certificate. This simulation runs two key servers in one process on
127.0.0.1, so the key server is chosen by the first part of the path
instead: /KME_A/api/v1/keys/... or /KME_B/api/v1/keys/...
"""

import secrets
from typing import Annotated

from fastapi import Body, FastAPI, HTTPException, Query
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field

from twinlock.core.keyserver import MESSAGES, KeyServer, KeyServerError


class KeyRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")  # extensions are not supported: refuse them

    number: int = 1
    size: int | None = None


class KeyId(BaseModel):
    key_ID: str = Field(max_length=64)  # noqa: N815 - the standard's field name


class KeyIds(BaseModel):
    key_IDs: list[KeyId] = Field(max_length=128)  # noqa: N815


def create_app(stored_bits: int = 1_000_000) -> FastAPI:
    a = KeyServer("KME_A", "SAE_A", stored_bits=stored_bits, source=secrets.token_bytes)
    servers = {"KME_A": a, "KME_B": a.peer("KME_B", "SAE_B")}
    app = FastAPI(title="Twinlock simulated QKD key server (ETSI GS QKD 014)",
                  docs_url=None, redoc_url=None, openapi_url=None)  # fmt: skip

    def server(kme: str) -> KeyServer:
        if kme not in servers:
            raise HTTPException(404, "unknown key server")
        return servers[kme]

    def answer(call: object) -> JSONResponse:
        return JSONResponse(call, headers={"Cache-Control": "no-store"})

    def refuse(err: KeyServerError) -> JSONResponse:
        return JSONResponse({"message": MESSAGES.get(err.kind, "bad request")}, status_code=400)

    @app.get("/{kme}/api/v1/keys/{sae}/status")
    def status(kme: str, sae: str) -> JSONResponse:
        try:
            return answer(server(kme).status(sae))
        except KeyServerError as err:
            return refuse(err)

    @app.post("/{kme}/api/v1/keys/{sae}/enc_keys")
    def enc_keys(kme: str, sae: str, request: Annotated[KeyRequest | None, Body()] = None
                 ) -> JSONResponse:  # fmt: skip
        r = request or KeyRequest()
        try:
            s = server(kme)
            return answer(s.enc_keys(sae, r.number, 256 if r.size is None else r.size))
        except KeyServerError as err:
            return refuse(err)

    @app.get("/{kme}/api/v1/keys/{sae}/enc_keys")
    def enc_keys_get(kme: str, sae: str, number: int = 1, size: int = 256) -> JSONResponse:
        try:
            return answer(server(kme).enc_keys(sae, number, size))
        except KeyServerError as err:
            return refuse(err)

    @app.post("/{kme}/api/v1/keys/{sae}/dec_keys")
    def dec_keys(kme: str, sae: str, request: KeyIds) -> JSONResponse:
        try:
            return answer(server(kme).dec_keys(sae, [k.key_ID for k in request.key_IDs]))
        except KeyServerError as err:
            return refuse(err)

    @app.get("/{kme}/api/v1/keys/{sae}/dec_keys")
    def dec_keys_get(kme: str, sae: str, key_ID: Annotated[str, Query(max_length=64)]  # noqa: N803
                     ) -> JSONResponse:  # fmt: skip
        try:
            return answer(server(kme).dec_keys(sae, [key_ID]))
        except KeyServerError as err:
            return refuse(err)

    return app
