import { fallbackColour, KIND_COLOURS } from "./colours";
import { getJson } from "./http";
import { type ActivityEvent, shouldRefetchGraph } from "./lib";

const tally: Record<string, number> = { read: 0, create: 0, update: 0, delete: 0 };
function renderTally() {
  document.getElementById("activity-tally").innerHTML = Object.entries(tally)
    .map(([k, n]) => `<span><i style="background:${KIND_COLOURS[k]}"></i>${n}</span>`).join("");
}

const feed = document.getElementById("feed");
function addToFeed(ev: ActivityEvent) {
  const colour = KIND_COLOURS[ev.kind] || fallbackColour;
  const time = new Date(ev.ts * 1000).toLocaleTimeString();
  const label = ev.entities.length ? ev.entities.join(", ") : (ev.project || "-");
  const row = document.createElement("div");
  row.className = "ev";
  row.style.setProperty("--c", colour);
  row.innerHTML = `<span class="t">${time}</span><span class="k">${ev.kind}</span>`
    + `<span class="n">${label.replace(/</g, "&lt;")} <span class="tool">${ev.tool}</span></span>`;
  feed.prepend(row);
  while (feed.childElementCount > 40) feed.lastElementChild.remove();
}

let lastSeq = 0;
async function fetchActivity() {
  try {
    const data = await getJson(`/api/activity?since=${lastSeq}`);
    if (data.seq === lastSeq) return;
    lastSeq = data.seq;
    if (shouldRefetchGraph(data.events)) hooks.onWrite();
    for (const ev of data.events) {
      tally[ev.kind] = (tally[ev.kind] || 0) + 1;
      ev.entities.forEach(name => hooks.onEntity(name, ev));
      addToFeed(ev);
    }
    hooks.onEvents(data.events);
    renderTally();
  } catch (e) { /* transient poll failure; retry next tick */ }
}

async function primeActivity() {
  try {
    const data = await getJson("/api/activity?since=0");
    lastSeq = data.seq;
    for (const ev of data.events.slice(-40)) {  // replay recent history into the feed, newest on top
      tally[ev.kind] = (tally[ev.kind] || 0) + 1;
      addToFeed(ev);
    }
    renderTally();
  } catch (e) { /* leave lastSeq at 0; first poll will catch up */ }
  setInterval(fetchActivity, 800);
}

export interface ActivityHooks {
  onWrite(): void;
  onEntity(name: string, ev: ActivityEvent): void;
  onEvents(events: ActivityEvent[]): void;
}
let hooks: ActivityHooks;
// Show the tally, replay recent history into the feed, then poll for new events.
export function initActivity(activityHooks: ActivityHooks): void {
  hooks = activityHooks;
  renderTally();
  primeActivity();
}
