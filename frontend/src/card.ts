// The collapsible card shell shared by the agent panels: a `.card` whose `.card-head` toggles `collapsed`.
export function collapsibleCard(cardId: string, onExpand: () => unknown): void {
  const card = document.getElementById(cardId)!;
  card.querySelector(".card-head")!.addEventListener("click", () => {
    if (!card.classList.toggle("collapsed")) onExpand();
  });
}
