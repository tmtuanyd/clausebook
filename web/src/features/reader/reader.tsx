"use client";

import { useCallback, useEffect, useEffectEvent, useMemo, useRef, useState } from "react";

import { Button, buttonClass } from "@/components/button";
import { OpenIcon } from "@/components/icons";
import { clauseLabel, contractFileUrl } from "@/lib/contracts";

import { type Mark, placeTags, type ReaderTarget, startOf } from "./marks";
import { PageImage } from "./page-image";
import { type OpenPdf, type PageSize, usePdf } from "./pdf";

/** Room at the left of the page for the numbered tags. */
const MARGIN = 44;
const TAG_GAP = 28;
const MAX_PAGE_WIDTH = 860;

interface ReaderProps {
  target: ReaderTarget;
  marks: Mark[];
  activeId: string | null;
  onSelect: (markId: string) => void;
}

/** The source document, opened at the passage that a statement rests on. */
export function Reader(props: ReaderProps) {
  const { target } = props;
  const url = contractFileUrl(target.contractId);
  const state = usePdf(url);
  const [shownPage, setShownPage] = useState(target.page);

  return (
    <section aria-label="Source document" className="flex h-full min-h-0 flex-col bg-desk">
      <header className="flex items-center gap-4 border-b border-rule bg-paper py-2 pr-3 pl-5">
        <div className="min-w-0 flex-1">
          <h2 className="truncate text-sm font-semibold">{target.title}</h2>
          <p className="truncate text-xs text-ink-soft">
            {target.clause ? clauseLabel(target.clause) : "Whole contract"}
          </p>
        </div>
        {state.status === "open" && (
          <p className="text-xs whitespace-nowrap text-ink-soft tabular-nums">
            Page {shownPage} of {state.pdf.pages.length}
          </p>
        )}
        <a
          href={`${url}#page=${shownPage}`}
          target="_blank"
          rel="noreferrer"
          className={buttonClass("quiet", "px-2.5!")}
        >
          <OpenIcon />
          <span className="max-sm:sr-only">Open PDF</span>
        </a>
      </header>
      {state.status === "open" ? (
        <Pages key={target.contractId} {...props} pdf={state.pdf} onPage={setShownPage} />
      ) : state.status === "failed" ? (
        <div className="grid flex-1 place-content-center justify-items-center gap-3 p-8 text-center">
          <p className="max-w-xs text-sm">
            This document could not be loaded. Check your connection, then try again.
          </p>
          <Button onClick={state.retry}>Load again</Button>
        </div>
      ) : (
        <LoadingSheet />
      )}
    </section>
  );
}

export function LoadingSheet() {
  return (
    <div className="flex-1 overflow-hidden pt-6 pr-6 pl-11" aria-busy="true">
      <span className="sr-only">Loading the document</span>
      <div className="mx-auto aspect-[1/1.29] max-w-[860px] bg-white shadow-sheet" />
    </div>
  );
}

function Pages({
  pdf,
  target,
  marks,
  activeId,
  onSelect,
  onPage,
}: ReaderProps & { pdf: OpenPdf; onPage: (page: number) => void }) {
  const scroller = useRef<HTMLDivElement>(null);
  const [width, setWidth] = useState(0);
  const sheets = useRef(new Map<number, HTMLElement>());

  useEffect(() => {
    const element = scroller.current;
    if (!element) return;
    const observer = new ResizeObserver(([entry]) => {
      const room = entry ? entry.contentRect.width : 0;
      setWidth(Math.floor(Math.min(MAX_PAGE_WIDTH, room)));
    });
    observer.observe(element);
    return () => observer.disconnect();
  }, []);

  const bringIntoView = useEffectEvent((isFirst: boolean) => {
    const element = scroller.current;
    if (!element) return;
    const start = startOf(marks.find((mark) => mark.id === activeId)?.highlights ?? []);
    const sheet = sheets.current.get(start?.page ?? target.page);
    if (!sheet) return;
    const inPage = start ? start.y * sheet.offsetHeight - element.clientHeight * 0.32 : -24;
    const top = sheet.offsetTop + inPage;
    const isNear = Math.abs(top - element.scrollTop) < element.clientHeight * 2;
    const isStill = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    element.scrollTo({ top, behavior: isFirst || isStill || !isNear ? "instant" : "smooth" });
  });

  // After a change of width the pages have new heights, so the passage has moved.
  const placedAt = useRef(0);
  const hasPosition = marks.some((mark) => mark.id === activeId && mark.highlights.length > 0);
  useEffect(() => {
    if (width === 0) return;
    bringIntoView(placedAt.current !== width);
    placedAt.current = width;
  }, [target.key, width, hasPosition]);

  const reportPage = () => {
    const element = scroller.current;
    if (!element) return;
    const middle = element.scrollTop + element.clientHeight / 2;
    const current = [...sheets.current].findLast(([, sheet]) => sheet.offsetTop <= middle);
    if (current) onPage(current[0]);
  };

  const register = useCallback((number: number, element: HTMLElement | null) => {
    if (element) sheets.current.set(number, element);
    else sheets.current.delete(number);
  }, []);

  return (
    <div
      ref={scroller}
      data-scroller
      onScroll={reportPage}
      tabIndex={0}
      role="group"
      aria-label={`Pages of ${target.title}`}
      className="scrollbar-quiet relative min-h-0 flex-1 overflow-y-auto py-6 pr-6 focus-visible:outline-offset-[-3px]"
      style={{ paddingLeft: MARGIN }}
    >
      {width > 0 &&
        pdf.pages.map((size, index) => (
          <Sheet
            key={index}
            pdf={pdf}
            number={index + 1}
            size={size}
            width={width}
            marks={marks}
            activeId={activeId}
            onSelect={onSelect}
            register={register}
          />
        ))}
    </div>
  );
}

function Sheet({
  pdf,
  number,
  size,
  width,
  marks,
  activeId,
  onSelect,
  register,
}: {
  pdf: OpenPdf;
  number: number;
  size: PageSize;
  width: number;
  marks: Mark[];
  activeId: string | null;
  onSelect: (markId: string) => void;
  register: (number: number, element: HTMLElement | null) => void;
}) {
  const [element, setElement] = useState<HTMLElement | null>(null);
  const isNear = useIsNear(element);
  const height = Math.round((width * size.height) / size.width);
  const tags = useMemo(() => placeTags(marks, number, height, TAG_GAP), [marks, number, height]);

  return (
    <div
      ref={(node) => {
        setElement(node);
        register(number, node);
        return () => register(number, null);
      }}
      className="relative mx-auto mb-5 bg-white shadow-sheet"
      style={{ width, height }}
    >
      {isNear && <PageImage pdf={pdf} number={number} width={width} />}
      {marks.map((mark) => (
        <Highlight key={mark.id} mark={mark} page={number} isActive={mark.id === activeId} />
      ))}
      {tags.map(({ mark, top }) => {
        const isActive = mark.id === activeId;
        return (
          <button
            key={mark.id}
            type="button"
            onClick={() => onSelect(mark.id)}
            aria-label={mark.description}
            aria-pressed={isActive}
            data-thread-end={isActive && startOf(mark.highlights)?.page === number ? "" : undefined}
            className={`absolute right-full z-10 mr-1.5 grid h-6 min-w-6 -translate-y-1 place-items-center rounded-sm px-1 text-xs font-bold tabular-nums transition-colors ${
              isActive
                ? "bg-marker text-on-marker"
                : "bg-paper text-ink-soft hover:bg-marker-soft hover:text-ink"
            }`}
            style={{ top }}
          >
            {mark.label}
          </button>
        );
      })}
    </div>
  );
}

function Highlight({ mark, page, isActive }: { mark: Mark; page: number; isActive: boolean }) {
  const rects = mark.highlights.find((highlight) => highlight.page === page)?.rects ?? [];
  return rects.map((rect, index) => (
    <span
      // A new key replays the stroke when the mark becomes the active one.
      key={`${index}-${isActive}`}
      aria-hidden="true"
      data-highlight={isActive ? "active" : "other"}
      className={`pointer-events-none absolute z-[2] mix-blend-multiply ${
        isActive ? "animate-stroke bg-[#ffe04a]" : "bg-[#fff4b8]"
      }`}
      style={{
        // Boxes fit the letters. A marker is a little wider than the line it covers.
        left: `${(rect.x - 0.004) * 100}%`,
        top: `${(rect.y - rect.height * 0.22) * 100}%`,
        width: `${(rect.width + 0.008) * 100}%`,
        height: `${rect.height * 1.44 * 100}%`,
        animationDelay: `${Math.min(index, 5) * 70}ms`,
      }}
    />
  ));
}

/** Whether a page is close enough to the visible part to be worth drawing. */
function useIsNear(element: HTMLElement | null): boolean {
  const [isNear, setIsNear] = useState(false);
  useEffect(() => {
    if (!element) return;
    const observer = new IntersectionObserver(([entry]) => setIsNear(!!entry?.isIntersecting), {
      root: element.parentElement,
      rootMargin: "60% 0px",
    });
    observer.observe(element);
    return () => observer.disconnect();
  }, [element]);
  return isNear;
}
