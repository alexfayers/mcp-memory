// The entity list: a summary line, one listbox row per entity, an empty message and a show-more button.
import { useState } from "preact/hooks";
import type { Hit } from "./lib";

type Row = Hit & { rank?: number; observations?: { content?: string; provenance?: string }[] };

export interface ResultsProps {
  rows: Row[];
  limit: number;
  summary: string;
  empty: string;
  searching: boolean;
  selected: { project: string; name: string };
  onOpen: (project: string, name: string) => void;
  onMore: () => void;
}

const rowKey = (h: Row) => `${h.project}\u0000${h.name}`;

export function Results({ rows, limit, summary, empty, searching, selected, onOpen, onMore }: ResultsProps) {
  const [activeKey, setActiveKey] = useState<string | null>(null);
  const shown = rows.slice(0, limit), selectedIndex = shown.findIndex(h => h.project === selected.project && h.name === selected.name);
  const activeIndex = shown.findIndex(h => rowKey(h) === activeKey);
  const tabbable = activeIndex >= 0 ? activeIndex : Math.max(selectedIndex, 0);
  return (
    <>
      <div id="list-summary" aria-live="polite">{summary}</div>
      <ul id="entity-list" role="listbox" aria-label="Entities">
        {shown.map((h, i) => {
          const snip = searching && h.observations && h.observations[0];
          return (
            <li key={rowKey(h)} role="option" tabIndex={i === tabbable ? 0 : -1} aria-selected={i === selectedIndex}
              data-project={h.project} data-name={h.name} onFocus={() => setActiveKey(rowKey(h))} onClick={() => onOpen(h.project, h.name)}>
              {h.rank ? <span class="rank">{h.rank}</span> : null}
              <span class="nm">{h.name}</span>
              <span class="sub">{[h.entity_type, h.project, h.status].filter(Boolean).join(" \u00b7 ")}</span>
              {snip && <span class="snip">{snip.content}</span>}
            </li>
          );
        })}
      </ul>
      <p id="list-empty" hidden={rows.length > 0}>{empty}</p>
      <button id="show-more" hidden={rows.length <= limit} onClick={onMore}>Show more ({rows.length - limit} left)</button>
    </>
  );
}
