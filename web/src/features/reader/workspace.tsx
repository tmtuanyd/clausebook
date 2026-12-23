"use client";

import { type ReactNode, useEffect, useRef } from "react";

import { IconButton } from "@/components/button";
import { CloseIcon, NextIcon, PreviousIcon } from "@/components/icons";
import { useIsWide } from "@/lib/use-media-query";

import type { Mark, ReaderTarget } from "./marks";
import { LoadingSheet, Reader } from "./reader";
import { Thread } from "./thread";

interface SourcePaneProps {
  target: ReaderTarget | null;
  marks: Mark[];
  activeId: string | null;
  onSelect: (markId: string) => void;
}

const splits = {
  reading: "lg:grid-cols-[minmax(0,46fr)_minmax(0,54fr)]",
  table: "lg:grid-cols-[minmax(0,1fr)_minmax(0,38rem)]",
};

/**
 * The work on the left and the source document on the right.
 *
 * On a narrow screen the document opens over the page, with what it should prove
 * kept in view above it.
 */
export function Workspace({
  children,
  pinned,
  above,
  split = "reading",
  isSheetOpen,
  onCloseSheet,
  ...source
}: SourcePaneProps & {
  children: ReactNode;
  /** The statement that the open passage belongs to. Shown above the document on phones. */
  pinned: ReactNode;
  /** Shown above the document on wide screens. */
  above?: ReactNode;
  split?: keyof typeof splits;
  isSheetOpen: boolean;
  onCloseSheet: () => void;
}) {
  const isWide = useIsWide();
  return (
    <div className={`relative grid min-h-0 flex-1 lg:grid-rows-[minmax(0,1fr)] ${splits[split]}`}>
      <div data-scroller className="scrollbar-quiet min-w-0 bg-paper lg:min-h-0 lg:overflow-y-auto">
        {children}
      </div>
      <div className="hidden min-h-0 border-l border-rule bg-desk lg:flex lg:flex-col">
        {above}
        {isWide && source.target ? (
          <div className="min-h-0 flex-1">
            <Reader key={source.target.contractId} {...source} target={source.target} />
          </div>
        ) : isWide ? (
          <p className="m-auto max-w-xs p-8 text-center text-sm text-ink-soft">
            Choose a passage to see it here in its document.
          </p>
        ) : (
          <LoadingSheet />
        )}
      </div>
      {isWide && <Thread />}
      {isWide === false && isSheetOpen && source.target && (
        <Sheet {...source} target={source.target} pinned={pinned} onClose={onCloseSheet} />
      )}
    </div>
  );
}

function Sheet({
  pinned,
  onClose,
  target,
  marks,
  activeId,
  onSelect,
}: SourcePaneProps & { target: ReaderTarget; pinned: ReactNode; onClose: () => void }) {
  const dialog = useRef<HTMLDialogElement>(null);
  useEffect(() => dialog.current?.showModal(), []);
  const index = marks.findIndex((mark) => mark.id === activeId);
  const step = (offset: number) => {
    const mark = marks[index + offset];
    return { disabled: !mark, onClick: () => mark && onSelect(mark.id) };
  };
  return (
    <dialog
      ref={dialog}
      onClose={onClose}
      aria-label="Source document"
      className="m-0 h-dvh max-h-none w-full max-w-none bg-paper text-ink open:flex open:flex-col"
    >
      <div className="flex items-start gap-1 border-b border-rule py-2 pr-1 pl-5">
        <div className="max-h-[44dvh] min-w-0 flex-1 overflow-y-auto py-1.5">{pinned}</div>
        <IconButton label="Close the document" onClick={() => dialog.current?.close()}>
          <CloseIcon className="size-5" />
        </IconButton>
      </div>
      <div className="min-h-0 flex-1">
        <Reader
          key={target.contractId}
          target={target}
          marks={marks}
          activeId={activeId}
          onSelect={onSelect}
        />
      </div>
      {marks.length > 1 && index >= 0 && (
        <div className="flex items-center justify-between border-t border-rule px-2 text-sm">
          <IconButton label="Previous passage" {...step(-1)}>
            <PreviousIcon className="size-5" />
          </IconButton>
          <p className="tabular-nums">
            Passage {index + 1} of {marks.length} in this contract
          </p>
          <IconButton label="Next passage" {...step(1)}>
            <NextIcon className="size-5" />
          </IconButton>
        </div>
      )}
    </dialog>
  );
}
