"""Tests for the graph visualisation data functions and routes."""

from __future__ import annotations

import json
from types import SimpleNamespace
from typing import TYPE_CHECKING

import httpx
from mcp.server.mcpserver import MCPServer
import pytest

from mcp_memory import (
    activity,
    dream,
    dream_status,
    eval as eval_module,
)
from mcp_memory.models import MAX_VOTE_MAGNITUDE, VALID_STATUSES, Relation
from mcp_memory.server import build_http_app
from mcp_memory.storage.pure.rows import hash_observation
from mcp_memory.visualise import (
    get_all_graph_data,
    get_entity_observations,
    get_project_paths,
    get_projects,
    register_visualise_routes,
    search_graph,
)

if TYPE_CHECKING:
    from mcp_memory.storage import Storage

INVALID_VOTE_ERROR = {"error": f"vote must be a nonzero integer from -{MAX_VOTE_MAGNITUDE} to {MAX_VOTE_MAGNITUDE}"}


@pytest.fixture(autouse=True)
def _clear_activity() -> None:
    """Reset the process-global activity, dream and eval-cache state."""
    activity.clear()
    dream_status.clear()
    eval_module.clear_cache()


@pytest.fixture
def client(store: Storage) -> httpx.AsyncClient:
    """Create an async test client with visualise routes registered."""
    mcp = MCPServer("test")
    register_visualise_routes(mcp, lambda: store)
    transport = httpx.ASGITransport(app=build_http_app(mcp))
    return httpx.AsyncClient(transport=transport, base_url="http://test")


class TestGetProjects:
    def test_empty_database(self, store: Storage) -> None:
        assert get_projects(store) == []

    def test_returns_project_names(self, store: Storage) -> None:
        store.entities.create("alpha", [{"name": "e1", "entityType": "pattern", "observations": ["o"]}])
        store.entities.create("beta", [{"name": "e2", "entityType": "pattern", "observations": ["o"]}])
        assert get_projects(store) == ["alpha", "beta"]


class TestGetAllGraphData:
    def test_empty_project(self, store: Storage) -> None:
        result = get_all_graph_data(store, "empty")
        assert result == {"entities": [], "relations": []}

    def test_returns_entities(self, store: Storage) -> None:
        store.entities.create(
            "proj",
            [
                {
                    "name": "e1",
                    "entityType": "task",
                    "observations": ["obs1", "obs2"],
                    "status": "planned",
                }
            ],
        )
        store.entities.vote("proj", "e1", 1)
        result = get_all_graph_data(store, "proj")
        assert len(result["entities"]) == 1
        entity = result["entities"][0]
        assert entity["name"] == "e1"
        assert entity["entity_type"] == "task"
        assert "observations" not in entity
        assert entity["status"] == "planned"
        assert entity["vote_score"] == 1

    def test_returns_relations(self, store: Storage) -> None:
        store.entities.create(
            "proj",
            [
                {"name": "e1", "entityType": "pattern", "observations": ["o"]},
                {"name": "e2", "entityType": "pattern", "observations": ["o"]},
            ],
        )
        store.relations.create("proj", [Relation(source="e1", target="e2", relation_type="related-to")])
        result = get_all_graph_data(store, "proj")
        assert len(result["relations"]) == 1
        assert result["relations"][0] == {
            "source": "e1",
            "target": "e2",
            "relation_type": "relates-to",
            "project": "proj",
        }

    def test_all_projects_tag_same_named_relations_with_their_project(self, store: Storage) -> None:
        for project in ("p1", "p2"):
            store.entities.create(
                project,
                [
                    {"name": "a", "entityType": "pattern", "observations": ["o"]},
                    {"name": "b", "entityType": "pattern", "observations": ["o"]},
                ],
            )
            store.relations.create(project, [Relation(source="a", target="b", relation_type="related-to")])
        result = get_all_graph_data(store)
        assert sorted(r["project"] for r in result["relations"]) == ["p1", "p2"]

    def test_project_isolation(self, store: Storage) -> None:
        store.entities.create("p1", [{"name": "e1", "entityType": "pattern", "observations": ["o"]}])
        store.entities.create("p2", [{"name": "e2", "entityType": "pattern", "observations": ["o"]}])
        result = get_all_graph_data(store, "p1")
        assert len(result["entities"]) == 1
        assert result["entities"][0]["name"] == "e1"

    def test_all_projects(self, store: Storage) -> None:
        store.entities.create("p1", [{"name": "e1", "entityType": "pattern", "observations": ["o"]}])
        store.entities.create("p2", [{"name": "e2", "entityType": "pattern", "observations": ["o"]}])
        result = get_all_graph_data(store)
        assert len(result["entities"]) == 2

    def test_observation_votes_align_with_ordered_observations(self, store: Storage) -> None:
        store.entities.create("proj", [{"name": "e1", "entityType": "task", "observations": ["a", "b", "c"]}])
        store.observations.vote("proj", "e1", 1, content="c")
        observations = get_entity_observations(store, "proj", "e1")
        assert [(o["content"], o["vote_score"]) for o in observations] == [
            ("c", 1),
            ("a", 0),
            ("b", 0),
        ]

    def test_observations_include_provenance(self, store: Storage) -> None:
        store.entities.create("proj", [{"name": "e1", "entityType": "task", "observations": ["a"]}])
        store.observations.add("proj", "e1", ["b"], provenance="user")
        provenance = {o["content"]: o["provenance"] for o in get_entity_observations(store, "proj", "e1")}
        assert provenance == {"a": None, "b": "user"}


class TestVisualisePage:
    @pytest.mark.anyio
    async def test_returns_html(self, client: httpx.AsyncClient) -> None:
        resp = await client.get("/visualise")
        assert resp.status_code == 200
        assert "text/html" in resp.headers["content-type"]
        assert "mcp-memory graph" in resp.text

    @pytest.mark.anyio
    async def test_gzips_the_page(self, client: httpx.AsyncClient) -> None:
        resp = await client.get("/visualise", headers={"Accept-Encoding": "gzip"})
        assert resp.headers["content-encoding"] == "gzip"

    @pytest.mark.anyio
    async def test_serves_the_ui_logic_module(self, client: httpx.AsyncClient) -> None:
        page = await client.get("/visualise")
        resp = await client.get("/visualise/lib.js")
        assert resp.status_code == 200
        assert "javascript" in resp.headers["content-type"]
        assert "shouldRefetchGraph" in resp.text
        assert '<script src="/visualise/lib.js"></script>' in page.text

    @pytest.mark.anyio
    async def test_reloads_the_graph_only_on_writes(self, client: httpx.AsyncClient) -> None:
        resp = await client.get("/visualise")
        assert "setInterval(fetchGraph" not in resp.text
        assert "JSON.stringify(currentData)" not in resp.text
        assert "VisLib.shouldRefetchGraph(" in resp.text

    @pytest.mark.anyio
    async def test_supports_keyboard_focus_and_narrow_screens(self, client: httpx.AsyncClient) -> None:
        resp = await client.get("/visualise")
        assert ":focus-visible" in resp.text
        assert "@media (max-width: 767px)" in resp.text
        assert "VisLib.moveSelection(" in resp.text
        assert 'e.key === "/"' in resp.text

    @pytest.mark.anyio
    async def test_offers_a_vote_size_up_to_the_max_magnitude(self, client: httpx.AsyncClient) -> None:
        resp = await client.get("/visualise")
        assert f"const MAX_VOTE_MAGNITUDE = {MAX_VOTE_MAGNITUDE};" in resp.text
        assert 'id="vote-size"' in resp.text

    @pytest.mark.anyio
    async def test_lists_every_entity_status(self, client: httpx.AsyncClient) -> None:
        resp = await client.get("/visualise")
        assert f"const STATUSES = {json.dumps(VALID_STATUSES)};" in resp.text

    @pytest.mark.anyio
    async def test_includes_the_dream_card(self, client: httpx.AsyncClient) -> None:
        resp = await client.get("/visualise")
        assert 'id="dream"' in resp.text
        assert "fetchDream" in resp.text
        assert "/api/dream" in resp.text

    @pytest.mark.anyio
    async def test_includes_manual_trigger_buttons(self, client: httpx.AsyncClient) -> None:
        resp = await client.get("/visualise")
        assert 'id="dream-run-light"' in resp.text
        assert 'id="dream-run-heavy"' in resp.text
        assert "triggerDream" in resp.text
        assert "/api/dream/trigger" in resp.text

    @pytest.mark.anyio
    async def test_dream_buttons_include_enable_tooltips(self, client: httpx.AsyncClient) -> None:
        resp = await client.get("/visualise")
        assert "dream_enabled = true" in resp.text
        assert "dream_heavy_enabled = true" in resp.text
        assert "lightButton.disabled = !lightEnabled" in resp.text
        assert "heavyButton.disabled = !heavyEnabled" in resp.text

    @pytest.mark.anyio
    async def test_ignores_stale_observation_responses(self, client: httpx.AsyncClient) -> None:
        resp = await client.get("/visualise")
        assert "if (d.obsVersion !== version) return;" in resp.text
        assert resp.text.count("touchObservations(d)") == 3
        assert resp.text.count("const d = panelDatum, { project, name } = d;") == 2
        assert "if (panelDatum === d) renderObservations(d);" in resp.text

    @pytest.mark.anyio
    async def test_keys_nodes_and_links_by_project_and_name(self, client: httpx.AsyncClient) -> None:
        resp = await client.get("/visualise")
        assert "const incoming = data.entities.map(e => ({ ...e, id: nodeKey(e.project, e.name) }));" in resp.text
        assert "source: nodeKey(r.project, r.source), target: nodeKey(r.project, r.target)" in resp.text
        assert "searchRankByName = new Map(hits.map(h => [nodeKey(h.project, h.name), h.rank]));" in resp.text
        assert "nodes.find(n => n.id === nodeKey(row.dataset.project, row.dataset.name))" in resp.text
        assert "if (d.name !== name) return false;" in resp.text

    @pytest.mark.anyio
    async def test_reveals_node_labels_gradually_with_zoom(self, client: httpx.AsyncClient) -> None:
        resp = await client.get("/visualise")
        assert "labelledNodes" in resp.text
        assert "PROJECT_LABELS_MAX" in resp.text
        assert "heldLabels.has(d.id)" in resp.text

    @pytest.mark.anyio
    async def test_zoom_out_limit_follows_the_graph_extent(self, client: httpx.AsyncClient) -> None:
        resp = await client.get("/visualise")
        assert "updateZoomExtent" in resp.text
        assert "scaleExtent([zoomMin, ZOOM_MAX])" in resp.text

    @pytest.mark.anyio
    async def test_zoom_out_is_unrestricted_while_the_layout_settles(self, client: httpx.AsyncClient) -> None:
        resp = await client.get("/visualise")
        assert "simulation.alpha() > simulation.alphaMin()) zoomMin = ZOOM_FLOOR" in resp.text

    @pytest.mark.anyio
    async def test_pulls_every_link_with_equal_strength_and_gravity_keeps_components_near(
        self, client: httpx.AsyncClient
    ) -> None:
        resp = await client.get("/visualise")
        assert ".strength(LINK_STRENGTH)" in resp.text
        assert 'force("x", d3.forceX(width() / 2).strength(GRAVITY))' in resp.text

    @pytest.mark.anyio
    async def test_draws_links_in_a_visible_colour(self, client: httpx.AsyncClient) -> None:
        resp = await client.get("/visualise")
        assert '.attr("stroke", LINK_COLOUR).attr("stroke-opacity", LINK_OPACITY)' in resp.text
        assert ".link { stroke-width: var(--link-px, 1px); }" in resp.text
        assert 'svg.style("--link-px", `${linkPx()}px`)' in resp.text

    @pytest.mark.anyio
    async def test_keeps_unconnected_components_apart(self, client: httpx.AsyncClient) -> None:
        resp = await client.get("/visualise")
        assert 'force("collision", forceCollideApart(COMPONENT_GAP)' in resp.text
        assert ".components(nodes, links)" in resp.text

    @pytest.mark.anyio
    async def test_fits_the_view_when_the_project_changes_until_the_user_takes_over(
        self, client: httpx.AsyncClient
    ) -> None:
        resp = await client.get("/visualise")
        assert "shownProject = project;\n  refitView = true;" in resp.text
        assert "if (refitView) { refitView = false; fitView(nodes, FIT_MS); }" in resp.text
        assert "{ lastUserInteract = Date.now(); refitView = false; }" in resp.text
        assert "function dragStart(e) {\n  refitView = false; svg.interrupt();" in resp.text

    @pytest.mark.anyio
    async def test_draws_large_graphs_on_a_canvas(self, client: httpx.AsyncClient) -> None:
        resp = await client.get("/visualise")
        assert '<canvas id="graph-canvas"' in resp.text
        assert "useCanvas = nodes.length > LARGE_GRAPH_NODES" in resp.text

    @pytest.mark.anyio
    async def test_hit_tests_nodes_so_dragging_and_clicking_work_on_the_canvas(self, client: httpx.AsyncClient) -> None:
        resp = await client.get("/visualise")
        assert ".subject(e => nodeAt(e.x, e.y))" in resp.text
        assert "d3.pointer(e.changedTouches ? e.changedTouches[0] : e, g.node())" in resp.text
        assert 'svg.on("click.canvas"' in resp.text

    @pytest.mark.anyio
    async def test_settles_large_graphs_after_a_drag_with_time_sliced_ticks(self, client: httpx.AsyncClient) -> None:
        resp = await client.get("/visualise")
        assert "if (!tickLoop) simulation.restart()" in resp.text
        assert "start - tickAt >= tickCost / DRAG_TICK_SHARE" in resp.text

    @pytest.mark.anyio
    async def test_heats_the_layout_only_once_a_held_node_moves(self, client: httpx.AsyncClient) -> None:
        resp = await client.get("/visualise")
        drag_start = resp.text.split("function dragStart(e) {", 1)[1].split("\n}", 1)[0]
        assert "alphaTarget" not in drag_start
        assert "function dragged(e) {\n  if (!dragHeated) heatDrag();" in resp.text

    @pytest.mark.anyio
    async def test_project_change_cancels_the_drag_animation_loop(self, client: httpx.AsyncClient) -> None:
        resp = await client.get("/visualise")
        assert "stopTickLoop(); canvasPulses = [];" in resp.text
        assert "cancelAnimationFrame(tickFrameId)" in resp.text

    @pytest.mark.anyio
    async def test_pulses_activity_on_the_canvas_for_large_graphs(self, client: httpx.AsyncClient) -> None:
        resp = await client.get("/visualise")
        assert "canvasPulses.push" in resp.text
        assert "drawCanvasPulses" in resp.text

    @pytest.mark.anyio
    async def test_rebuilds_links_whenever_the_simulation_restarts(self, client: httpx.AsyncClient) -> None:
        resp = await client.get("/visualise")
        assert "if (topologyChanged || !simulation) links = newLinks;" in resp.text

    @pytest.mark.anyio
    async def test_flags_demoted_nodes(self, client: httpx.AsyncClient) -> None:
        resp = await client.get("/visualise")
        assert "applyDemotedRings" in resp.text
        assert "demoted (downvoted)" in resp.text

    @pytest.mark.anyio
    async def test_usage_trend_and_eval_collapsed_by_default(self, client: httpx.AsyncClient) -> None:
        resp = await client.get("/visualise")
        assert '<div id="usage-trend" class="collapsed">' in resp.text
        assert '<div id="eval" class="collapsed">' in resp.text

    @pytest.mark.anyio
    async def test_dream_collapsed_by_default(self, client: httpx.AsyncClient) -> None:
        resp = await client.get("/visualise")
        assert '<div id="dream" class="collapsed">' in resp.text

    @pytest.mark.anyio
    async def test_includes_observation_merge_ui(self, client: httpx.AsyncClient) -> None:
        resp = await client.get("/visualise")
        assert "castObservationMerge" in resp.text
        assert "/api/merge-observation" in resp.text
        assert "mergeSource" in resp.text

    @pytest.mark.anyio
    async def test_dream_card_renders_both_tiers_and_merge_ops(self, client: httpx.AsyncClient) -> None:
        resp = await client.get("/visualise")
        assert "tierLine" in resp.text  # per-tier status line helper
        assert "d.tiers" in resp.text  # renderDream reads the per-tier configs
        assert '"merge": { label: "merged"' in resp.text  # merge vs demote glyph branch

    @pytest.mark.anyio
    async def test_renders_explicit_off_labels_for_dream(self, client: httpx.AsyncClient) -> None:
        resp = await client.get("/visualise")
        assert '"dream \u00b7 on"' in resp.text
        assert '"dream \u00b7 off"' in resp.text


class TestApiProjects:
    @pytest.mark.anyio
    async def test_returns_projects(self, client: httpx.AsyncClient, store: Storage) -> None:
        store.entities.create("alpha", [{"name": "e1", "entityType": "pattern", "observations": ["o"]}])
        resp = await client.get("/api/projects")
        assert resp.status_code == 200
        assert "alpha" in resp.json()


class TestApiGraph:
    @pytest.mark.anyio
    async def test_no_project_returns_all(self, client: httpx.AsyncClient, store: Storage) -> None:
        store.entities.create("p1", [{"name": "e1", "entityType": "pattern", "observations": ["o"]}])
        store.entities.create("p2", [{"name": "e2", "entityType": "pattern", "observations": ["o"]}])
        resp = await client.get("/api/graph")
        assert resp.status_code == 200
        assert len(resp.json()["entities"]) == 2

    @pytest.mark.anyio
    async def test_returns_graph_data(self, client: httpx.AsyncClient, store: Storage) -> None:
        store.entities.create("proj", [{"name": "e1", "entityType": "pattern", "observations": ["o"]}])
        resp = await client.get("/api/graph", params={"project": "proj"})
        assert resp.status_code == 200
        data = resp.json()
        assert len(data["entities"]) == 1
        assert data["entities"][0]["name"] == "e1"

    def test_entities_carry_their_project(self, store: Storage) -> None:
        store.entities.create("proj", [{"name": "e1", "entityType": "pattern", "observations": ["o"]}])
        result = get_all_graph_data(store, "proj")
        assert result["entities"][0]["project"] == "proj"


class TestApiEntity:
    @pytest.mark.anyio
    async def test_returns_observations(self, client: httpx.AsyncClient, store: Storage) -> None:
        store.entities.create("proj", [{"name": "e1", "entityType": "task", "observations": ["obs1", "obs2"]}])
        resp = await client.get("/api/entity", params={"project": "proj", "name": "e1"})
        assert resp.status_code == 200
        observations = resp.json()["observations"]
        assert [o["content"] for o in observations] == ["obs1", "obs2"]
        assert all("content_hash" in o and "vote_score" in o for o in observations)

    @pytest.mark.anyio
    async def test_unknown_entity_returns_404(self, client: httpx.AsyncClient) -> None:
        resp = await client.get("/api/entity", params={"project": "proj", "name": "ghost"})
        assert resp.status_code == 404


class TestApiActivity:
    @pytest.mark.anyio
    async def test_empty_when_nothing_recorded(self, client: httpx.AsyncClient) -> None:
        resp = await client.get("/api/activity")
        assert resp.status_code == 200
        assert resp.json() == {"events": [], "seq": 0}

    @pytest.mark.anyio
    async def test_returns_recorded_event(self, client: httpx.AsyncClient) -> None:
        activity.record_tool(
            "create_entities",
            {"project": "p", "entities": [{"name": "e1"}]},
            {"message": "ok"},
        )
        resp = await client.get("/api/activity")
        data = resp.json()
        assert data["seq"] == 1
        assert len(data["events"]) == 1
        assert data["events"][0]["entities"] == ["e1"]
        assert data["events"][0]["kind"] == "create"

    @pytest.mark.anyio
    async def test_since_filters_seen_events(self, client: httpx.AsyncClient) -> None:
        activity.record_tool("list_metadata", {}, {"projects": []})
        activity.record_tool("list_metadata", {}, {"projects": []})
        resp = await client.get("/api/activity", params={"since": 1})
        data = resp.json()
        assert [e["id"] for e in data["events"]] == [2]
        assert data["seq"] == 2

    @pytest.mark.anyio
    async def test_invalid_since_is_treated_as_zero(self, client: httpx.AsyncClient) -> None:
        activity.record_tool("list_metadata", {}, {"projects": []})
        resp = await client.get("/api/activity", params={"since": "abc"})
        assert len(resp.json()["events"]) == 1


class TestApiIdle:
    @pytest.mark.anyio
    async def test_reports_last_activity_and_idle_seconds(
        self, client: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(activity, "time", SimpleNamespace(time=lambda: 1000.0))
        activity.record_tool("list_metadata", {}, {"projects": []})
        monkeypatch.setattr(activity, "time", SimpleNamespace(time=lambda: 1030.0))
        resp = await client.get("/api/idle")
        assert resp.status_code == 200
        assert resp.json() == {"last_activity": 1000.0, "idle_seconds": 30.0}

    @pytest.mark.anyio
    async def test_polling_idle_does_not_reset_the_timer(
        self, client: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(activity, "time", SimpleNamespace(time=lambda: 1000.0))
        activity.record_tool("list_metadata", {}, {"projects": []})
        monkeypatch.setattr(activity, "time", SimpleNamespace(time=lambda: 1050.0))
        await client.get("/api/idle")
        await client.get("/api/idle")
        assert activity.last_activity() == 1000.0
        assert (await client.get("/api/activity")).json()["seq"] == 1


class TestApiDream:
    @pytest.mark.anyio
    async def test_absent_status_reports_unavailable_with_live_idle(
        self, client: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(activity, "time", SimpleNamespace(time=lambda: 1000.0))
        activity.record_tool("list_metadata", {}, {"projects": []})
        monkeypatch.setattr(activity, "time", SimpleNamespace(time=lambda: 1042.0))
        resp = await client.get("/api/dream")
        assert resp.status_code == 200
        data = resp.json()
        assert data["available"] is False
        assert data["tiers"] == {}
        assert data["last_pass"] is None
        assert data["running"] is None
        assert data["idle_seconds"] == 42.0
        assert data["last_activity"] == 1000.0

    @pytest.mark.anyio
    async def test_reports_both_tiers_and_last_pass(self, client: httpx.AsyncClient) -> None:
        dream_status.record_startup(
            tier="light",
            enabled=True,
            idle_threshold_seconds=1800.0,
            poll_seconds=300.0,
        )
        dream_status.record_startup(
            tier="heavy",
            enabled=True,
            idle_threshold_seconds=5400.0,
            poll_seconds=900.0,
        )
        dream_status.record_pass("[scratch/task/old] - merged into task/new", ok=True, tier="heavy")
        resp = await client.get("/api/dream")
        data = resp.json()
        assert data["available"] is True
        assert data["tiers"]["light"]["idle_threshold_seconds"] == 1800.0
        assert data["tiers"]["heavy"]["idle_threshold_seconds"] == 5400.0
        assert data["last_pass"]["tier"] == "heavy"
        assert data["last_pass"]["operations"] == [
            {
                "project": "scratch",
                "name": "task/old",
                "reason": "merged into task/new",
                "action": "merge",
            }
        ]

    @pytest.mark.anyio
    async def test_carries_observation_ops_with_action_and_hash(self, client: httpx.AsyncClient) -> None:
        dream_status.record_pass(
            "[scratch/task/a#a1b2c3d4] - observation demoted: stale\n"
            "[scratch/task/a#deadbeef] - merged observation into #cafe1234: duplicate",
            ok=True,
            tier="heavy",
        )
        data = (await client.get("/api/dream")).json()
        operations = data["last_pass"]["operations"]
        assert operations[0]["action"] == "obs-demote"
        assert operations[0]["hash"] == "a1b2c3d4"
        assert operations[1]["action"] == "obs-merge"
        assert operations[1]["hash"] == "deadbeef"

    @pytest.mark.anyio
    async def test_reports_the_running_tier(self, client: httpx.AsyncClient) -> None:
        dream_status.record_pass_start("heavy")
        data = (await client.get("/api/dream")).json()
        assert data["available"] is True
        assert data["running"] == "heavy"

    @pytest.mark.anyio
    async def test_polling_dream_does_not_record_activity(self, client: httpx.AsyncClient) -> None:
        await client.get("/api/dream")
        assert (await client.get("/api/activity")).json() == {"events": [], "seq": 0}


class TestApiDreamTrigger:
    @pytest.mark.anyio
    async def test_started_returns_200(self, client: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr(dream, "trigger_dream", lambda _tier: {"started": True})
        resp = await client.post("/api/dream/trigger", json={"tier": "heavy"})
        assert resp.status_code == 200
        assert resp.json() == {"started": True}

    @pytest.mark.anyio
    async def test_rejected_returns_409(self, client: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr(dream, "trigger_dream", lambda _tier: {"started": False, "reason": "already running"})
        resp = await client.post("/api/dream/trigger", json={"tier": "light"})
        assert resp.status_code == 409
        assert resp.json()["reason"] == "already running"

    @pytest.mark.anyio
    async def test_missing_tier_returns_400(self, client: httpx.AsyncClient) -> None:
        resp = await client.post("/api/dream/trigger", json={})
        assert resp.status_code == 400
        assert resp.json()["started"] is False


class TestApiUsageTrend:
    @pytest.mark.anyio
    async def test_returns_series_shape(self, client: httpx.AsyncClient, store: Storage) -> None:
        store.telemetry.record_tool_call("search_nodes", 100, 1000, {})
        store.telemetry.record_tool_call("read_graph", 50, 500, {})
        resp = await client.get("/api/usage-trend")
        assert resp.status_code == 200
        data = resp.json()
        assert data["bucket"] == "day"
        assert data["since"] is None
        tools = {row["tool"] for row in data["series"]}
        assert tools == {"read_graph", "search_nodes"}
        search = next(row for row in data["series"] if row["tool"] == "search_nodes")
        assert set(search) == {
            "bucket",
            "tool",
            "call_count",
            "total_input_bytes",
            "total_output_bytes",
        }
        assert search["call_count"] == 1
        assert search["total_input_bytes"] == 100
        assert search["total_output_bytes"] == 1000

    @pytest.mark.anyio
    async def test_bucket_and_since_params_honoured(self, client: httpx.AsyncClient, store: Storage) -> None:
        store.telemetry.record_tool_call("search_nodes", 10, 20, {})
        store.telemetry.record_tool_call("read_graph", 30, 40, {})
        with store.connection.transaction():
            store.connection.write(
                "UPDATE tool_calls SET called_at = datetime('now', '-100 days') WHERE tool = 'read_graph'"
            )
        resp = await client.get("/api/usage-trend", params={"bucket": "hour", "since": "30d"})
        data = resp.json()
        assert data["bucket"] == "hour"
        assert data["since"] == "30d"
        assert [row["tool"] for row in data["series"]] == ["search_nodes"]
        assert "T" in data["series"][0]["bucket"]

    @pytest.mark.anyio
    async def test_empty_database_returns_empty_series(self, client: httpx.AsyncClient) -> None:
        resp = await client.get("/api/usage-trend")
        assert resp.status_code == 200
        assert resp.json()["series"] == []

    @pytest.mark.anyio
    async def test_records_no_activity(self, client: httpx.AsyncClient, store: Storage) -> None:
        store.telemetry.record_tool_call("search_nodes", 100, 1000, {})
        await client.get("/api/usage-trend")
        assert (await client.get("/api/activity")).json() == {"events": [], "seq": 0}


class TestApiEval:
    @pytest.mark.anyio
    async def test_returns_all_six_fields(self, client: httpx.AsyncClient) -> None:
        resp = await client.get("/api/eval")
        assert resp.status_code == 200
        data = resp.json()
        assert set(data) == {
            "query_count",
            "mean_precision_at_k",
            "mrr",
            "mean_recall_at_k",
            "mean_ndcg_at_k",
            "mean_success_at_k",
            "k",
        }
        assert data["k"] == 10

    @pytest.mark.anyio
    async def test_k_param_honoured(self, client: httpx.AsyncClient) -> None:
        resp = await client.get("/api/eval", params={"k": 5})
        assert resp.json()["k"] == 5

    @pytest.mark.anyio
    async def test_records_no_activity(self, client: httpx.AsyncClient) -> None:
        await client.get("/api/eval")
        assert (await client.get("/api/activity")).json() == {"events": [], "seq": 0}

    @pytest.mark.anyio
    async def test_worker_error_yields_json_error_response(
        self, client: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        def failing_evaluate_readonly(*args: object, **kwargs: object) -> object:
            raise RuntimeError("boom")

        monkeypatch.setattr(eval_module, "_evaluate_readonly", failing_evaluate_readonly)
        eval_module.clear_cache()

        resp = await client.get("/api/eval")

        assert resp.status_code == 500
        assert resp.json() == {"error": "eval failed"}


class TestGetProjectPaths:
    def test_empty_when_none_registered(self, store: Storage) -> None:
        assert get_project_paths(store) == {}

    def test_groups_paths_by_project(self, store: Storage) -> None:
        store.entities.create("alpha", [{"name": "e", "entityType": "pattern", "observations": ["o"]}])
        store.projects.set_paths("alpha", ["/work/one", "/work/two"])
        assert get_project_paths(store) == {"alpha": ["/work/one", "/work/two"]}


class TestApiProjectPaths:
    @pytest.mark.anyio
    async def test_returns_mapping(self, client: httpx.AsyncClient, store: Storage) -> None:
        store.entities.create("alpha", [{"name": "e", "entityType": "pattern", "observations": ["o"]}])
        store.projects.set_paths("alpha", ["/work/one"])
        resp = await client.get("/api/project-paths")
        assert resp.status_code == 200
        assert resp.json() == {"alpha": ["/work/one"]}


class TestSearchGraph:
    def test_single_match_ranked_and_serialised(self, store: Storage) -> None:
        store.entities.create(
            "proj",
            [{"name": "e1", "entityType": "pattern", "observations": ["deployment pipeline"]}],
        )
        result = search_graph(store, "deployment", "proj")
        assert len(result["entities"]) == 1
        entity = result["entities"][0]
        assert entity == {
            "rank": 1,
            "name": "e1",
            "entity_type": "pattern",
            "project": "proj",
            "status": None,
            "created_at": entity["created_at"],
            "updated_at": entity["updated_at"],
            "vote_score": 0,
            "observations": [
                {
                    "content": "deployment pipeline",
                    "content_hash": hash_observation("deployment pipeline"),
                    "vote_score": 0,
                    "created_at": entity["observations"][0]["created_at"],
                    "provenance": None,
                }
            ],
        }

    def test_empty_query_returns_empty(self, store: Storage) -> None:
        store.entities.create("proj", [{"name": "e1", "entityType": "pattern", "observations": ["o"]}])
        assert search_graph(store, "", "proj") == {"entities": [], "relations": []}

    def test_whitespace_query_returns_empty(self, store: Storage) -> None:
        store.entities.create("proj", [{"name": "e1", "entityType": "pattern", "observations": ["o"]}])
        assert search_graph(store, "   ", "proj") == {"entities": [], "relations": []}

    def test_no_matches_returns_empty(self, store: Storage) -> None:
        store.entities.create("proj", [{"name": "e1", "entityType": "pattern", "observations": ["alpha"]}])
        assert search_graph(store, "zzzznomatch", "proj")["entities"] == []

    def test_ranking_order_matches_search_nodes(self, store: Storage) -> None:
        store.entities.create(
            "proj",
            [
                {"name": "a", "entityType": "pattern", "observations": ["search search search"]},
                {"name": "b", "entityType": "pattern", "observations": ["search term here"]},
                {
                    "name": "c",
                    "entityType": "pattern",
                    "observations": ["search one two three four"],
                },
            ],
        )
        graph_names = [e["name"] for e in search_graph(store, "search", "proj")["entities"]]
        core = store.reads.search("proj", "search")
        core_names = [e.name for e in core["entities"]]
        assert graph_names == core_names
        assert [e["rank"] for e in search_graph(store, "search", "proj")["entities"]] == [
            1,
            2,
            3,
        ]

    def test_project_scoping(self, store: Storage) -> None:
        store.entities.create("p1", [{"name": "e1", "entityType": "pattern", "observations": ["kafka"]}])
        store.entities.create("p2", [{"name": "e2", "entityType": "pattern", "observations": ["kafka"]}])
        result = search_graph(store, "kafka", "p1")
        assert [e["name"] for e in result["entities"]] == ["e1"]
        assert result["entities"][0]["project"] == "p1"

    def test_all_projects_returns_project_per_entity(self, store: Storage) -> None:
        store.entities.create("p1", [{"name": "e1", "entityType": "pattern", "observations": ["kafka"]}])
        store.entities.create("p2", [{"name": "e2", "entityType": "pattern", "observations": ["kafka"]}])
        result = search_graph(store, "kafka")
        assert {e["project"] for e in result["entities"]} == {"p1", "p2"}

    def test_match_all_narrows(self, store: Storage) -> None:
        store.entities.create(
            "proj",
            [
                {"name": "e1", "entityType": "pattern", "observations": ["red blue"]},
                {"name": "e2", "entityType": "pattern", "observations": ["red"]},
            ],
        )
        assert len(search_graph(store, "red blue", "proj")["entities"]) == 2
        narrowed = search_graph(store, "red blue", "proj", match_all=True)
        assert [e["name"] for e in narrowed["entities"]] == ["e1"]

    def test_relations_among_results_serialised(self, store: Storage) -> None:
        store.entities.create(
            "proj",
            [
                {"name": "e1", "entityType": "pattern", "observations": ["kafka"]},
                {"name": "e2", "entityType": "pattern", "observations": ["kafka"]},
            ],
        )
        store.relations.create("proj", [Relation("e1", "e2", "relates-to")])
        relations = search_graph(store, "kafka", "proj")["relations"]
        assert {"source": "e1", "target": "e2", "relation_type": "relates-to"} in relations

    def test_scoped_limit_defaults_to_ten(self, store: Storage) -> None:
        store.entities.create(
            "proj",
            [{"name": f"e{i}", "entityType": "pattern", "observations": ["xterm"]} for i in range(12)],
        )
        assert len(search_graph(store, "xterm", "proj")["entities"]) == 10

    def test_all_projects_limit_exceeds_ten(self, store: Storage) -> None:
        store.entities.create(
            "proj",
            [{"name": f"e{i}", "entityType": "pattern", "observations": ["xterm"]} for i in range(12)],
        )
        assert len(search_graph(store, "xterm")["entities"]) == 12

    def test_explicit_limit_overrides(self, store: Storage) -> None:
        store.entities.create(
            "proj",
            [{"name": f"e{i}", "entityType": "pattern", "observations": ["xterm"]} for i in range(5)],
        )
        result = search_graph(store, "xterm", "proj", limit=2)
        assert [e["rank"] for e in result["entities"]] == [1, 2]


class TestApiSearch:
    @pytest.mark.anyio
    async def test_returns_ranked_results(self, client: httpx.AsyncClient, store: Storage) -> None:
        store.entities.create("proj", [{"name": "e1", "entityType": "pattern", "observations": ["deployment"]}])
        resp = await client.get("/api/search", params={"q": "deployment", "project": "proj"})
        assert resp.status_code == 200
        assert resp.json()["entities"][0]["rank"] == 1

    @pytest.mark.anyio
    async def test_empty_query_returns_empty(self, client: httpx.AsyncClient) -> None:
        resp = await client.get("/api/search", params={"q": ""})
        assert resp.json() == {"entities": [], "relations": []}

    @pytest.mark.anyio
    async def test_missing_query_returns_empty(self, client: httpx.AsyncClient) -> None:
        resp = await client.get("/api/search")
        assert resp.json() == {"entities": [], "relations": []}

    @pytest.mark.anyio
    async def test_match_all_true_narrows(self, client: httpx.AsyncClient, store: Storage) -> None:
        store.entities.create(
            "proj",
            [
                {"name": "e1", "entityType": "pattern", "observations": ["red blue"]},
                {"name": "e2", "entityType": "pattern", "observations": ["red"]},
            ],
        )
        resp = await client.get("/api/search", params={"q": "red blue", "project": "proj", "match_all": "true"})
        assert [e["name"] for e in resp.json()["entities"]] == ["e1"]

    @pytest.mark.anyio
    async def test_falsey_match_all_uses_or(self, client: httpx.AsyncClient, store: Storage) -> None:
        store.entities.create(
            "proj",
            [
                {"name": "e1", "entityType": "pattern", "observations": ["red blue"]},
                {"name": "e2", "entityType": "pattern", "observations": ["red"]},
            ],
        )
        resp = await client.get("/api/search", params={"q": "red blue", "project": "proj", "match_all": "nope"})
        assert len(resp.json()["entities"]) == 2

    @pytest.mark.anyio
    async def test_all_projects_carries_project(self, client: httpx.AsyncClient, store: Storage) -> None:
        store.entities.create("p1", [{"name": "e1", "entityType": "pattern", "observations": ["kafka"]}])
        store.entities.create("p2", [{"name": "e2", "entityType": "pattern", "observations": ["kafka"]}])
        resp = await client.get("/api/search", params={"q": "kafka"})
        assert {e["project"] for e in resp.json()["entities"]} == {"p1", "p2"}

    @pytest.mark.anyio
    async def test_search_records_no_activity(self, client: httpx.AsyncClient, store: Storage) -> None:
        store.entities.create("proj", [{"name": "e1", "entityType": "pattern", "observations": ["kafka"]}])
        await client.get("/api/search", params={"q": "kafka", "project": "proj"})
        resp = await client.get("/api/activity")
        assert resp.json() == {"events": [], "seq": 0}


class TestApiVote:
    @pytest.mark.anyio
    async def test_valid_vote_returns_new_score(self, client: httpx.AsyncClient, store: Storage) -> None:
        store.entities.create("proj", [{"name": "e1", "entityType": "pattern", "observations": ["o"]}])
        resp = await client.post("/api/vote", json={"project": "proj", "name": "e1", "vote": 1})
        assert resp.status_code == 200
        assert resp.json() == {"name": "e1", "project": "proj", "vote_score": 1}

        resp = await client.post("/api/vote", json={"project": "proj", "name": "e1", "vote": 1})
        assert resp.json()["vote_score"] == 2

        resp = await client.post("/api/vote", json={"project": "proj", "name": "e1", "vote": -1})
        assert resp.json()["vote_score"] == 1

    @pytest.mark.anyio
    @pytest.mark.parametrize("vote", [MAX_VOTE_MAGNITUDE, -MAX_VOTE_MAGNITUDE])
    async def test_full_magnitude_accepted(self, client: httpx.AsyncClient, store: Storage, vote: int) -> None:
        store.entities.create("proj", [{"name": "e1", "entityType": "pattern", "observations": ["o"]}])
        resp = await client.post("/api/vote", json={"project": "proj", "name": "e1", "vote": vote})
        assert resp.status_code == 200
        assert resp.json()["vote_score"] == vote

    @pytest.mark.anyio
    async def test_vote_records_activity_and_ripples(self, client: httpx.AsyncClient, store: Storage) -> None:
        store.entities.create("proj", [{"name": "e1", "entityType": "pattern", "observations": ["o"]}])
        await client.post("/api/vote", json={"project": "proj", "name": "e1", "vote": 1})
        events = (await client.get("/api/activity")).json()["events"]
        assert len(events) == 1
        assert events[0]["tool"] == "vote"
        assert events[0]["kind"] == "update"
        assert events[0]["entities"] == ["e1"]
        assert events[0]["project"] == "proj"

    @pytest.mark.anyio
    async def test_invalid_vote_value_rejected(self, client: httpx.AsyncClient, store: Storage) -> None:
        store.entities.create("proj", [{"name": "e1", "entityType": "pattern", "observations": ["o"]}])
        for bad in (MAX_VOTE_MAGNITUDE + 1, -(MAX_VOTE_MAGNITUDE + 1), 0):
            resp = await client.post("/api/vote", json={"project": "proj", "name": "e1", "vote": bad})
            assert resp.status_code == 400
            assert resp.json() == INVALID_VOTE_ERROR
        graph = (await client.get("/api/graph", params={"project": "proj"})).json()
        assert graph["entities"][0]["vote_score"] == 0
        assert (await client.get("/api/activity")).json() == {"events": [], "seq": 0}

    @pytest.mark.anyio
    async def test_boolean_vote_rejected(self, client: httpx.AsyncClient, store: Storage) -> None:
        store.entities.create("proj", [{"name": "e1", "entityType": "pattern", "observations": ["o"]}])
        resp = await client.post("/api/vote", json={"project": "proj", "name": "e1", "vote": True})
        assert resp.status_code == 400
        assert resp.json() == INVALID_VOTE_ERROR

    @pytest.mark.anyio
    async def test_unknown_entity_returns_404(self, client: httpx.AsyncClient) -> None:
        resp = await client.post("/api/vote", json={"project": "proj", "name": "ghost", "vote": 1})
        assert resp.status_code == 404
        assert resp.json() == {"error": "entity not found"}
        assert (await client.get("/api/activity")).json() == {"events": [], "seq": 0}

    @pytest.mark.anyio
    async def test_malformed_body_returns_400(self, client: httpx.AsyncClient) -> None:
        resp = await client.post("/api/vote", content=b"not json")
        assert resp.status_code == 400
        assert resp.json() == {"error": "invalid JSON body"}

    @pytest.mark.anyio
    async def test_missing_fields_returns_400(self, client: httpx.AsyncClient) -> None:
        resp = await client.post("/api/vote", json={"vote": 1})
        assert resp.status_code == 400
        assert resp.json() == {"error": "project and name are required"}


class TestApiVoteObservation:
    @pytest.mark.anyio
    async def test_valid_vote_returns_new_score(self, client: httpx.AsyncClient, store: Storage) -> None:
        store.entities.create("proj", [{"name": "e1", "entityType": "pattern", "observations": ["o"]}])
        resp = await client.post(
            "/api/vote-observation",
            json={
                "project": "proj",
                "name": "e1",
                "observationHash": hash_observation("o"),
                "vote": 1,
            },
        )
        assert resp.status_code == 200
        assert resp.json() == {
            "name": "e1",
            "project": "proj",
            "observationHash": hash_observation("o"),
            "vote_score": 1,
        }

    @pytest.mark.anyio
    async def test_vote_records_activity_and_ripples(self, client: httpx.AsyncClient, store: Storage) -> None:
        store.entities.create("proj", [{"name": "e1", "entityType": "pattern", "observations": ["o"]}])
        await client.post(
            "/api/vote-observation",
            json={
                "project": "proj",
                "name": "e1",
                "observationHash": hash_observation("o"),
                "vote": 1,
            },
        )
        events = (await client.get("/api/activity")).json()["events"]
        assert len(events) == 1
        assert events[0]["tool"] == "vote"
        assert events[0]["kind"] == "update"
        assert events[0]["entities"] == ["e1"]

    @pytest.mark.anyio
    @pytest.mark.parametrize("vote", [MAX_VOTE_MAGNITUDE, -MAX_VOTE_MAGNITUDE])
    async def test_full_magnitude_accepted(self, client: httpx.AsyncClient, store: Storage, vote: int) -> None:
        store.entities.create("proj", [{"name": "e1", "entityType": "pattern", "observations": ["o"]}])
        resp = await client.post(
            "/api/vote-observation",
            json={"project": "proj", "name": "e1", "observationHash": hash_observation("o"), "vote": vote},
        )
        assert resp.status_code == 200
        assert resp.json()["vote_score"] == vote

    @pytest.mark.anyio
    async def test_missing_observation_field_returns_400(self, client: httpx.AsyncClient, store: Storage) -> None:
        store.entities.create("proj", [{"name": "e1", "entityType": "pattern", "observations": ["o"]}])
        resp = await client.post("/api/vote-observation", json={"project": "proj", "name": "e1", "vote": 1})
        assert resp.status_code == 400
        assert resp.json() == {"error": "observationHash is required"}

    @pytest.mark.anyio
    async def test_invalid_vote_value_rejected(self, client: httpx.AsyncClient, store: Storage) -> None:
        store.entities.create("proj", [{"name": "e1", "entityType": "pattern", "observations": ["o"]}])
        resp = await client.post(
            "/api/vote-observation",
            json={
                "project": "proj",
                "name": "e1",
                "observationHash": hash_observation("o"),
                "vote": MAX_VOTE_MAGNITUDE + 1,
            },
        )
        assert resp.status_code == 400
        assert resp.json() == INVALID_VOTE_ERROR

    @pytest.mark.anyio
    async def test_unknown_observation_returns_404(self, client: httpx.AsyncClient, store: Storage) -> None:
        store.entities.create("proj", [{"name": "e1", "entityType": "pattern", "observations": ["o"]}])
        resp = await client.post(
            "/api/vote-observation",
            json={"project": "proj", "name": "e1", "observationHash": "deadbeef", "vote": 1},
        )
        assert resp.status_code == 404
        assert resp.json() == {"error": "observation not found"}


class TestApiMergeObservation:
    @pytest.mark.anyio
    async def test_valid_merge_removes_source_keeps_target(self, client: httpx.AsyncClient, store: Storage) -> None:
        store.entities.create("proj", [{"name": "e1", "entityType": "pattern", "observations": ["src", "dst"]}])
        resp = await client.post(
            "/api/merge-observation",
            json={
                "project": "proj",
                "name": "e1",
                "sourceHash": hash_observation("src"),
                "targetHash": hash_observation("dst"),
            },
        )
        assert resp.status_code == 200
        assert resp.json() == {"name": "e1", "project": "proj", "merged": 1}

        hashes = {o["content_hash"] for o in get_entity_observations(store, "proj", "e1")}
        assert hash_observation("src") not in hashes
        assert hash_observation("dst") in hashes

    @pytest.mark.anyio
    async def test_merge_records_activity_as_update(self, client: httpx.AsyncClient, store: Storage) -> None:
        store.entities.create("proj", [{"name": "e1", "entityType": "pattern", "observations": ["src", "dst"]}])
        await client.post(
            "/api/merge-observation",
            json={
                "project": "proj",
                "name": "e1",
                "sourceHash": hash_observation("src"),
                "targetHash": hash_observation("dst"),
            },
        )
        events = (await client.get("/api/activity")).json()["events"]
        assert len(events) == 1
        assert events[0]["tool"] == "merge_observations"
        assert events[0]["kind"] == "update"
        assert events[0]["entities"] == ["e1"]

    @pytest.mark.anyio
    async def test_unknown_observation_returns_404(self, client: httpx.AsyncClient, store: Storage) -> None:
        store.entities.create("proj", [{"name": "e1", "entityType": "pattern", "observations": ["o"]}])
        resp = await client.post(
            "/api/merge-observation",
            json={
                "project": "proj",
                "name": "e1",
                "sourceHash": "deadbeef",
                "targetHash": hash_observation("o"),
            },
        )
        assert resp.status_code == 404
        assert resp.json() == {"error": "observation not found"}

    @pytest.mark.anyio
    async def test_missing_hash_fields_returns_400(self, client: httpx.AsyncClient, store: Storage) -> None:
        store.entities.create("proj", [{"name": "e1", "entityType": "pattern", "observations": ["o"]}])
        resp = await client.post("/api/merge-observation", json={"project": "proj", "name": "e1"})
        assert resp.status_code == 400
        assert resp.json() == {"error": "sourceHash and targetHash are required"}

    @pytest.mark.anyio
    async def test_malformed_body_returns_400(self, client: httpx.AsyncClient) -> None:
        resp = await client.post("/api/merge-observation", content=b"not json")
        assert resp.status_code == 400
        assert resp.json() == {"error": "invalid JSON body"}
