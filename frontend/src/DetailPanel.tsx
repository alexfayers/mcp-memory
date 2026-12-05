// The entity detail panel: header, ego graph box, votes, relations, paths and observations.
import { useState } from "preact/hooks";
import { statusColours } from "./colours";
import type { Entity } from "./lib";

export interface Observation { content: string; content_hash: string; provenance?: string; created_at?: string; vote_score?: number }
export interface RelationGroup { type: string; direction: "in" | "out"; names: { project: string; name: string }[] }
export type PanelEntity = Entity & { created_at?: string; updated_at?: string; vote_score?: number; observations?: Observation[] };

export interface DetailPanelProps {
  entity: PanelEntity;
  relations: RelationGroup[];
  paths: string[];
  voteSize: number;
  maxVoteSize: number;
  egoHops: number;
  mergeSource: string | null;
  routeTo: (project: string, name?: string) => string;
  onClose: () => void;
  onVoteSize: (size: number) => void;
  onHops: (hops: number) => void;
  onVote: (vote: number) => Promise<unknown>;
  onObservationVote: (hash: string, vote: number) => Promise<unknown>;
  onArmMerge: (hash: string | null) => void;
  onMerge: (targetHash: string) => Promise<unknown>;
}

const scoreColour = (score: number) => score > 0 ? "#3fb950" : score < 0 ? "#f85149" : "#8b949e";
const signed = (score: number) => score > 0 ? `+${score}` : `${score}`;
const localTime = (sqlTime: string) => new Date(sqlTime + "Z").toLocaleString();

function created(d: PanelEntity) {
  if (!d.created_at) return "";
  return `Created: ${localTime(d.created_at)}` + (d.updated_at && d.updated_at !== d.created_at ? ` | Updated: ${localTime(d.updated_at)}` : "");
}

export function DetailPanel(props: DetailPanelProps) {
  const { entity: d, voteSize, mergeSource, routeTo } = props;
  const [busy, setBusy] = useState<ReadonlySet<string>>(new Set());
  const run = async (key: string, action: () => Promise<unknown>) => {
    setBusy(b => new Set(b).add(key));
    try { await action(); } finally { setBusy(b => { const next = new Set(b); next.delete(key); return next; }); }
  };
  const link = (project: string, name: string) => <a href={routeTo(project, name)}>{name || project}</a>;
  const score = d.vote_score || 0;
  return (
    <>
      <button id="panel-close" aria-label="Close entity" onClick={props.onClose}>&times;</button>
      <h2 id="p-name">{d.name}</h2>
      <h3 id="p-type">{d.entity_type}</h3>
      <div id="p-status">{d.status && <span class="status-badge" style={{ border: `1px solid ${statusColours[d.status] || "#30363d"}` }}>{d.status}</span>}</div>
      <div id="p-created">{created(d)}</div>
      <figure id="ego-box">
        <svg id="ego" role="group" aria-label="Neighbours graph"></svg>
        <figcaption>
          <span id="ego-caption"></span>
          <span id="ego-hops" class="chips" role="group" aria-label="Neighbour depth">
            {[1, 2].map(hops => <button class="chip" data-hops={hops} aria-pressed={hops === props.egoHops} onClick={() => props.onHops(hops)}>{hops} hop{hops > 1 ? "s" : ""}</button>)}
          </span>
        </figcaption>
      </figure>
      <div id="p-votes">Votes: <span style={{ color: scoreColour(score) }}>{signed(score)}</span></div>
      <div id="p-vote-buttons">
        <button id="vote-up" disabled={busy.has("")} onClick={() => run("", () => props.onVote(voteSize))}>+{voteSize}</button>
        <button id="vote-down" disabled={busy.has("")} onClick={() => run("", () => props.onVote(-voteSize))}>-{voteSize}</button>
        <label>size <select id="vote-size" value={voteSize} onChange={e => props.onVoteSize(Number(e.currentTarget.value))}>
          {Array.from({ length: props.maxVoteSize }, (_, i) => <option value={i + 1}>{i + 1}</option>)}
        </select></label>
      </div>
      <div id="p-project">in {link(d.project, "")}</div>
      <div id="p-relations">
        {props.relations.map(g => <>
          <h4>{g.type} ({g.direction === "out" ? "to" : "from"})</h4>
          {g.names.map(n => link(n.project, n.name))}
        </>)}
      </div>
      <details id="p-paths" hidden={!props.paths.length}>
        <summary>On disk ({props.paths.length})</summary>
        {props.paths.map(p => <div class="path">{p}</div>)}
      </details>
      <h4 class="obs-head">Observations</h4>
      <div id="p-obs">
        {(d.observations || []).map(o => {
          const hash = o.content_hash, obsScore = o.vote_score || 0, armed = hash === mergeSource, disabled = busy.has(hash);
          const merge = armed ? <button class="obs-btn obs-merge-btn armed" onClick={() => props.onArmMerge(null)}>cancel</button>
            : mergeSource ? <button class="obs-btn obs-merge-btn" disabled={disabled} onClick={() => run(hash, () => props.onMerge(hash))}>merge into</button>
            : <button class="obs-btn obs-merge-btn" onClick={() => props.onArmMerge(hash)}>merge</button>;
          return (
            <div key={hash} class={armed ? "obs armed" : "obs"}>
              <span class="obs-meta">
                <span class="obs-hash">{hash}</span>
                {o.provenance && <span class={`obs-from ${o.provenance}`}>{o.provenance}</span>}
                <span class="obs-date">{o.created_at ? localTime(o.created_at) : ""}</span>
                <span class="obs-vote">
                  <span class="obs-score" style={{ color: scoreColour(obsScore) }}>{signed(obsScore)}</span>
                  <button class="obs-btn" disabled={disabled} onClick={() => run(hash, () => props.onObservationVote(hash, voteSize))}>+{voteSize}</button>
                  <button class="obs-btn" disabled={disabled} onClick={() => run(hash, () => props.onObservationVote(hash, -voteSize))}>-{voteSize}</button>
                  {merge}
                </span>
              </span>
              <span class="obs-text">{o.content}</span>
            </div>
          );
        })}
      </div>
    </>
  );
}
