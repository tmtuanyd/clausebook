"use client";

import { useEffect, useRef } from "react";

/**
 * The line from the active quote to its passage in the document.
 *
 * It follows two columns that scroll independently, so it is drawn outside React:
 * any scroll or size change asks for one redraw in the next frame. The two ends are
 * found by the `data-thread-start` and `data-thread-end` attributes.
 */
export function Thread() {
  const svg = useRef<SVGSVGElement>(null);

  useEffect(() => {
    const element = svg.current;
    const workspace = element?.parentElement;
    if (!element || !workspace) return;
    let frame = 0;
    const redraw = () => {
      cancelAnimationFrame(frame);
      frame = requestAnimationFrame(() => draw(element, workspace));
    };
    const size = new ResizeObserver(redraw);
    size.observe(workspace);
    const content = new MutationObserver((changes) => {
      if (changes.some((change) => !element.contains(change.target))) redraw();
    });
    content.observe(workspace, {
      subtree: true,
      childList: true,
      attributeFilter: ["data-thread-start", "data-thread-end", "style"],
    });
    workspace.addEventListener("scroll", redraw, { capture: true, passive: true });
    redraw();
    return () => {
      cancelAnimationFrame(frame);
      size.disconnect();
      content.disconnect();
      workspace.removeEventListener("scroll", redraw, { capture: true });
    };
  }, []);

  return (
    <svg
      ref={svg}
      aria-hidden="true"
      className="pointer-events-none absolute inset-0 z-10 hidden size-full overflow-hidden lg:block"
    >
      <path fill="none" stroke="var(--marker-line)" strokeWidth="1.75" strokeLinecap="round" />
      <circle r="3.5" fill="var(--marker-line)" />
    </svg>
  );
}

function draw(svg: SVGSVGElement, workspace: HTMLElement) {
  const [path, dot] = svg.children;
  const start = workspace.querySelector("[data-thread-start]");
  const end = workspace.querySelector("[data-thread-end]");
  // Text wraps, so the thread leaves from the end of its last line.
  const lastLine = start && [...start.getClientRects()].at(-1);
  const from = lastLine && visiblePoint(start, lastLine, "right");
  const to = end && visiblePoint(end, end.getBoundingClientRect(), "left");
  svg.style.opacity = from && to ? "1" : "0";
  if (!from || !to) return;
  const origin = workspace.getBoundingClientRect();
  const x1 = from.x - origin.x;
  const y1 = from.y - origin.y;
  const x2 = to.x - origin.x - 2;
  const y2 = to.y - origin.y;
  // Straight past the end of the line first, so that the curve stays clear of the text.
  const edge = start.closest("button")?.getBoundingClientRect().right ?? from.x;
  const x = Math.max(x1, edge - origin.x);
  const bend = (x2 - x) * 0.6;
  path?.setAttribute("d", `M${x1},${y1} H${x} C${x + bend},${y1} ${x2 - bend},${y2} ${x2},${y2}`);
  dot?.setAttribute("cx", String(x1));
  dot?.setAttribute("cy", String(y1));
}

/** The middle of one side of an element, or null while it is scrolled out of its column. */
function visiblePoint(element: Element, box: DOMRect, side: "left" | "right") {
  const column = element.closest("[data-scroller]")?.getBoundingClientRect();
  const y = box.top + box.height / 2;
  if (column && (y < column.top || y > column.bottom)) return null;
  return { x: box[side], y };
}
