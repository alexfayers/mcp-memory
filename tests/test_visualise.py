"""Tests for the graph visualisation data functions and routes."""

from __future__ import annotations

from html.parser import HTMLParser
import json
import os
import re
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

    def test_cross_scope_relation_names_target_project(self, store: Storage) -> None:
        store.entities.create("p1", [{"name": "e1", "entityType": "project", "observations": ["o"]}])
        store.entities.create("p2", [{"name": "e2", "entityType": "project", "observations": ["o"]}])
        store.relations.create("p1", [Relation("e1", "e2", "depends-on", target_project="p2")])
        assert get_all_graph_data(store, "p2")["relations"] == [
            {"source": "e1", "target": "e2", "relation_type": "depends-on", "project": "p1", "target_project": "p2"}
        ]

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


_VOID_TAGS = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}


class _Page(HTMLParser):
    """The visualiser page split into its markup ids, script sources, scripts and styles."""

    def __init__(self, html: str) -> None:
        super().__init__()
        self.classes_by_id: dict[str, list[str]] = {}
        self.attrs_by_id: dict[str, dict[str, str | None]] = {}
        self.ancestors_by_id: dict[str, list[str]] = {}
        self.script_srcs: list[str] = []
        self.stylesheet_hrefs: list[str] = []
        self.scripts = ""
        self.styles = ""
        self._open_tag = ""
        self._open: list[tuple[str, str]] = []
        self.feed(html)

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attributes = dict(attrs)
        if element_id := attributes.get("id"):
            self.classes_by_id[element_id] = (attributes.get("class") or "").split()
            self.attrs_by_id[element_id] = attributes
            self.ancestors_by_id[element_id] = [open_id for _, open_id in self._open if open_id]
        if tag not in _VOID_TAGS:
            self._open.append((tag, attributes.get("id") or ""))
        if tag == "script" and (src := attributes.get("src")):
            self.script_srcs.append(src)
        if tag == "link" and attributes.get("rel") == "stylesheet" and (href := attributes.get("href")):
            self.stylesheet_hrefs.append(href)
        self._open_tag = tag

    def handle_endtag(self, tag: str) -> None:
        while self._open and self._open.pop()[0] != tag:
            pass

    def handle_data(self, data: str) -> None:
        if self._open_tag == "script":
            self.scripts += data
        elif self._open_tag == "style":
            self.styles += data


async def _get_page(client: httpx.AsyncClient) -> _Page:
    page = _Page((await client.get("/visualise")).text)
    page.scripts += (await client.get("/visualise/app.js")).text
    page.styles += (await client.get("/visualise/app.css")).text
    return page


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
    async def test_serves_the_app_bundle(self, client: httpx.AsyncClient) -> None:
        page = _Page((await client.get("/visualise")).text)
        resp = await client.get("/visualise/app.js")
        assert resp.status_code == 200
        assert "javascript" in resp.headers["content-type"]
        assert "/visualise/app.js" in page.script_srcs

    @pytest.mark.anyio
    async def test_loads_no_external_scripts(self, client: httpx.AsyncClient) -> None:
        resp = await client.get("/visualise")
        srcs = _Page(resp.text).script_srcs
        assert srcs
        assert [src for src in srcs if resp.url.join(src).netloc != resp.url.netloc] == []

    @pytest.mark.anyio
    async def test_styles_controls_with_pico(self, client: httpx.AsyncClient) -> None:
        page = _Page((await client.get("/visualise")).text)
        resp = await client.get("/visualise/app.css")
        assert resp.status_code == 200
        assert "text/css" in resp.headers["content-type"]
        assert "/visualise/app.css" in page.stylesheet_hrefs
        assert "--pico-primary" in resp.text

    @pytest.mark.anyio
    async def test_calls_only_registered_routes(self, client: httpx.AsyncClient, store: Storage) -> None:
        mcp = MCPServer("test")
        register_visualise_routes(mcp, lambda: store)
        routes = {getattr(route, "path", "") for route in build_http_app(mcp).routes}
        called = set(re.findall(r"/api/[a-z/-]*[a-z]", (await _get_page(client)).scripts))
        assert {"/api/graph", "/api/dream", "/api/dream/trigger", "/api/merge-observation"} <= called <= routes

    @pytest.mark.anyio
    async def test_looks_up_only_elements_in_the_markup(self, client: httpx.AsyncClient) -> None:
        page = await _get_page(client)
        looked_up = set(re.findall(r'getElementById\("([\w-]+)"\)', page.scripts))
        assert looked_up <= page.classes_by_id.keys()

    @pytest.mark.anyio
    async def test_has_the_sidebar_panel_and_cards(self, client: httpx.AsyncClient) -> None:
        page = await _get_page(client)
        assert {
            "search",
            "entity-list",
            "status",
            "feed",
            "panel",
            "p-obs",
            "vote-size",
            "dream",
            "dream-run-light",
            "dream-run-heavy",
        } <= page.classes_by_id.keys()

    @pytest.mark.anyio
    async def test_opens_on_a_search_box_with_facets(self, client: httpx.AsyncClient) -> None:
        page = await _get_page(client)
        assert "autofocus" in page.attrs_by_id["search"]
        for facet in ("project-chips", "type-chips", "status-chips", "provenance-chips"):
            assert "facets" in page.ancestors_by_id[facet]
            assert page.attrs_by_id[facet]["aria-label"]

    @pytest.mark.anyio
    async def test_shows_an_ego_graph_in_the_entity_pane(self, client: httpx.AsyncClient) -> None:
        page = await _get_page(client)
        assert {"panel", "detail"} <= set(page.ancestors_by_id["ego"])
        assert "ego-hops" in page.classes_by_id

    @pytest.mark.anyio
    async def test_moves_the_activity_feed_and_agent_cards_into_a_drawer(self, client: httpx.AsyncClient) -> None:
        page = await _get_page(client)
        toggle = page.attrs_by_id["drawer-toggle"]
        assert (toggle["aria-controls"], toggle["aria-expanded"]) == ("drawer", "false")
        assert all("drawer" in page.ancestors_by_id[part] for part in ("feed", "usage-trend", "eval", "dream"))
        assert 'e.key === "a"' in page.scripts

    @pytest.mark.anyio
    async def test_keeps_the_full_map_in_its_own_view(self, client: httpx.AsyncClient) -> None:
        page = await _get_page(client)
        assert "hidden" in page.attrs_by_id["map-view"]
        assert all("map-view" in page.ancestors_by_id[part] for part in ("map", "graph-canvas", "legend", "follow"))
        assert 'e.key === "m"' in page.scripts

    @pytest.mark.anyio
    async def test_collapses_the_usage_trend_eval_and_dream_cards_by_default(self, client: httpx.AsyncClient) -> None:
        page = await _get_page(client)
        assert all("collapsed" in page.classes_by_id[card] for card in ("usage-trend", "eval", "dream"))

    @pytest.mark.anyio
    async def test_passes_the_statuses_and_max_vote_magnitude_as_config(self, client: httpx.AsyncClient) -> None:
        resp = await client.get("/visualise")
        config = resp.text.split('<script type="application/json" id="vis-config">', 1)[1].split("</script>", 1)[0]
        assert json.loads(config) == {"statuses": list(VALID_STATUSES), "maxVoteMagnitude": MAX_VOTE_MAGNITUDE}

    @pytest.mark.anyio
    async def test_supports_keyboard_focus_and_narrow_screens(self, client: httpx.AsyncClient) -> None:
        page = await _get_page(client)
        assert ":focus-visible" in page.styles
        assert "@media (max-width: 767px)" in page.styles
        assert 'e.key === "/"' in page.scripts

    @pytest.mark.anyio
    async def test_dream_buttons_include_enable_tooltips(self, client: httpx.AsyncClient) -> None:
        app = (await client.get("/visualise/app.js")).text
        assert "dream_enabled = true" in app
        assert "dream_heavy_enabled = true" in app
        assert "lightButton.disabled = !lightEnabled" in app
        assert "heavyButton.disabled = !heavyEnabled" in app

    @pytest.mark.anyio
    async def test_ignores_stale_observation_responses(self, client: httpx.AsyncClient) -> None:
        app = (await client.get("/visualise/app.js")).text
        assert "if (d.obsVersion !== version) return;" in app
        assert app.count("touchObservations(d)") == 3
        assert app.count("const d = panelDatum, { project, name } = d;") == 2
        assert "if (panelDatum === d) renderObservations(d);" in app

    @pytest.mark.anyio
    async def test_includes_observation_merge_ui(self, client: httpx.AsyncClient) -> None:
        app = (await client.get("/visualise/app.js")).text
        assert "castObservationMerge" in app
        assert "/api/merge-observation" in app
        assert "mergeSource" in app

    @pytest.mark.anyio
    async def test_dream_card_renders_both_tiers_and_merge_ops(self, client: httpx.AsyncClient) -> None:
        app = (await client.get("/visualise/app.js")).text
        assert "tierLine" in app  # per-tier status line helper
        assert "d.tiers" in app  # renderDream reads the per-tier configs
        assert '"merge": { label: "merged"' in app  # merge vs demote glyph branch

    @pytest.mark.anyio
    async def test_renders_explicit_off_labels_for_dream(self, client: httpx.AsyncClient) -> None:
        app = (await client.get("/visualise/app.js")).text
        assert '"dream \u00b7 on"' in app
        assert '"dream \u00b7 off"' in app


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
    async def test_session_returns_the_pass_session_from_an_offset(
        self, client: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(dream, "_session_lines", ["one", "two", "three"])
        assert (await client.get("/api/dream?session=1")).json()["session"] == ["two", "three"]
        assert "session" not in (await client.get("/api/dream")).json()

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


class TestApiDreamSession:
    @pytest.mark.anyio
    async def test_claim_then_release(self, client: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr(dream, "_session_holder", None)
        monkeypatch.setattr(dream, "_dream_running", False)

        claimed = await client.post("/api/dream/claim", json={"pid": os.getpid()})
        refused = await client.post("/api/dream/claim", json={"pid": os.getpid()})
        await client.post("/api/dream/release", json={"token": "not-the-token"})
        running_after_wrong = dream._dream_running
        released = await client.post("/api/dream/release", json={"token": claimed.json()["token"]})

        assert claimed.status_code == 200
        assert claimed.json()["started"] is True
        assert (refused.status_code, refused.json()["reason"]) == (409, "already running")
        assert running_after_wrong is True
        assert released.status_code == 200
        assert dream._dream_running is False

    @pytest.mark.anyio
    @pytest.mark.parametrize("body", [{}, {"pid": 0}, {"pid": -1}, {"pid": 2**70}, {"pid": "1"}, {"pid": True}])
    async def test_an_invalid_pid_returns_400(self, client: httpx.AsyncClient, body: dict[str, object]) -> None:
        resp = await client.post("/api/dream/claim", json=body)
        assert resp.status_code == 400

    @pytest.mark.anyio
    @pytest.mark.parametrize("raw_token", ['"t\\u00f6ken"', '"\\ud800"'])
    async def test_a_non_ascii_token_keeps_the_slot(
        self, client: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch, raw_token: str
    ) -> None:
        monkeypatch.setattr(dream, "_session_holder", None)
        monkeypatch.setattr(dream, "_dream_running", False)
        await client.post("/api/dream/claim", json={"pid": os.getpid()})

        resp = await client.post(
            "/api/dream/release", content=f'{{"token": {raw_token}}}', headers={"Content-Type": "application/json"}
        )

        assert resp.status_code == 200
        assert dream._dream_running is True

    @pytest.mark.anyio
    async def test_release_without_a_token_returns_400(self, client: httpx.AsyncClient) -> None:
        resp = await client.post("/api/dream/release", json={"pid": os.getpid()})
        assert resp.status_code == 400

    @pytest.mark.anyio
    @pytest.mark.parametrize("path", ["/api/dream/claim", "/api/dream/release", "/api/dream/trigger"])
    async def test_a_non_json_body_returns_415(self, client: httpx.AsyncClient, path: str) -> None:
        resp = await client.post(path, content=b"pid=1", headers={"Content-Type": "application/x-www-form-urlencoded"})
        assert resp.status_code == 415

    @pytest.mark.anyio
    async def test_a_status_read_frees_a_dead_holder(
        self, client: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(dream, "_session_holder", None)
        monkeypatch.setattr(dream, "_dream_running", False)
        await client.post("/api/dream/claim", json={"pid": 12345})
        monkeypatch.setattr(dream, "_pid_alive", lambda pid: pid != 12345)

        await client.get("/api/dream")

        assert dream._dream_running is False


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

    def test_scoped_search_keeps_a_foreign_source(self, store: Storage) -> None:
        store.entities.create("p1", [{"name": "e1", "entityType": "project", "observations": ["o"]}])
        store.entities.create("p2", [{"name": "e2", "entityType": "project", "observations": ["kafka"]}])
        store.relations.create("p1", [Relation("e1", "e2", "depends-on", target_project="p2")])
        assert search_graph(store, "kafka", "p2")["relations"] == [
            {"source": "e1", "target": "e2", "relation_type": "depends-on", "source_project": "p1"}
        ]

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
