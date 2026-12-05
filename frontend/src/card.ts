// The collapsible card shell shared by the agent panels: a `.card` whose `.card-head` toggles `collapsed`.
export function collapsibleCard(cardId: string, onExpand: () => unknown): void {
  const card = document.getElementById(cardId)!, head = card.querySelector<HTMLElement>(".card-head")!;
  const toggle = () => {
    const collapsed = card.classList.toggle("collapsed");
    head.setAttribute("aria-expanded", String(!collapsed));
    if (!collapsed) onExpand();
  };
  Object.assign(head, { tabIndex: 0 });
  head.setAttribute("role", "button");
  head.setAttribute("aria-expanded", "false");
  head.addEventListener("click", toggle);
  head.addEventListener("keydown", e => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); toggle(); } });
}
