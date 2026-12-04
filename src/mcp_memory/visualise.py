"""Graph visualisation endpoint for the MCP memory server."""

from __future__ import annotations

from dataclasses import asdict
import importlib.resources
import json
from typing import TYPE_CHECKING

from starlette.requests import Request
from starlette.responses import HTMLResponse, JSONResponse, Response

from . import activity, dream, dream_status
from .eval import evaluate_cached_async
from .metrics import usage_over_time
from .models import MAX_VOTE_MAGNITUDE, VALID_STATUSES

if TYPE_CHECKING:
    from collections.abc import Callable

    from mcp.server.mcpserver import MCPServer

    from .models import Entity, Observation, Relation
    from .storage import NodeList, Storage

_TEMPLATES = importlib.resources.files("mcp_memory").joinpath("templates")
_VISUALISE_HTML = (
    _TEMPLATES
    .joinpath("visualise.html")
    .read_text(encoding="utf-8")
    .replace("{{CONFIG}}", json.dumps({"statuses": VALID_STATUSES, "maxVoteMagnitude": MAX_VOTE_MAGNITUDE}))
)
_STATIC = importlib.resources.files("mcp_memory").joinpath("static")
_VISUALISE_APP_JS = _STATIC.joinpath("visualise.js").read_text(encoding="utf-8")
_VISUALISE_APP_CSS = _STATIC.joinpath("visualise.css").read_text(encoding="utf-8")
# Linux PID_MAX_LIMIT, the largest PID any supported platform hands out.
_MAX_PID = 4_194_304


def get_projects(db: Storage) -> list[str]:
    """Return all project names from the database."""
    return db.projects.names()


def get_project_paths(db: Storage) -> dict[str, list[str]]:
    """Return registered on-disk paths grouped by project name."""
    grouped: dict[str, list[str]] = {}
    for project, path in db.projects.paths():
        grouped.setdefault(project, []).append(path)
    return grouped


def get_dream_state() -> dict[str, object]:
    """Compose the persisted dream status with live idle so the UI polls it in one call.

    The dream persists each tier's config, the latest pass, and any in-flight pass
    (``running``) to a marker file; this reads that marker and pairs it with the
    server's own live idle time. When the marker is absent (the server never started
    with dreaming configured), ``tiers`` is empty but live idle is still included.
    """
    dream.free_stale_session()
    status = dream_status.read_status()
    return {
        "available": status is not None,
        "tiers": status["configs"] if status else {},
        "last_pass": status["last_pass"] if status else None,
        "running": status["running"] if status else None,
        "progress": status["progress"] if status else None,
        "idle_seconds": activity.idle_seconds(),
        "last_activity": activity.last_activity(),
    }


def _serialise_observation(observation: Observation) -> dict[str, object]:
    return {
        "content": observation.content,
        "content_hash": observation.content_hash,
        "vote_score": observation.vote_score,
        "created_at": observation.created_at,
        "provenance": observation.provenance,
    }


def _serialise_entity(entity: Entity, rank: int | None = None, *, observations: bool = True) -> dict[str, object]:
    serialised: dict[str, object] = {
        "name": entity.name,
        "entity_type": entity.entity_type,
        "project": entity.project_name,
        "status": entity.status,
        "created_at": entity.created_at,
        "updated_at": entity.updated_at,
        "vote_score": entity.vote_score,
    }
    if observations:
        serialised["observations"] = [_serialise_observation(o) for o in entity.observations]
    if rank is None:
        return serialised
    return {"rank": rank, **serialised}


def _serialise_relations(result: NodeList) -> list[dict[str, object]]:
    by_project = result.get("relations_by_project")
    if by_project is None:
        return [_serialise_relation(r) for r in result["relations"]]
    return [_serialise_relation(r, project) for project, group in by_project.items() for r in group]


def _serialise_relation(relation: Relation, project: str | None = None) -> dict[str, object]:
    serialised: dict[str, object] = {
        "source": relation.source,
        "target": relation.target,
        "relation_type": relation.relation_type,
    }
    if project is not None:
        serialised["project"] = project
    if relation.source_project is not None:
        serialised["source_project"] = relation.source_project
    if relation.target_project is not None:
        serialised["target_project"] = relation.target_project
    return serialised


def _serialise_graph(
    result: NodeList, *, ranked: bool = False, observations: bool = True
) -> dict[str, list[dict[str, object]]]:
    return {
        "entities": [
            _serialise_entity(entity, position if ranked else None, observations=observations)
            for position, entity in enumerate(result["entities"], start=1)
        ],
        "relations": _serialise_relations(result),
    }


def get_all_graph_data(db: Storage, project: str | None = None) -> dict[str, list[dict[str, object]]]:
    """Return all entities and relations for a project (or all projects) as serialisable dicts.

    Observations are left out - fetch them per entity with ``get_entity_observations``.
    """
    return _serialise_graph(db.reads.all_entities(project, compact=True), observations=False)


def get_entity_observations(db: Storage, project: str, name: str) -> list[dict[str, object]]:
    """Return one entity's full observations as serialisable dicts."""
    entity = db.reads.get_entity(project, name, max_observation_chars=-1)
    return [_serialise_observation(o) for o in entity.observations]


def search_graph(
    db: Storage,
    query: str,
    project: str | None = None,
    match_all: bool = False,
    limit: int | None = None,
) -> dict[str, list[dict[str, object]]]:
    """Run the same recency-weighted BM25 search the LLM tools use, as serialisable dicts.

    Faithful to the MCP search tools: calls db.reads.search directly with the tool default
    limit for the chosen scope (10 when project-scoped, 50 for all projects). Each entity
    carries a 1-based rank matching its position in the ranked list.
    """
    effective_limit = limit if limit is not None else (10 if project else 50)
    return _serialise_graph(
        db.reads.search(project, query, limit=effective_limit, match_all=match_all),
        ranked=True,
    )


async def _parse_vote_body(
    request: Request, *, require_hash: bool = False
) -> tuple[str, str, int, str | None] | JSONResponse:
    """Validate a vote request body shared by /api/vote and /api/vote-observation.

    Returns ``(project, name, vote, observation_hash)`` on success (observation_hash is None
    unless required), or a 400 JSONResponse.
    """
    try:
        body = await request.json()
    except Exception:
        return JSONResponse({"error": "invalid JSON body"}, status_code=400)
    if not isinstance(body, dict):
        return JSONResponse({"error": "invalid JSON body"}, status_code=400)
    project = body.get("project")
    name = body.get("name")
    vote = body.get("vote")
    if not isinstance(project, str) or not isinstance(name, str):
        return JSONResponse({"error": "project and name are required"}, status_code=400)
    observation_hash = body.get("observationHash")
    if require_hash and not isinstance(observation_hash, str):
        return JSONResponse({"error": "observationHash is required"}, status_code=400)
    if not isinstance(vote, int) or isinstance(vote, bool) or vote == 0 or abs(vote) > MAX_VOTE_MAGNITUDE:
        return JSONResponse(
            {"error": f"vote must be a nonzero integer from -{MAX_VOTE_MAGNITUDE} to {MAX_VOTE_MAGNITUDE}"},
            status_code=400,
        )
    return project, name, vote, (observation_hash if require_hash else None)


def register_visualise_routes(mcp: MCPServer, get_db: Callable[[], Storage]) -> None:
    """Register the /visualise and /api/* custom routes on the MCPServer."""

    @mcp.custom_route("/api/projects", methods=["GET"], include_in_schema=False)  # type: ignore[untyped-decorator]
    async def api_projects(request: Request) -> JSONResponse:
        return JSONResponse(get_projects(get_db()))

    @mcp.custom_route("/api/project-paths", methods=["GET"], include_in_schema=False)  # type: ignore[untyped-decorator]
    async def api_project_paths(request: Request) -> JSONResponse:
        return JSONResponse(get_project_paths(get_db()))

    @mcp.custom_route("/api/graph", methods=["GET"], include_in_schema=False)  # type: ignore[untyped-decorator]
    async def api_graph(request: Request) -> JSONResponse:
        project = request.query_params.get("project") or None
        return JSONResponse(get_all_graph_data(get_db(), project))

    @mcp.custom_route("/api/entity", methods=["GET"], include_in_schema=False)  # type: ignore[untyped-decorator]
    async def api_entity(request: Request) -> JSONResponse:
        project = request.query_params.get("project") or ""
        name = request.query_params.get("name") or ""
        try:
            observations = get_entity_observations(get_db(), project, name)
        except ValueError:
            return JSONResponse({"error": "entity not found"}, status_code=404)
        return JSONResponse({"observations": observations})

    @mcp.custom_route("/api/search", methods=["GET"], include_in_schema=False)  # type: ignore[untyped-decorator]
    async def api_search(request: Request) -> JSONResponse:
        query = request.query_params.get("q") or ""
        project = request.query_params.get("project") or None
        match_all = request.query_params.get("match_all", "").lower() in {"1", "true", "yes"}
        return JSONResponse(search_graph(get_db(), query, project, match_all=match_all))

    @mcp.custom_route("/api/activity", methods=["GET"], include_in_schema=False)  # type: ignore[untyped-decorator]
    async def api_activity(request: Request) -> JSONResponse:
        raw = request.query_params.get("since")
        try:
            since = int(raw) if raw is not None else 0
        except ValueError:
            since = 0
        return JSONResponse({"events": activity.recent(since), "seq": activity.latest_seq()})

    @mcp.custom_route("/api/idle", methods=["GET"], include_in_schema=False)  # type: ignore[untyped-decorator]
    async def api_idle(request: Request) -> JSONResponse:
        return JSONResponse({"last_activity": activity.last_activity(), "idle_seconds": activity.idle_seconds()})

    @mcp.custom_route("/api/dream", methods=["GET"], include_in_schema=False)  # type: ignore[untyped-decorator]
    async def api_dream(request: Request) -> JSONResponse:
        """Return the dream state, plus the pass's session lines from offset ``session`` when it is given."""
        state = get_dream_state()
        start = request.query_params.get("session")
        if start is not None and start.isdigit():
            state["session"] = dream.session_lines(int(start))
        return JSONResponse(state)

    @mcp.custom_route("/api/dream/trigger", methods=["POST"], include_in_schema=False)  # type: ignore[untyped-decorator]
    async def api_dream_trigger(request: Request) -> JSONResponse:
        """Trigger a manual dream pass. Body: ``{"tier": "light"|"heavy"}``."""
        if (refused := _not_json(request)) is not None:
            return refused
        try:
            body = await request.json()
        except (ValueError, TypeError):
            return JSONResponse({"started": False, "reason": "invalid JSON body"}, status_code=400)
        tier = body.get("tier") if isinstance(body, dict) else None
        if not isinstance(tier, str):
            return JSONResponse({"started": False, "reason": "tier is required"}, status_code=400)
        result = dream.trigger_dream(tier)
        return JSONResponse(result, status_code=200 if result["started"] else 409)

    def _not_json(request: Request) -> JSONResponse | None:
        """Return a 415 response when the request body is not declared as JSON."""
        if request.headers.get("content-type", "").split(";")[0].strip().lower() == "application/json":
            return None
        return JSONResponse({"started": False, "reason": "Content-Type must be application/json"}, status_code=415)

    async def _body_field(request: Request, key: str) -> object:
        """Return field ``key`` of a JSON object body, or None when it is missing or the body is invalid."""
        try:
            body = await request.json()
        except (ValueError, TypeError):
            return None
        return body.get(key) if isinstance(body, dict) else None

    @mcp.custom_route("/api/dream/claim", methods=["POST"], include_in_schema=False)  # type: ignore[untyped-decorator]
    async def api_dream_claim(request: Request) -> JSONResponse:
        """Hold the dream slot for an interactive heavy dream. Body: ``{"pid": int}``. Returns a release token."""
        if (refused := _not_json(request)) is not None:
            return refused
        pid = await _body_field(request, "pid")
        if not isinstance(pid, int) or isinstance(pid, bool) or not 0 < pid <= _MAX_PID:
            return JSONResponse({"started": False, "reason": "pid must be a process ID"}, status_code=400)
        result = dream.claim_for_session(pid)
        return JSONResponse(result, status_code=200 if result["started"] else 409)

    @mcp.custom_route("/api/dream/release", methods=["POST"], include_in_schema=False)  # type: ignore[untyped-decorator]
    async def api_dream_release(request: Request) -> JSONResponse:
        """Free the dream slot an interactive heavy dream holds. Body: ``{"token": str}`` from the claim."""
        if (refused := _not_json(request)) is not None:
            return refused
        token = await _body_field(request, "token")
        if not isinstance(token, str):
            return JSONResponse({"reason": "token is required"}, status_code=400)
        dream.release_session(token)
        return JSONResponse({})

    @mcp.custom_route("/api/usage-trend", methods=["GET"], include_in_schema=False)  # type: ignore[untyped-decorator]
    async def api_usage_trend(request: Request) -> JSONResponse:
        bucket = request.query_params.get("bucket", "day")
        since = request.query_params.get("since")
        buckets = usage_over_time(get_db(), bucket, since)
        return JSONResponse({"bucket": bucket, "since": since, "series": [asdict(b) for b in buckets]})

    @mcp.custom_route("/api/eval", methods=["GET"], include_in_schema=False)  # type: ignore[untyped-decorator]
    async def api_eval(request: Request) -> JSONResponse:
        k = int(request.query_params.get("k", 10))
        since = request.query_params.get("since")
        try:
            report = await evaluate_cached_async(get_db(), k=k, since=since)
        except Exception:
            return JSONResponse({"error": "eval failed"}, status_code=500)
        return JSONResponse(asdict(report))

    @mcp.custom_route("/api/vote", methods=["POST"], include_in_schema=False)  # type: ignore[untyped-decorator]
    async def api_vote(request: Request) -> JSONResponse:
        parsed = await _parse_vote_body(request)
        if isinstance(parsed, JSONResponse):
            return parsed
        project, name, vote, _ = parsed
        try:
            new_score = get_db().entities.vote(project, name, vote)
        except ValueError:
            return JSONResponse({"error": "entity not found"}, status_code=404)
        result = {"name": name, "project": project, "vote_score": new_score}
        activity.record_tool("vote", {"project": project, "name": name, "vote": vote}, result)
        return JSONResponse(result)

    @mcp.custom_route("/api/vote-observation", methods=["POST"], include_in_schema=False)  # type: ignore[untyped-decorator]
    async def api_vote_observation(request: Request) -> JSONResponse:
        parsed = await _parse_vote_body(request, require_hash=True)
        if isinstance(parsed, JSONResponse):
            return parsed
        project, name, vote, observation_hash = parsed
        try:
            new_score = get_db().observations.vote(project, name, vote, content_hash=observation_hash or "")
        except ValueError:
            return JSONResponse({"error": "observation not found"}, status_code=404)
        result = {
            "name": name,
            "project": project,
            "observationHash": observation_hash,
            "vote_score": new_score,
        }
        activity.record_tool(
            "vote",
            {
                "project": project,
                "name": name,
                "observationHash": observation_hash,
                "vote": vote,
            },
            result,
        )
        return JSONResponse(result)

    @mcp.custom_route("/api/merge-observation", methods=["POST"], include_in_schema=False)  # type: ignore[untyped-decorator]
    async def api_merge_observation(request: Request) -> JSONResponse:
        try:
            body = await request.json()
        except Exception:
            return JSONResponse({"error": "invalid JSON body"}, status_code=400)
        if not isinstance(body, dict):
            return JSONResponse({"error": "invalid JSON body"}, status_code=400)
        project = body.get("project")
        name = body.get("name")
        if not isinstance(project, str) or not isinstance(name, str):
            return JSONResponse({"error": "project and name are required"}, status_code=400)
        source_hash = body.get("sourceHash")
        target_hash = body.get("targetHash")
        if not isinstance(source_hash, str) or not isinstance(target_hash, str):
            return JSONResponse({"error": "sourceHash and targetHash are required"}, status_code=400)
        try:
            result = get_db().observations.merge(project, name, source_hash, target_hash)
        except ValueError:
            return JSONResponse({"error": "observation not found"}, status_code=404)
        activity.record_tool(
            "merge_observations",
            {
                "project": project,
                "entityName": name,
                "sourceHash": source_hash,
                "targetHash": target_hash,
            },
            result,
        )
        return JSONResponse({"name": name, "project": project, "merged": result["merged"]})

    @mcp.custom_route("/visualise", methods=["GET"], include_in_schema=False)  # type: ignore[untyped-decorator]
    async def visualise_page(request: Request) -> HTMLResponse:
        return HTMLResponse(_VISUALISE_HTML)

    @mcp.custom_route("/visualise/app.js", methods=["GET"], include_in_schema=False)  # type: ignore[untyped-decorator]
    async def visualise_app(request: Request) -> Response:
        return Response(_VISUALISE_APP_JS, media_type="text/javascript")

    @mcp.custom_route("/visualise/app.css", methods=["GET"], include_in_schema=False)  # type: ignore[untyped-decorator]
    async def visualise_styles(request: Request) -> Response:
        return Response(_VISUALISE_APP_CSS, media_type="text/css")
