export function prefersReducedMotion() {
  return window.matchMedia("(prefers-reduced-motion: reduce)").matches;
}

export function waitForExit(node: HTMLElement | null): Promise<void> | undefined {
  if (!node || prefersReducedMotion() || !node.getAnimations) return;
  const { opacity, transform } = getComputedStyle(node);
  node.style.setProperty("--exit-opacity", opacity);
  node.style.setProperty("--exit-transform", transform);
  node.dataset.exiting = "";
  const animation = node.getAnimations().find((item) => "animationName" in item && item.animationName === "fade-out");
  return animation?.finished.then(() => {}, () => {});
}
