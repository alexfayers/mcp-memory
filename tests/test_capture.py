"""Tests for the capture queue the hook fills at Stop."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from mcp_memory import api, api_client, server

if TYPE_CHECKING:
    from collections.abc import Callable

    from mcp_memory.storage import Storage


def _turn(prompt: str = "why?", reply: str = "because") -> dict[str, str]:
    return {"project": "proj", "prompt": prompt, "reply": reply}


def _rows(store: Storage) -> list[tuple[str, str, str]]:
    rows = store.connection.query_all("SELECT project, prompt, reply FROM capture_queue ORDER BY id")
    return [(row["project"], row["prompt"], row["reply"]) for row in rows]


@pytest.mark.usefixtures("live_server")
class TestCaptureTurn:
    def test_stores_a_turn_when_capture_is_enabled(
        self, store: Storage, monkeypatch: pytest.MonkeyPatch, settings: Callable[..., None]
    ) -> None:
        monkeypatch.setattr(server, "_db", store)
        settings(capture_enabled=True)

        assert api_client.call("capture-turn", _turn()) == {"stored": True}
        assert _rows(store) == [("proj", "why?", "because")]

    def test_stores_nothing_when_capture_is_disabled(self, store: Storage, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr(server, "_db", store)

        assert api_client.call("capture-turn", _turn()) == {"stored": False}
        assert _rows(store) == []

    def test_drops_a_repeated_turn(
        self, store: Storage, monkeypatch: pytest.MonkeyPatch, settings: Callable[..., None]
    ) -> None:
        monkeypatch.setattr(server, "_db", store)
        settings(capture_enabled=True)

        api_client.call("capture-turn", _turn())
        assert api_client.call("capture-turn", _turn()) == {"stored": False}
        assert len(_rows(store)) == 1

    def test_caps_the_size_of_each_text(
        self, store: Storage, monkeypatch: pytest.MonkeyPatch, settings: Callable[..., None]
    ) -> None:
        monkeypatch.setattr(server, "_db", store)
        settings(capture_enabled=True)

        api_client.call("capture-turn", _turn(prompt="p" * 100_000, reply="r" * 100_000))
        [(_, prompt, reply)] = _rows(store)
        assert len(prompt) == len(reply) == api.CAPTURE_MAX_CHARS
