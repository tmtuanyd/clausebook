/** A ref for the chosen item of a list. It scrolls only if the item is not fully visible. */
export function keepInView(element: HTMLElement | null) {
  element?.scrollIntoView({ block: "nearest", inline: "nearest" });
}
