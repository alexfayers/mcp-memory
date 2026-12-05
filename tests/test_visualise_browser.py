"""Browser tests for the visualiser map: layout states, zoom stability, entity open, cards and filters."""

from __future__ import annotations

import math
import os
import re
import socket
import threading
import time
from typing import TYPE_CHECKING

from mcp.server.mcpserver import MCPServer
from playwright.sync_api import (
    Error as PlaywrightError,
    sync_playwright,
)
import pytest
import uvicorn

from mcp_memory.models import Relation
from mcp_memory.server import build_http_app
from mcp_memory.visualise import register_visualise_routes
from tests.test_visualise import _Page

if TYPE_CHECKING:
    from collections.abc import Iterator

    from playwright.sync_api import Browser, Page

    from mcp_memory.storage import Storage

PROJECT = "proj"
FOCUS_CLUSTER = ["a-hub", "a1", "a2"]
OTHER_CLUSTER = ["b-hub", "b1", "b2", "b3", "b4", "b5", "b6"]
SERVER_START_TIMEOUT_S = 10
CENTRE_TOLERANCE_PX = 20
_NO_CHROMIUM = "chromium not installed: run uv run playwright install chromium"
_RECORD_LAYOUT_STATES = """
window.__layoutStates = [];
new MutationObserver(records => records.forEach(r => {
  const state = r.target.getAttribute("data-layout");
  if (state) window.__layoutStates.push(state);
})).observe(document, { subtree: true, attributes: true, attributeFilter: ["data-layout"] });
"""
_NODE_CENTRES = """nodes => Object.fromEntries(nodes.map(n => {
  const box = n.getBoundingClientRect();
  return [n.__data__.name, [box.x + box.width / 2, box.y + box.height / 2]];
}))"""
_PRESS_DURING_FIT = """svg => new Promise(resolve => {
  const press = () => {
    if (!svg.__transition) { requestAnimationFrame(press); return; }
    const node = [...svg.querySelectorAll('.node')][0].getBoundingClientRect();
    const at = { clientX: node.x + node.width / 2, clientY: node.y + node.height / 2, bubbles: true, view: window };
    svg.dispatchEvent(new MouseEvent('mousedown', at));
    resolve({ fittingAfter: !!svg.__transition, state: svg.getAttribute('data-layout') });
  };
  press();
})"""
_MAP_CENTRE = "svg => { const b = svg.getBoundingClientRect(); return [b.x + b.width / 2, b.y + b.height / 2]; }"


def _restore_blocking_output() -> None:
    """Playwright leaves the shared stdout and stderr pipes non-blocking, which breaks pytest output."""
    for fd in (1, 2):
        os.set_blocking(fd, True)


@pytest.fixture(scope="module")
def browser() -> Iterator[Browser]:
    with sync_playwright() as playwright:
        try:
            chromium = playwright.chromium.launch()
            _restore_blocking_output()
        except PlaywrightError as exc:
            if "Executable doesn't exist" not in str(exc) or os.environ.get("CI") == "true":
                raise
            pytest.skip(_NO_CHROMIUM)
        yield chromium
        chromium.close()
    _restore_blocking_output()


def _seed(store: Storage) -> None:
    """Two separate star-shaped clusters, so the focus cluster is a distinct part of the map."""
    names = FOCUS_CLUSTER + OTHER_CLUSTER
    entities = [{"name": n, "entityType": "pattern", "observations": [f"{n} note"]} for n in names]
    store.entities.create(PROJECT, entities)
    clusters = (FOCUS_CLUSTER, OTHER_CLUSTER)
    store.relations.create(
        PROJECT, [Relation(source=c[0], target=n, relation_type="related-to") for c in clusters for n in c[1:]]
    )


@pytest.fixture
def base_url(store: Storage) -> Iterator[str]:
    """Serve the visualiser over a real HTTP port for the browser."""
    _seed(store)
    mcp = MCPServer("test")
    register_visualise_routes(mcp, lambda: store)
    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    port = sock.getsockname()[1]
    server = uvicorn.Server(uvicorn.Config(build_http_app(mcp), log_level="warning"))
    thread = threading.Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
    thread.start()
    deadline = time.monotonic() + SERVER_START_TIMEOUT_S
    while not server.started:
        assert time.monotonic() < deadline, "visualiser server did not start"
        time.sleep(0.01)
    yield f"http://127.0.0.1:{port}/visualise"
    server.should_exit = True
    thread.join()
    sock.close()


@pytest.fixture
def page(browser: Browser, base_url: str) -> Iterator[Page]:
    context = browser.new_context(viewport={"width": 1280, "height": 800}, base_url=base_url)
    context.add_init_script(_RECORD_LAYOUT_STATES)
    yield context.new_page()
    context.close()


def _states(page: Page) -> list[str]:
    return page.evaluate("window.__layoutStates")


def _wait_settled(page: Page, after: int = 0) -> None:
    page.wait_for_function(f"window.__layoutStates.slice({after}).includes('settled')")


def _transform(page: Page) -> str | None:
    return page.eval_on_selector("#map", "svg => svg.querySelector('g').getAttribute('transform')")


def _centres(page: Page) -> dict[str, list[float]]:
    return page.eval_on_selector_all("#map .node", _NODE_CENTRES)


def _bbox_centre(points: list[list[float]]) -> tuple[float, float]:
    xs, ys = [p[0] for p in points], [p[1] for p in points]
    return (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2


def _drag(page: Page, name: str) -> None:
    x, y = _centres(page)[name]
    page.mouse.move(x, y)
    page.mouse.down()
    page.mouse.move(x + 40, y + 30, steps=5)
    page.mouse.up()


def _open_deep_link(page: Page) -> None:
    page.goto(f"#~map/{PROJECT}/{FOCUS_CLUSTER[0]}")
    _wait_settled(page)


def test_settles_with_finite_positions(page: Page) -> None:
    page.goto("#~map")
    _wait_settled(page)
    centres = _centres(page)
    assert set(centres) == set(FOCUS_CLUSTER + OTHER_CLUSTER)
    assert all(math.isfinite(v) for point in centres.values() for v in point)


def test_a_vote_keeps_the_zoom(page: Page) -> None:
    _open_deep_link(page)
    before = _transform(page)
    with page.expect_response("**/api/vote") as vote:
        page.click("#vote-up")
    assert vote.value.ok
    page.wait_for_function("document.getElementById('p-votes').textContent.includes('+1')")
    assert page.get_attribute("#map", "data-layout") == "settled"
    assert _transform(page) == before


def test_a_drag_keeps_the_zoom(page: Page) -> None:
    _open_deep_link(page)
    before, seen = _transform(page), len(_states(page))
    _drag(page, FOCUS_CLUSTER[1])
    _wait_settled(page, after=seen)
    assert _transform(page) == before


def test_a_drag_during_the_fit_still_settles(page: Page) -> None:
    page.goto(f"#~map/{PROJECT}/{FOCUS_CLUSTER[0]}")
    page.wait_for_function("window.__layoutStates.includes('revealed')")
    result = page.eval_on_selector("#map", _PRESS_DURING_FIT)
    page.mouse.up()
    assert result == {"fittingAfter": False, "state": "settled"}


def test_a_deep_link_reveals_the_map_then_fits_the_entity_neighbourhood(page: Page) -> None:
    _open_deep_link(page)
    assert page.text_content("#p-name") == FOCUS_CLUSTER[0]
    assert _states(page) == ["laying-out", "revealed", "settled"]
    centres, map_centre = _centres(page), page.eval_on_selector("#map", _MAP_CENTRE)
    focus = _bbox_centre([centres[n] for n in FOCUS_CLUSTER])
    whole = _bbox_centre(list(centres.values()))
    assert math.dist(focus, map_centre) < CENTRE_TOLERANCE_PX
    assert math.dist(whole, map_centre) > CENTRE_TOLERANCE_PX


def test_clicking_a_node_opens_the_entity(page: Page) -> None:
    page.goto("#~map")
    _wait_settled(page)
    page.mouse.click(*_centres(page)[FOCUS_CLUSTER[1]])
    page.wait_for_selector("#detail:not([hidden])")
    assert page.text_content("#p-name") == FOCUS_CLUSTER[1]


def test_clicking_a_card_head_expands_it(page: Page) -> None:
    page.goto("#~map")
    page.click("#drawer-toggle")
    page.click("#usage-trend-head")
    assert "collapsed" not in (page.get_attribute("#usage-trend", "class") or "")
    assert page.get_attribute("#usage-trend-head", "aria-expanded") == "true"


def test_a_type_chip_filters_the_entity_list(page: Page, store: Storage) -> None:
    store.entities.create(PROJECT, [{"name": "t1", "entityType": "task", "observations": ["t1 note"]}])
    page.goto("")
    all_rows = len(FOCUS_CLUSTER + OTHER_CLUSTER) + 1
    page.wait_for_function(f"document.querySelectorAll('#entity-list li').length === {all_rows}")
    page.click('#type-chips .chip[data-value="task"]')
    page.wait_for_function("document.querySelectorAll('#entity-list li').length === 1")
    assert page.text_content("#entity-list li .nm") == "t1"
    assert page.text_content("#list-summary") == "1 entities, newest first"
    assert page.get_attribute('#type-chips .chip[data-value="task"]', "aria-pressed") == "true"


def test_switching_project_drops_a_type_filter_it_does_not_offer(page: Page, store: Storage) -> None:
    store.entities.create(PROJECT, [{"name": "t1", "entityType": "task", "observations": ["t1 note"]}])
    store.entities.create("other", [{"name": "o1", "entityType": "pattern", "observations": ["o1 note"]}])
    page.goto("")
    page.click('#type-chips .chip[data-value="task"]')
    page.wait_for_function("document.querySelectorAll('#entity-list li').length === 1")
    page.click('#project-chips .chip[data-value="other"]')
    page.wait_for_function("document.querySelector('#entity-list li .nm')?.textContent === 'o1'")
    assert page.locator('#type-chips .chip[aria-pressed="true"]').count() == 0


def test_one_result_stays_tabbable_after_a_filter_drops_the_focused_row(page: Page, store: Storage) -> None:
    store.entities.set_status(PROJECT, FOCUS_CLUSTER[0], "resolved")
    page.goto("")
    all_rows = len(FOCUS_CLUSTER + OTHER_CLUSTER)
    page.wait_for_function(f"document.querySelectorAll('#entity-list li').length === {all_rows}")
    assert page.text_content("#entity-list li .nm") == FOCUS_CLUSTER[0]
    page.focus("#entity-list li")
    page.keyboard.press("ArrowDown")
    page.click('#status-chips .chip[data-value="resolved"]')
    page.wait_for_function("document.querySelectorAll('#entity-list li').length === 1")
    assert page.eval_on_selector_all("#entity-list li", "items => items.map(li => li.tabIndex)") == [0]


def _rendered(page: Page) -> _Page:
    """The live page, with the drawer cards, facets and an entity's detail panel rendered."""
    page.goto(f"#{PROJECT}/{FOCUS_CLUSTER[0]}")
    page.wait_for_selector("#detail:not([hidden]) #p-name")
    rendered = _Page(page.content())
    rendered.scripts += page.evaluate("fetch('/visualise/app.js').then(r => r.text())")
    return rendered


def test_looks_up_only_elements_on_the_page(page: Page) -> None:
    rendered = _rendered(page)
    looked_up = set(re.findall(r'getElementById\("([\w-]+)"\)', rendered.scripts))
    assert looked_up <= rendered.classes_by_id.keys()


def test_renders_the_facets_panel_and_cards(page: Page) -> None:
    rendered = _rendered(page)
    for facet in ("project-chips", "type-chips", "status-chips", "provenance-chips"):
        assert "facets" in rendered.ancestors_by_id[facet]
        assert rendered.attrs_by_id[facet]["aria-label"]
    assert {
        "entity-list",
        "p-obs",
        "vote-size",
        "ego-hops",
        "dream-run-light",
        "dream-run-heavy",
    } <= rendered.classes_by_id.keys()
    assert {"panel", "detail"} <= set(rendered.ancestors_by_id["ego"])
    for card in ("usage-trend", "eval", "dream"):
        assert "drawer" in rendered.ancestors_by_id[card]
        assert "collapsed" in rendered.classes_by_id[card]
