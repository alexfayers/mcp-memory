// Shared fetch and poll helpers for the visualiser's panels.
const pending = new Map<string, Promise<any>>();

// GET a JSON body, rejecting on a non-2xx response. Overlapping calls for the same URL share the one in-flight request,
// so a slow endpoint doesn't accumulate redundant requests behind it.
export function getJson(url: string): Promise<any> {
  const existing = pending.get(url);
  if (existing) return existing;
  const promise = fetch(url).then(res => {
    if (!res.ok) throw new Error(`${res.status} ${res.statusText}`);
    return res.json();
  }).finally(() => pending.delete(url));
  pending.set(url, promise);
  return promise;
}

export interface PostResult { ok: boolean; status: number; body: any }

// POST a JSON payload. Resolves for every status, with the parsed body or {} when it isn't JSON.
export async function postJson(url: string, payload: unknown): Promise<PostResult> {
  const res = await fetch(url, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload) });
  return { ok: res.ok, status: res.status, body: await res.json().catch(() => ({})) };
}

// Run `load` now and then every `intervalMs`.
export function poll(load: () => unknown, intervalMs: number): void {
  load();
  setInterval(load, intervalMs);
}
