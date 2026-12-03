"""FastAPI app: serves the UI and runs checks.

Start with scripts/run.ps1 (or: python -m uvicorn seance.api:app). It binds to 127.0.0.1 only. Keep it that
way: the editor saves Python that the checker then runs.
"""

from __future__ import annotations

import contextlib
import functools
import hashlib
import hmac
import json
import secrets
import subprocess
import sys
from pathlib import Path
from typing import Literal

from fastapi.exceptions import RequestValidationError
from fastapi import FastAPI, HTTPException, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import HTMLResponse, JSONResponse, PlainTextResponse, Response
from pydantic import BaseModel, Field, field_validator
from starlette.routing import Route

from . import __version__, config
from .mcp_server import HttpEndpoint
from .programs import (
    MAX_SOURCE_BYTES,
    ProgramError,
    create_program,
    delete_program,
    implementations,
    program_info,
    program_names,
)
from .recorder import ROOT, LegacyRuntimeError, cobc_available, cobc_path, cobol_env

sys.path.insert(0, str(ROOT))

# the MCP server is also served by the app, at /mcp, so any MCP client can reach it with a URL and no paths
MCP_ENDPOINT = HttpEndpoint()


@contextlib.asynccontextmanager
async def _lifespan(_app):
    async with MCP_ENDPOINT.running():
        yield


app = FastAPI(title="Séance", lifespan=_lifespan)


@app.exception_handler(RequestValidationError)
async def _bad_request(request: Request, exc: RequestValidationError):
    """A request the page should not have sent (or a limit that is left): say which part and why, not a raw validation dump."""
    parts = []
    for e in exc.errors()[:3]:
        where = ".".join(str(x) for x in e.get("loc", ()) if x not in ("body", "query"))
        parts.append(f"{where + ': ' if where else ''}{e.get('msg', 'is not valid')}")
    return JSONResponse({"detail": "The request was not accepted. " + "; ".join(parts)}, status_code=422)


@app.exception_handler(Exception)
async def _unexpected(request: Request, exc: Exception):
    """A failure nobody planned for still answers in JSON, with what went wrong, so the page can say it instead of
    showing 'Internal Server Error'. The traceback goes to the server's log."""
    import logging

    logging.getLogger("seance").exception("unhandled error in %s %s", request.method, request.url.path)
    return JSONResponse({"detail": f"{type(exc).__name__}: {exc}"[:600]}, status_code=500)
app.router.routes.append(Route("/mcp", endpoint=MCP_ENDPOINT))

# Threat model: this app compiles and runs code you give it, so a hostile web page must not be able
# to drive it. Two defenses: (1) only answer requests addressed to 127.0.0.1/localhost, which stops
# DNS rebinding; (2) every state-changing request must carry a random per-launch token that only
# the page we serve knows, which stops cross-site requests.
app.state.token = secrets.token_urlsafe(32)
LOOPBACK = {"127.0.0.1", "localhost", "::1"}


def _host_name(header: str) -> str:
    """The host in a Host header, without its port: 127.0.0.1:8000, localhost, [::1]:8000."""
    h = header.strip().lower()
    if h.startswith("["):
        return h[1:h.find("]")] if "]" in h else ""
    return h.rsplit(":", 1)[0] if h.count(":") == 1 else h


@app.middleware("http")
async def only_loopback(request: Request, call_next):
    if _host_name(request.headers.get("host", "")) not in LOOPBACK:
        return PlainTextResponse("Invalid host header", status_code=400)
    return await call_next(request)


@app.middleware("http")
async def require_token(request: Request, call_next):
    if request.url.path.startswith("/api") and request.method not in ("GET", "HEAD", "OPTIONS"):
        sent = request.headers.get("x-seance-token", "")
        if not hmac.compare_digest(sent, app.state.token):
            return JSONResponse({"detail": "Missing or wrong session token. Reload the page."}, status_code=403)
        raw = request.url.path.startswith("/api/data-raw/")  # a file body: streamed, not JSON
        if request.method in ("POST", "PUT") and not raw and request.headers.get("content-length", "0") != "0" and "application/json" not in request.headers.get("content-type", ""):
            return JSONResponse({"detail": "Content-Type must be application/json."}, status_code=415)
    return await call_next(request)


def _is_job(name: str) -> bool:
    from .jobs import job_names

    return name in job_names()


def _require(program: str, implementation: str | None = None) -> None:
    if _is_job(program):
        if implementation is not None and implementation != f"jobs.{program}":
            raise HTTPException(404, f"unknown implementation {implementation!r}")
        return
    if program not in program_names():
        raise HTTPException(404, f"unknown program {program!r}")
    if implementation is not None and implementation not in [i.module for i in implementations(program)]:
        raise HTTPException(404, f"unknown implementation {implementation!r}")


def _run_cli(args: list[str], timeout: int, stdin: str | None = None) -> dict:
    """Run the CLI in a fresh process: no stale imports, and a hung migration cannot hang the server."""
    env = cobol_env()
    env["PYTHONPATH"] = str(ROOT)
    env["PYTHONDONTWRITEBYTECODE"] = "1"  # never run a stale .pyc after a same-second edit
    try:
        proc = subprocess.run([sys.executable, "-m", "seance", *args], cwd=ROOT, input=stdin, capture_output=True, text=True,
                              encoding="utf-8", timeout=timeout, env=env)
    except subprocess.TimeoutExpired:
        raise HTTPException(504, f"Timed out after {timeout} seconds. Does the Python loop forever?")
    try:
        body = json.loads(proc.stdout)
    except json.JSONDecodeError:
        raise HTTPException(500, (proc.stderr or proc.stdout or "no output").strip()[-1500:])
    if isinstance(body, dict) and "error" in body:
        raise HTTPException(422, body["error"])
    return body


# ---------------------------------------------------------------- request bodies

class Copybook(BaseModel):
    name: str
    text: str


class NewProgram(BaseModel):
    name: str = ""
    cobol: str
    copybooks: list[Copybook] = Field(default_factory=list)
    programs: list[Copybook] = Field(default_factory=list)  # programs it CALLs


class NewJob(BaseModel):
    name: str = ""
    jcl: str


class GoldenFile(BaseModel):
    file: str
    base64: str = Field()


class GoldenData(BaseModel):
    filename: str = "mainframe"
    inputs: list[GoldenFile] = Field(default_factory=list)
    outputs: list[GoldenFile] = Field(default_factory=list)
    console_output_base64: str | None = None
    console_input: list[str] | None = Field(default=None, max_length=200)
    code_page: str | None = None


class VerifyRequest(BaseModel):
    program: str
    implementation: str
    rounds: int = Field(default=config.DEFAULT_ROUNDS, ge=0, le=config.MAX_ROUNDS)

    @field_validator("rounds")
    @classmethod
    def validate_rounds(cls, rounds: int) -> int:
        if 0 < rounds < 5:
            raise ValueError("Use zero for saved tests only, or at least five random runs.")
        return rounds


class VerifySetRequest(BaseModel):
    program: str
    implementation: str
    dataset: str = Field(pattern=r"^[a-z0-9][a-z0-9-]{0,79}$")


class SaveRegression(BaseModel):
    program: str
    implementation: str
    key: str = Field(pattern=r"^[0-9a-f]{24}$")


def _plain_lines(lines: list[str]) -> list[str]:
    for line in lines:
        if len(line) > 2000 or any(c in line for c in "\r\n\x00"):
            raise ValueError("Each line must be one line of at most 2000 characters.")
    return lines


class TryRequest(BaseModel):
    program: str
    implementation: str
    files: dict[str, list[str]] = Field(default_factory=dict)
    stdin: list[str] = Field(default_factory=list, max_length=200)
    set: str | None = None

    @field_validator("files")
    @classmethod
    def _files(cls, files: dict[str, list[str]]) -> dict[str, list[str]]:
        if len(files) > 10:
            raise ValueError("At most 10 input files.")
        for lines in files.values():
            if len(lines) > 200:
                raise ValueError("At most 200 lines per file.")
            _plain_lines(lines)
        return files

    @field_validator("stdin")
    @classmethod
    def _stdin(cls, lines: list[str]) -> list[str]:
        return _plain_lines(lines)


class SaveScenario(TryRequest):
    label: str = Field(min_length=1, max_length=80)
    source: str = Field(pattern=r"^[0-9a-f]{16}$")


class MutateRequest(BaseModel):
    program: str
    implementation: str


class SaveSource(BaseModel):
    program: str
    code: str


class TestData(BaseModel):
    filename: str = "data.txt"
    text: str | None = None
    base64: str | None = None
    file: str | None = None  # which input file it is for (ASSIGN name); None when there is only one
    console: bool = False  # the upload is console input, one value per line
    code_page: str | None = None  # EBCDIC code page of a mainframe file, such as cp037


# ---------------------------------------------------------------- endpoints

@functools.lru_cache(maxsize=1)
def _cobc_version() -> str:
    try:
        out = subprocess.run([cobc_path(), "--version"], capture_output=True, text=True, env=cobol_env(), timeout=20).stdout
        return (out.splitlines() or [""])[0].strip()
    except Exception:
        return ""


@app.get("/api/about")
def about():
    return {
        "version": __version__,
        "build": _page_build(),
        "workspace": str(ROOT),
        "cobc": _cobc_version() if cobc_available() else "",
        "legacy_runtime": cobc_available(),
        "defaults": {"rounds": config.DEFAULT_ROUNDS, "max_rounds": config.MAX_ROUNDS, "max_data_records": config.MAX_DATA_RECORDS,
                     "random_records": config.RANDOM_RECORDS},
        "supported": config.SUPPORTED,
        "not_yet": config.NOT_YET,
    }


class McpConfigIn(BaseModel):
    client: str = Field(max_length=40)
    mode: str = Field(default="portable", max_length=20)


_MCP_NEXT = {
    "kiro": "Kiro reconnects the server when the file changes; it is listed under MCP servers in the Kiro panel.",
    "vscode": "Open the MCP view in VS Code (or the file) and start the seance server.",
    "cursor": "Cursor lists it in Settings, MCP; switch it on there.",
    "claude-code": "Claude Code asks once whether to trust the project's servers.",
    "gemini": "Gemini CLI starts it the next time it runs in this folder.",
}


def _mcp_info(client: str, mode: str) -> dict:
    from .mcp_clients import CLIENTS, MODES, render

    c = CLIENTS.get(client)
    if c is None or mode not in MODES:
        raise HTTPException(400, f"client must be one of {', '.join(CLIENTS)}, and mode one of {', '.join(MODES)}")
    if c.project_file and c.user_file:
        where = f"{c.project_file} in this folder, or {c.user_file} for every project"
    else:
        where = c.project_file or f"paste into {c.user_file}"
    note = c.note
    if mode == "portable" and c.portable == "none":
        note = f"{c.name} starts servers outside the project folder, so these settings use this machine's full paths. " + note
    return {"clients": [{"key": k, "name": v.name} for k, v in CLIENTS.items()], "client": client, "mode": mode, "text": render(c, mode),
            "where": where, "note": note.strip(), "can_write": bool(c.project_file), "project_file": c.project_file or "",
            "written": bool(c.project_file and (ROOT / c.project_file).is_file() and "seance" in (ROOT / c.project_file).read_text(encoding="utf-8", errors="replace"))}


@app.get("/api/mcp-config")
def mcp_config_info(client: str = "kiro", mode: str = "portable"):
    """The settings that connect an MCP client to Séance's MCP server (docs/MCP.md)."""
    return _mcp_info(client, mode)


@app.post("/api/mcp-config")
def mcp_config_write(body: McpConfigIn):
    """Write a client's settings file inside this folder. Other servers and settings in it are kept."""
    from .mcp_clients import CLIENTS, write

    _mcp_info(body.client, body.mode)
    try:
        path = write(CLIENTS[body.client], body.mode, ROOT)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    return {"path": path.relative_to(ROOT).as_posix(), "next": _MCP_NEXT.get(body.client, "")}


@app.get("/api/programs")
def programs():
    from .jobs import job_info, job_names

    infos = [program_info(n) for n in program_names()] + [job_info(n) for n in job_names()]
    infos.sort(key=lambda p: p["title"])
    return {"legacy_runtime": cobc_available(), "programs": infos}


@app.get("/api/workspace/handoff")
def download_workspace_handoff():
    from .handoff import workspace_markdown

    body = workspace_markdown(programs()["programs"])
    return Response(body, media_type="text/markdown", headers={
        "Content-Disposition": 'attachment; filename="seance-migration-handoff.md"',
        "Cache-Control": "no-store",
    })


@app.get("/api/programs/{name}")
def one_program(name: str):
    """One program, as listed in the workspace. Cheaper than the whole list after a check or an edit."""
    _require(name)
    if _is_job(name):
        from .jobs import job_info

        return job_info(name)
    return program_info(name)


@app.get("/api/samples")
def samples():
    """The sample library, which is off in the product (a workspace starts empty): SEANCE_SAMPLES=1 turns it on."""
    import os

    if os.environ.get("SEANCE_SAMPLES") != "1":
        return {"samples": [], "groups": []}
    from .samples import catalog

    return catalog()


@app.post("/api/samples/{name}")
async def load_sample(name: str):
    from .samples import install

    try:
        result = await run_in_threadpool(install, name)
    except ProgramError as exc:
        raise HTTPException(400, str(exc))
    return result


@app.delete("/api/samples")
def remove_samples():
    from .samples import remove_all

    try:
        return {"removed": remove_all()}
    except ProgramError as exc:
        raise HTTPException(400, str(exc))


@app.post("/api/programs")
async def add_program(req: NewProgram):
    try:
        return await run_in_threadpool(create_program, req.name, req.cobol, {c.name: c.text for c in req.copybooks}, ROOT,
                                    {c.name: c.text for c in req.programs})
    except ProgramError as exc:
        raise HTTPException(400, str(exc))


@app.post("/api/jobs")
async def add_job(req: NewJob):
    from .jobs import create_job

    try:
        return await run_in_threadpool(create_job, req.name, req.jcl)
    except ProgramError as exc:
        raise HTTPException(400, str(exc))


@app.post("/api/programs/{name}/record")
async def re_record(name: str):
    """Run the real COBOL again on the generated inputs and save its answers (after the COBOL or the data changed)."""
    _require(name)
    if _is_job(name):
        from .jobs import record

        return {"sets": await run_in_threadpool(record, name)}
    from .cases import record_sets

    try:
        return {"sets": await run_in_threadpool(record_sets, name)}
    except LegacyRuntimeError as exc:
        raise HTTPException(400, str(exc))


@app.delete("/api/programs/{name}")
def remove_program(name: str):
    try:
        delete_program(name)
    except ProgramError as exc:
        raise HTTPException(400, str(exc))
    return {"deleted": name}


class ApplyTranslation(BaseModel):
    mode: Literal["translate", "restore"] = "translate"
    fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")


@app.get("/api/programs/{name}/draft-preview")
async def redraft_preview(name: str, mode: Literal["translate", "restore"] = "translate"):
    _require(name)
    if _is_job(name):
        raise HTTPException(400, "A job runs the Python of its programs. Translate those instead.")
    from .redraft import DraftError, StaleDraft, preview

    try:
        return await run_in_threadpool(preview, name, ROOT, mode)
    except StaleDraft as exc:
        raise HTTPException(409, str(exc)) from exc
    except DraftError as exc:
        raise HTTPException(422, str(exc)) from exc


@app.post("/api/programs/{name}/draft-check")
async def check_draft(name: str, request: ApplyTranslation):
    _require(name)
    if _is_job(name):
        raise HTTPException(400, "A job runs the Python of its programs. Test those drafts instead.")
    payload = request.model_dump_json()
    return await run_in_threadpool(_run_cli, ["draft-check", name], config.VERIFY_TIMEOUT, payload)


@app.post("/api/programs/{name}/draft")
async def redraft(name: str, request: ApplyTranslation):
    _require(name)
    if _is_job(name):
        raise HTTPException(400, "A job runs the Python of its programs. Translate those instead.")
    from .redraft import DraftError, StaleDraft, apply

    try:
        return await run_in_threadpool(apply, name, ROOT, request.mode, request.fingerprint)
    except StaleDraft as exc:
        raise HTTPException(409, str(exc)) from exc
    except DraftError as exc:
        raise HTTPException(422, str(exc)) from exc


@app.get("/api/source")
def source(program: str, implementation: str):
    _require(program, implementation)
    if _is_job(program):
        from .jobs import job_programs

        return {"legacy": (ROOT / "legacy" / program / f"{program}.jcl").read_text(encoding="utf-8-sig", errors="replace"), "called": {},
                "migrated": "", "spec": "", "editable": False, "job": True, "programs": job_programs(program)}
    impl_path = ROOT / (implementation.replace(".", "/") + ".py")
    spec_path = ROOT / "docs" / "specs" / f"{program}.md"
    return {
        "legacy": (ROOT / "legacy" / program / f"{program}.cbl").read_text(encoding="utf-8-sig", errors="replace"),
        # the programs it CALLs, by PROGRAM-ID, so the code view can show them too
        "called": {m.program_id: m.path.read_text(encoding="utf-8-sig", errors="replace") for m in _called(program)},
        "migrated": impl_path.read_text(encoding="utf-8-sig"),
        "spec": spec_path.read_text(encoding="utf-8") if spec_path.exists() else "",
        "editable": implementation == f"migrated.{program}",
        "backup_available": implementation == f"migrated.{program}" and impl_path.with_suffix(".py.bak").is_file(),
    }


def _called(program: str):
    from .recorder import get_model

    try:
        return get_model(program)._every()[1:]
    except Exception:
        return []


@app.put("/api/source")
def save_source(req: SaveSource):
    _require(req.program)
    if _is_job(req.program):
        raise HTTPException(400, "A job has no Python of its own.")
    if len(req.code.encode("utf-8")) > MAX_SOURCE_BYTES:
        raise HTTPException(400, "Code is too large.")
    try:
        compile(req.code, f"migrated/{req.program}.py", "exec")
    except SyntaxError as exc:
        raise HTTPException(400, f"Syntax error on line {exc.lineno}: {exc.msg}")
    target = ROOT / "migrated" / f"{req.program}.py"
    from .redraft import save_python

    save_python(target, req.code)
    return {"saved": target.relative_to(ROOT).as_posix()}


@app.get("/api/layout")
def layout(program: str):
    _require(program)
    from .layout import leaves
    from .recorder import get_model

    model = get_model(program)
    files = []
    for f in model.all_files:
        rec = f.record
        fields = []
        for lf in leaves(rec) if rec else []:
            it = lf.item
            fields.append({"name": lf.name, "start": lf.offset + 1, "end": lf.offset + lf.width, "kind": it.kind, "usage": it.usage,
                           "digits": it.digits, "scale": it.scale, "signed": it.signed, "pic": it.pic})
        files.append({"name": f.name, "assign": f.assign, "input": f.is_input, "output": f.is_output, "lines": f.organization == "line",
                      "record": rec.name if rec else None, "size": f.size, "fields": fields,
                      "text": all(x["usage"] == "display" for x in fields)})
    return {"format": "fixed" if model.fixed else "free", "files": files, "console_input": model.all_accepts, "notes": model.notes,
            "unsupported": model.unsupported}


@app.get("/api/sample")
def sample(program: str, limit: int = 6):
    """Input to start a try from: the first records of the first saved test set, as text."""
    _require(program)
    from .cases import load_set, set_names, show
    from .recorder import get_model

    model = get_model(program)
    names = set_names(program)
    out = {"files": {f.assign: [] for f in model.inputs}, "stdin": [], "set": None}
    pick = "random" if "random" in names else (names[0] if names else None)
    if pick:
        case, _, _ = load_set(program, pick)
        for f in model.inputs:
            from .cases import _units

            units = _units(f, case.files.get(f.assign, b""))
            out["files"][f.assign] = [show(u).rstrip() for u in units[:max(1, min(limit, 50))]]
        out["stdin"] = case.stdin[:200]  # all of it: a shorter list can leave an input loop waiting forever
        out["set"] = pick
    return out


@app.get("/api/data")
def list_data(program: str):
    _require(program)
    if _is_job(program):
        from .jobs import load, set_names

        return {"sets": [{"set": n, "label": load(program, n)[2]["label"], "records": load(program, n)[2].get("records", 0), "console_lines": 0,
                          "removable": False, "cobol_error": load(program, n)[2].get("error")} for n in set_names(program)]}
    from .cases import describe_sets

    return {"sets": describe_sets(program)}


@app.post("/api/data/{program}")
async def upload_data(program: str, body: TestData):
    _require(program)
    if not cobc_available():
        raise HTTPException(503, "GnuCOBOL runtime not found")
    import base64
    import binascii

    from .cases import ENC, add_uploaded

    try:
        if body.base64 is not None:
            data = base64.b64decode(body.base64, validate=True)
        else:
            data = (body.text or "").encode(ENC, errors="replace")
    except binascii.Error:
        raise HTTPException(400, "The file could not be read.")
    if body.console:
        stdin, data, target = data.decode(ENC).splitlines(), b"", None
    else:
        stdin, target = None, body.file
    try:
        return await run_in_threadpool(add_uploaded, program, body.filename, data, target, stdin, ROOT, body.code_page)
    except (ValueError, LegacyRuntimeError) as exc:
        raise HTTPException(400, str(exc))


@app.post("/api/data-raw/{program}")
async def upload_data_raw(program: str, request: Request, filename: str = "upload.dat", file: str | None = None, code_page: str | None = None,
                          console: bool = False):
    """The same as /api/data, but the file is the request body: the page does not have to hold a copy of it, and there is no size limit."""
    _require(program)
    if not cobc_available():
        raise HTTPException(503, "GnuCOBOL runtime not found")
    import os
    import tempfile

    from .cases import ENC, add_uploaded

    fd, tmp = tempfile.mkstemp(prefix="seance_upload_")
    try:
        with os.fdopen(fd, "wb") as out:
            async for chunk in request.stream():
                out.write(chunk)
        data = Path(tmp).read_bytes()
    finally:
        Path(tmp).unlink(missing_ok=True)
    stdin, target = (data.decode(ENC).splitlines(), None) if console else (None, file)
    if console:
        data = b""
    try:
        return await run_in_threadpool(add_uploaded, program, filename, data, target, stdin, ROOT, code_page or None)
    except (ValueError, LegacyRuntimeError) as exc:
        raise HTTPException(400, str(exc))


@app.post("/api/golden/{program}")
async def upload_golden(program: str, body: GoldenData):
    """A parallel run: input data and the output your own mainframe produced for it, to check the Python against."""
    _require(program)
    if _is_job(program):
        raise HTTPException(400, "Add mainframe output to the programs a job runs.")
    if not cobc_available():
        raise HTTPException(503, "GnuCOBOL runtime not found")
    import base64
    import binascii

    from .cases import add_golden

    def raw(b64: str) -> bytes:
        return base64.b64decode(b64, validate=True)

    try:
        inputs = {x.file: raw(x.base64) for x in body.inputs}
        outputs = {x.file: raw(x.base64) for x in body.outputs}
        console = raw(body.console_output_base64) if body.console_output_base64 is not None else None
    except binascii.Error:
        raise HTTPException(400, "A file could not be read.")
    try:
        _plain_lines(body.console_input or [])
        return await run_in_threadpool(add_golden, program, body.filename, inputs, outputs, console, body.console_input, ROOT, body.code_page)
    except (ValueError, LegacyRuntimeError) as exc:
        raise HTTPException(400, str(exc))


@app.get("/api/analysis")
async def analysis(program: str):
    """Static analysis of one program: metrics, flow, business rules, data dictionary, lineage and dependencies."""
    _require(program)
    from .analyze import analyze

    try:
        return await run_in_threadpool(analyze, program)
    except ValueError as exc:
        raise HTTPException(422, str(exc))


@app.get("/api/analysis/rules")
async def analysis_rules(program: str):
    """The business rules as Gherkin scenarios."""
    _require(program)
    from .analyze import analyze, gherkin
    from .export import safe_filename

    try:
        a = await run_in_threadpool(analyze, program)
    except ValueError as exc:
        raise HTTPException(422, str(exc))
    return Response(gherkin(a), media_type="text/plain; charset=utf-8", headers={"Content-Disposition": f'attachment; filename="{safe_filename(program)}-rules.feature"'})


@app.get("/api/portfolio")
async def portfolio_view():
    from .analyze import portfolio

    return await run_in_threadpool(portfolio)


@app.get("/api/portfolio.csv")
async def portfolio_csv_view():
    from .analyze import portfolio, portfolio_csv

    p = await run_in_threadpool(portfolio)
    return Response(portfolio_csv(p), media_type="text/csv; charset=utf-8", headers={"Content-Disposition": 'attachment; filename="seance-assessment.csv"'})


@app.get("/api/history")
def check_history(program: str, implementation: str):
    """Every check of this Python, newest first."""
    _require(program, implementation)
    from .report import history

    return {"history": history(implementation, ROOT)}


@app.delete("/api/data/{program}/{name}")
def delete_data(program: str, name: str):
    _require(program)
    from .cases import remove_uploaded

    try:
        remove_uploaded(program, name)
    except ValueError as exc:
        raise HTTPException(400, str(exc))
    return {"deleted": name}


@app.post("/api/regressions")
async def save_regression(req: SaveRegression):
    _require(req.program, req.implementation)
    if _is_job(req.program):
        raise HTTPException(400, "Only individual programs currently support saved random failures.")
    if not cobc_available():
        raise HTTPException(503, "GnuCOBOL runtime not found")
    from .regression import UnavailableCapture, promote

    try:
        return await run_in_threadpool(promote, req.program, req.implementation, req.key, ROOT)
    except UnavailableCapture as exc:
        raise HTTPException(409, str(exc)) from exc
    except (ValueError, LegacyRuntimeError) as exc:
        raise HTTPException(422, str(exc)) from exc


@app.post("/api/verify-set")
async def run_verify_set(req: VerifySetRequest):
    _require(req.program, req.implementation)
    if _is_job(req.program):
        raise HTTPException(400, "Use Run Saved Tests Only for a JCL job.")
    return await run_in_threadpool(
        _run_cli, ["verify-set", req.program, req.dataset, "--impl", req.implementation], config.VERIFY_TIMEOUT
    )


@app.post("/api/verify")
async def run_verify(req: VerifyRequest):
    _require(req.program, req.implementation)
    if not cobc_available():
        raise HTTPException(503, "GnuCOBOL runtime not found")
    args = ["verify", req.program, "--impl", req.implementation, "--rounds", str(req.rounds), "--json"]
    return await run_in_threadpool(_run_cli, args, config.VERIFY_TIMEOUT)


@app.post("/api/mutate")
async def run_mutate(req: MutateRequest):
    _require(req.program, req.implementation)
    return await run_in_threadpool(_run_cli, ["mutate", req.program, "--impl", req.implementation, "--json"], config.VERIFY_TIMEOUT)


@app.get("/api/xref")
def cross_reference(q: str = "", name: str = ""):
    """Where a name is used across the workspace. q: names that contain it, with counts; name: every line that names it."""
    import re

    from .xref import hits, names

    if name:
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,40}", name):
            raise HTTPException(400, "That is not a COBOL name.")
        return {"name": name.upper(), "hits": hits(name)}
    return {"names": names(q[:40])}


RECORD_LIMIT = 1000


@app.get("/api/records")
def records(program: str, dataset: str, side: str = "input", file: str = "", format: str = "json"):
    """The records of one file of a saved set, split into the fields of its record layout. format=csv downloads them."""
    import csv
    import io

    from .cases import _units, decode_fields, load_set, set_names, show
    from .recorder import get_model

    _require(program)
    if _is_job(program):
        raise HTTPException(400, "A job's data sets are shown step by step on its Test Data tab.")
    if dataset not in set_names(program) or side not in ("input", "output"):
        raise HTTPException(404, "There is no such saved set.")
    case, result, _ = load_set(program, dataset)
    data = dict(case.files if side == "input" else result.outputs)
    data = {k: v for k, v in data.items() if k not in ("SQLDB", "CICSDB")}
    if side == "output" and result.stdout:
        data["console"] = result.stdout.encode("latin-1", errors="replace")
    files = sorted(data)
    if not files:
        return {"dataset": dataset, "side": side, "file": "", "files": [], "fields": [], "rows": [], "total": 0, "truncated": False}
    assign = file or files[0]
    if assign not in data:
        raise HTTPException(404, f"The set has no {side} file {assign}.")
    model = get_model(program)
    f = None if assign == "console" else next((x for x in model.all_files if x.assign == assign), None)
    units = _units(f, data[assign])
    if f is not None and f.record is not None:
        fields = [n for n, _ in decode_fields(f, units[0] if units else b"")]
        rows = [[v for _, v in decode_fields(f, u)] for u in units[:RECORD_LIMIT]]
    else:
        fields = ["Line"]
        rows = [[show(u)] for u in units[:RECORD_LIMIT]]
    if format == "csv":
        buf = io.StringIO()
        w = csv.writer(buf)
        w.writerow(fields)
        w.writerows([[v for _, v in decode_fields(f, u)] for u in units] if f is not None and f.record is not None else [[show(u)] for u in units])
        name = f"{program}-{dataset}-{side}-{assign}.csv".replace("/", "_")
        return Response(buf.getvalue(), media_type="text/csv; charset=utf-8", headers={"Content-Disposition": f'attachment; filename="{name}"'})
    return {"dataset": dataset, "side": side, "file": assign, "files": files, "fields": fields, "rows": rows,
            "total": len(units), "truncated": len(units) > RECORD_LIMIT}


@app.post("/api/doctor")
async def setup_check():
    """The same checks as python -m seance doctor. A POST because it compiles a small program (in a temporary folder)."""
    from dataclasses import asdict

    from .doctor import run

    checks = await run_in_threadpool(run)
    return {"version": __version__, "ok": not any(c.level == "fail" for c in checks), "checks": [asdict(c) for c in checks]}


@app.post("/api/gapfill")
async def run_gapfill(req: MutateRequest):
    """Search for inputs that catch the planted bugs the saved records missed, and save them as test sets."""
    _require(req.program, req.implementation)
    if not cobc_available():
        raise HTTPException(503, "GnuCOBOL runtime not found")
    return await run_in_threadpool(_run_cli, ["fill-gaps", req.program, "--impl", req.implementation, "--json"], config.VERIFY_TIMEOUT * 2)


@app.post("/api/try")
async def try_input(req: TryRequest):
    _require(req.program, req.implementation)
    if not cobc_available():
        raise HTTPException(503, "GnuCOBOL runtime not found")
    payload = json.dumps({"files": req.files, "stdin": req.stdin, "set": req.set})
    return await run_in_threadpool(_run_cli, ["try", req.program, "--impl", req.implementation], config.COMPARE_TIMEOUT, payload)


@app.post("/api/try/save")
async def save_try_input(req: SaveScenario):
    _require(req.program, req.implementation)
    if _is_job(req.program) or req.set:
        raise HTTPException(400, "Only typed input for a program can be saved as a new test.")
    if not cobc_available():
        raise HTTPException(503, "GnuCOBOL runtime not found")
    from .scenario import save

    try:
        return await run_in_threadpool(save, req.program, req.label, req.files, req.stdin, req.source, ROOT)
    except (ValueError, LegacyRuntimeError) as exc:
        raise HTTPException(400, str(exc)) from exc


@app.get("/api/report")
def last_report(program: str, implementation: str):
    """The last check of this Python, if any, with a flag saying whether the code changed since."""
    _require(program, implementation)
    from .programs import last_check

    p = ROOT / "build" / "reports" / f"{implementation.replace('.', '_')}.json"
    if not p.exists():
        return {"report": None}
    body = json.loads(p.read_text(encoding="utf-8"))
    md = p.with_suffix(".md")
    body["markdown"] = md.read_text(encoding="utf-8") if md.exists() else ""
    return {"report": body, "status": last_check(implementation)}


@app.get("/api/download/{program}")
def download(program: str, what: str, implementation: str):
    _require(program, implementation)
    from .export import bundle, report_markdown, safe_filename

    if what == "bundle":
        name, data = bundle(program, implementation)
        return Response(data, media_type="application/zip", headers={"Content-Disposition": f'attachment; filename="{safe_filename(name)}"'})
    if what == "python":
        text = (ROOT / (implementation.replace(".", "/") + ".py")).read_text(encoding="utf-8-sig")
        return Response(text, media_type="text/x-python", headers={"Content-Disposition": f'attachment; filename="{safe_filename(program)}.py"'})
    if what == "html":
        from .export import report_html

        page = report_html(program, implementation)
        if page is None:
            raise HTTPException(404, "No check has been run for this Python yet.")
        return Response(page, media_type="text/html; charset=utf-8", headers={"Content-Disposition": f'attachment; filename="{safe_filename(program)}-report.html"'})
    if what == "json":
        p = ROOT / "build" / "reports" / f"{implementation.replace('.', '_')}.json"
        if not p.exists():
            raise HTTPException(404, "No check has been run for this Python yet.")
        return Response(p.read_text(encoding="utf-8"), media_type="application/json",
                        headers={"Content-Disposition": f'attachment; filename="{safe_filename(program)}-report.json"'})
    if what == "report":
        text = report_markdown(program, implementation)
        if text is None:
            raise HTTPException(404, "No check has been run for this Python yet.")
        return Response(text, media_type="text/markdown", headers={"Content-Disposition": f'attachment; filename="{safe_filename(program)}-report.md"'})
    raise HTTPException(400, "what must be bundle, python, report, html or json")


def _page_build() -> str:
    """A short id of the page being served. The page compares it with the server's on focus and offers a reload when they differ."""
    first, second = ((ROOT / "web" / name).read_bytes() for name in ("index.html", "lab.html"))
    return hashlib.sha256(first + b"\x00" + second).hexdigest()[:10]


@app.get("/", response_class=HTMLResponse)
def index():
    style, view = (ROOT / "web" / "lab.html").read_text(encoding="utf-8").split("<!-- LAB_VIEW -->", 1)
    html = (ROOT / "web" / "index.html").read_text(encoding="utf-8")
    html = (html.replace("__LAB_STYLE__", style).replace("__LAB_VIEW__", view)
            .replace("__SESSION_TOKEN__", app.state.token).replace("__BUILD__", _page_build()))
    return HTMLResponse(html, headers={"Cache-Control": "no-store", "Referrer-Policy": "no-referrer"})


class LabConversion(BaseModel):
    source: Literal["json", "yaml", "toml", "kubernetes"]
    target: Literal["json", "yaml", "toml", "compose"]
    text: str = Field(min_length=1, max_length=120_000)


class LabEvidence(LabConversion):
    candidate: str = Field(min_length=1, max_length=120_000)


class RepairReplay(BaseModel):
    model_config = {"extra": "forbid"}
    rounding: bool = Field(strict=True)
    error_status: bool = Field(strict=True)
    seed: int | None = Field(default=None, strict=True, ge=0, le=999_999)


class LoanScenario(BaseModel):
    cents: int = Field(strict=True, ge=0, le=999_999_999)
    rate: int = Field(strict=True, ge=0, le=99_999)
    months: int = Field(strict=True, ge=0, le=999)


class LabReview(BaseModel):
    provider: Literal["openai", "anthropic"]
    confirmation: Literal[True]
    source: str = Field(min_length=1, max_length=120_000)
    result: str = Field(min_length=1, max_length=120_000)


@app.get("/api/lab/catalog")
def lab_catalog():
    from .compose_lab import SAMPLE
    from .model_review import status

    return {"kubernetes": SAMPLE, "runtime": cobc_available(), **status()}


@app.post("/api/lab/convert")
def lab_convert(payload: LabConversion):
    from . import compose_lab, format_lab

    try:
        if (payload.source, payload.target) == ("kubernetes", "compose"):
            result = compose_lab.convert(payload.text)
            return {**result, "scope": "Mapped deployment settings only; no container was started.",
                    "filename": "compose.yaml"}
        if payload.source == "kubernetes" or payload.target == "compose":
            raise HTTPException(422, "Use Kubernetes with Docker Compose, or choose two data formats.")
        result = format_lab.convert(payload.source, payload.target, payload.text)
        return {**result, "scope": "Reparsed output and compared data values and types; formatting is not preserved.",
                "filename": f"converted.{payload.target}"}
    except (compose_lab.ComposeLabError, format_lab.FormatLabError) as exc:
        raise HTTPException(422, str(exc)) from None


@app.post("/api/lab/evidence")
def lab_evidence(payload: LabEvidence):
    from . import compose_lab, format_lab, lab_evidence as evidence

    try:
        return evidence.review(payload.source, payload.target, payload.text, payload.candidate)
    except (evidence.FormatEvidenceError, compose_lab.ComposeLabError, format_lab.FormatLabError) as exc:
        raise HTTPException(422, str(exc)) from None


@app.post("/api/lab/repair")
def lab_repair(payload: RepairReplay):
    from .repair_replay import replay

    try:
        return replay(payload.rounding, payload.error_status, payload.seed)
    except LegacyRuntimeError as exc:
        raise HTTPException(503, str(exc)) from None


@app.post("/api/lab/scenario")
def lab_scenario(payload: LoanScenario):
    from .lab_challenge import scenario

    try:
        return scenario(payload.cents, payload.rate, payload.months)
    except LegacyRuntimeError as exc:
        raise HTTPException(503, str(exc)) from None


@app.post("/api/lab/review")
def lab_review(payload: LabReview):
    from . import model_review

    try:
        return model_review.review(payload.provider, {"source": payload.source, "result": payload.result})
    except model_review.ModelReviewError as exc:
        raise HTTPException(exc.status_code, str(exc)) from None


@app.post("/api/lab/challenge")
def lab_challenge():
    from .lab_challenge import run

    try:
        return run()
    except LegacyRuntimeError as exc:
        raise HTTPException(503, str(exc)) from None


@app.get("/lab", response_class=HTMLResponse)
def lab_page():
    """Serve the unified app for older Proof Lab bookmarks."""
    return index()
