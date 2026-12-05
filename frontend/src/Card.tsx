// The collapsible cards in the agents drawer. A card loads its body the first time, and each time, it expands.
import type { ComponentChildren } from "preact";
import { useState } from "preact/hooks";
import { fetchDream } from "./dream";
import { fetchEval } from "./eval";
import { fetchUsageTrend } from "./usage-trend";

interface CardProps { id: string; head: ComponentChildren; onExpand: () => unknown; children?: ComponentChildren }

export function Card({ id, head, onExpand, children }: CardProps) {
  const [collapsed, setCollapsed] = useState(true);
  const toggle = () => { setCollapsed(!collapsed); if (collapsed) onExpand(); };
  return (
    <div id={id} class={collapsed ? "card collapsed" : "card"}>
      <div id={`${id}-head`} class="card-head" role="button" tabIndex={0} aria-expanded={!collapsed} onClick={toggle}
        onKeyDown={e => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); toggle(); } }}>
        <span class="caret">{"\u25B8"}</span>
        {head}
      </div>
      <div id={`${id}-body`}></div>
      {children}
    </div>
  );
}

export function AgentCards() {
  return (
    <>
      <Card id="usage-trend" onExpand={fetchUsageTrend}
        head={<><span class="title">call metrics</span><span class="total" id="usage-trend-total"></span></>} />
      <Card id="eval" onExpand={fetchEval}
        head={<><span class="title">retrieval quality</span><span class="qc" id="eval-qc"></span></>} />
      <Card id="dream" onExpand={fetchDream}
        head={<><span class="pill"><span class="dot"></span><span id="dream-state">dream</span></span><span class="idle" id="dream-idle"></span></>}>
        <div id="dream-actions">
          <button id="dream-run-light" data-tier="light">Run light</button>
          <button id="dream-run-heavy" data-tier="heavy">Run heavy</button>
          <span id="dream-action-msg"></span>
        </div>
      </Card>
    </>
  );
}
