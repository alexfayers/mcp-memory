// The filter chips beside the entity list: project, type, status and, while searching, provenance.
export type FacetKey = "type" | "status" | "provenance";
type Counts = [string, number][];

export interface FacetsProps {
  projects: Counts;
  types: Counts;
  statuses: Counts;
  provenances: Counts | null;
  shownProject: string;
  pressed: Record<FacetKey, ReadonlySet<string>>;
  onProject: (project: string) => void;
  onToggle: (facet: FacetKey, value: string) => void;
  onClear: () => void;
}

function Chips({ id, label, entries, isPressed, onPick }: { id: string; label: string; entries: Counts; isPressed: (value: string) => boolean; onPick: (value: string) => void }) {
  return (
    <div id={id} class="chips" role="group" aria-label={label}>
      {entries.map(([value, count]) => (
        <button key={value} class="chip" data-value={value} aria-pressed={isPressed(value)} onClick={() => onPick(value)}>
          {value} <span class="n">{count}</span>
        </button>
      ))}
    </div>
  );
}

export function Facets(props: FacetsProps) {
  const { pressed, onToggle } = props;
  const anyPressed = Object.values(pressed).some(values => values.size > 0);
  return (
    <>
      <h2>Project</h2>
      <Chips id="project-chips" label="Project" entries={props.projects} isPressed={v => v === props.shownProject} onPick={props.onProject} />
      <h2>Type</h2>
      <Chips id="type-chips" label="Entity type" entries={props.types} isPressed={v => pressed.type.has(v)} onPick={v => onToggle("type", v)} />
      <h2>Status</h2>
      <Chips id="status-chips" label="Status" entries={props.statuses} isPressed={v => pressed.status.has(v)} onPick={v => onToggle("status", v)} />
      <div id="provenance-facet" hidden={!props.provenances}>
        <h2>Provenance</h2>
        <Chips id="provenance-chips" label="Provenance" entries={props.provenances || []} isPressed={v => pressed.provenance.has(v)} onPick={v => onToggle("provenance", v)} />
      </div>
      <button id="clear-facets" hidden={!props.shownProject && !anyPressed} onClick={props.onClear}>Clear filters</button>
    </>
  );
}
