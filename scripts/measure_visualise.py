# /// script
# requires-python = ">=3.13"
# dependencies = ["playwright>=1.65"]
# ///
"""Measure a graph page's load time, frame rate and long tasks while it settles, idles, zooms and pans.

Prints one JSON report. A page that sets ``window.__visStats`` gets that object added to each phase.
"""

from __future__ import annotations

import argparse
import asyncio
import itertools
import json
import sys
from typing import TYPE_CHECKING, Any

from playwright.async_api import async_playwright

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable

_RECORDER = """
window.__longTasks = []; window.__frames = [];
new PerformanceObserver(list => list.getEntries().forEach(e => __longTasks.push([e.startTime, e.duration])))
  .observe({ type: "longtask", buffered: true });
(function frame(t) { __frames.push(t); requestAnimationFrame(frame); })(performance.now());
"""
_SNAPSHOT = "[performance.now(), __frames.slice(), __longTasks.slice(), window.__visStats ?? null]"
_RENDERER = """(() => {
  const gl = document.createElement("canvas").getContext("webgl");
  const info = gl && gl.getExtension("WEBGL_debug_renderer_info");
  return info ? gl.getParameter(info.UNMASKED_RENDERER_WEBGL) : null;
})()"""
_STEP_MS = 50


def _phase_stats(snapshot: list[Any], start: float, script_ms: float) -> dict[str, Any]:
    end, frames, long_tasks, vis_stats = snapshot
    shown = [t for t in frames if start <= t < end]
    gaps = sorted(later - earlier for earlier, later in itertools.pairwise(shown))
    blocked = [duration for at, duration in long_tasks if start <= at < end]
    return {
        "ms": round(end - start),
        "fps": round(len(shown) / ((end - start) / 1000), 1),
        "frame_gap_max_ms": round(gaps[-1], 1) if gaps else None,
        "frame_gap_p95_ms": round(gaps[int(0.95 * len(gaps))], 1) if gaps else None,
        "long_tasks": len(blocked),
        "long_task_max_ms": round(max(blocked, default=0)),
        "long_task_total_ms": round(sum(blocked)),
        "script_ms": round(script_ms),
        "vis_stats": vis_stats,
    }


async def _measure(args: argparse.Namespace) -> dict[str, Any]:
    width, height = (int(side) for side in args.viewport.split("x"))
    async with async_playwright() as playwright:
        browser = await playwright.chromium.launch(headless=not args.headed, channel=args.channel)
        page = await browser.new_page(viewport={"width": width, "height": height})
        await page.add_init_script(_RECORDER)
        cdp = await page.context.new_cdp_session(page)
        await cdp.send("Performance.enable")

        async def script_seconds() -> float:
            metrics = (await cdp.send("Performance.getMetrics"))["metrics"]
            return float(next(metric["value"] for metric in metrics if metric["name"] == "ScriptDuration"))

        async def phase(action: Callable[[], Awaitable[None]]) -> dict[str, Any]:
            start, script_start = await page.evaluate("performance.now()"), await script_seconds()
            await action()
            return _phase_stats(await page.evaluate(_SNAPSHOT), start, (await script_seconds() - script_start) * 1000)

        await page.goto(args.url, wait_until="domcontentloaded")
        await page.wait_for_function(args.ready, timeout=120_000, polling=20)
        report: dict[str, Any] = {
            "url": args.url,
            "renderer": await page.evaluate(_RENDERER),
            "ready_ms": round(await page.evaluate("performance.now()")),
        }
        steps = int(args.seconds * 1000 / _STEP_MS)

        async def zoom() -> None:
            await page.mouse.move(width / 2, height / 2)
            for step in range(steps):
                await page.mouse.wheel(0, -80 if step % 2 else 80)
                await page.wait_for_timeout(_STEP_MS)

        async def pan() -> None:
            x, y = width * 0.62, height * 0.1
            await page.mouse.move(x, y)
            await page.mouse.down()
            for step in range(steps):
                await page.mouse.move(x + step * 2, y + step * 2)
                await page.wait_for_timeout(_STEP_MS)
            await page.mouse.up()

        report["settle"] = await phase(lambda: page.wait_for_timeout(args.settle * 1000))
        report["idle"] = await phase(lambda: page.wait_for_timeout(args.seconds * 1000))
        report["zoom"] = await phase(zoom)
        report["pan"] = await phase(pan)
        await browser.close()
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("url", nargs="?", default="http://localhost:8000/visualise#~map")
    parser.add_argument("--headed", action="store_true", help="show the browser, so it renders on the GPU")
    parser.add_argument("--channel", help="browser to run, such as chrome for the installed Google Chrome")
    parser.add_argument("--viewport", default="1440x900", help="WIDTHxHEIGHT")
    parser.add_argument("--settle", type=float, default=10, help="seconds to measure while the layout settles")
    parser.add_argument("--seconds", type=float, default=5, help="seconds to measure idle, zoom and pan each")
    parser.add_argument(
        "--ready",
        default="document.getElementById('status')?.textContent.includes('nodes')",
        help="JS expression that is true once the graph is drawn",
    )
    sys.stdout.write(json.dumps(asyncio.run(_measure(parser.parse_args())), indent=1) + "\n")


if __name__ == "__main__":
    main()
