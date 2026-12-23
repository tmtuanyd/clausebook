"use client";

import { useQueryClient } from "@tanstack/react-query";
import Link from "next/link";
import { useEffect, useId } from "react";

import { answerQuery } from "@/api/queries";
import { NextIcon, PreviousIcon } from "@/components/icons";

export interface PreparedQuestion {
  id: string;
  question: string;
}

const linkTo = (id: string) => ({ pathname: "/", query: { q: id } }) as const;

const stepClass =
  "inline-grid size-9 place-items-center rounded-md text-ink-soft transition-colors hover:bg-pen-wash hover:text-pen";

/** Steps through the questions that have a recorded answer, and lists all of them. */
export function PreparedQuestions({
  questions,
  currentId,
}: {
  questions: PreparedQuestion[];
  currentId: string | null;
}) {
  const listId = useId();
  const client = useQueryClient();
  const index = questions.findIndex((question) => question.id === currentId);
  const previous = questions[index - 1];
  const next = index >= 0 ? questions[index + 1] : undefined;

  useEffect(() => {
    if (next) void client.prefetchQuery(answerQuery({ kind: "recorded", id: next.id }));
  }, [client, next]);

  return (
    <nav aria-label="Prepared questions" className="-ml-2 flex items-center text-sm">
      {index >= 0 && (
        <>
          {previous ? (
            <Link href={linkTo(previous.id)} className={stepClass} aria-label="Previous question">
              <PreviousIcon />
            </Link>
          ) : (
            <span className={`${stepClass} pointer-events-none opacity-35`} aria-hidden="true">
              <PreviousIcon />
            </span>
          )}
          {next ? (
            <Link href={linkTo(next.id)} className={stepClass} aria-label="Next question">
              <NextIcon />
            </Link>
          ) : (
            <span className={`${stepClass} pointer-events-none opacity-35`} aria-hidden="true">
              <NextIcon />
            </span>
          )}
          <p className="ml-1 text-ink-soft tabular-nums">
            Prepared question {index + 1} of {questions.length}
          </p>
        </>
      )}
      <button
        type="button"
        popoverTarget={listId}
        style={{ anchorName: "--questions" }}
        className={`min-h-9 rounded-md px-2 font-semibold text-pen transition-colors hover:bg-pen-wash ${index >= 0 ? "ml-2" : ""}`}
      >
        {index >= 0 ? "See all" : `See ${questions.length} prepared questions`}
      </button>
      <div
        id={listId}
        popover="auto"
        style={{ positionAnchor: "--questions" }}
        className="question-list w-[min(34rem,calc(100vw-2rem))] rounded-xl bg-paper p-2 text-ink shadow-float ring-1 ring-rule"
      >
        <ol>
          {questions.map(({ id, question }) => (
            <li key={id}>
              <Link
                href={linkTo(id)}
                aria-current={id === currentId ? "true" : undefined}
                onMouseEnter={() =>
                  void client.prefetchQuery(answerQuery({ kind: "recorded", id }))
                }
                onClick={() => document.getElementById(listId)?.hidePopover()}
                className={`block rounded-lg px-3 py-2.5 font-serif text-base transition-colors hover:bg-raised ${
                  id === currentId ? "font-semibold" : ""
                }`}
              >
                {question}
              </Link>
            </li>
          ))}
        </ol>
      </div>
    </nav>
  );
}
