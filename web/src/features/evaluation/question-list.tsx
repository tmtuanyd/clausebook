"use client";

import { useState } from "react";

import { CheckIcon, CloseIcon } from "@/components/icons";

import { type GradedQuestion, outcomeOf } from "./results";

/** Every question of the answer test, so that the summary can be checked. */
export function QuestionList({
  app,
  baseline,
}: {
  app: GradedQuestion[];
  /** The same questions in the same order. */
  baseline: GradedQuestion[];
}) {
  const [onlyFailures, setOnlyFailures] = useState(true);
  const rows = app
    .map((question, index) => ({ question, baseline: baseline[index] }))
    .filter(({ question }) => !onlyFailures || !outcomeOf(question).isGood);
  return (
    <div>
      <label className="mb-3 inline-flex min-h-10 items-center gap-2.5 text-sm">
        <input
          type="checkbox"
          checked={onlyFailures}
          onChange={(event) => setOnlyFailures(event.target.checked)}
          className="size-4 accent-pen"
        />
        Only what went wrong
      </label>
      <ul className="border-t border-rule">
        {rows.map(({ question, baseline }) => (
          <li key={question.question} className="border-b border-rule">
            <details className="group">
              <summary className="flex list-none items-start gap-4 py-3 hover:text-pen max-sm:flex-col max-sm:gap-1 [&::-webkit-details-marker]:hidden">
                <span className="flex-1 font-serif text-base group-open:font-semibold">
                  {question.question}
                </span>
                <Outcome question={question} />
              </summary>
              <div className="grid gap-6 pb-5 sm:grid-cols-2">
                <GradedAnswer title="This app" question={question} />
                {baseline && <GradedAnswer title="Plain vector search" question={baseline} />}
              </div>
            </details>
          </li>
        ))}
      </ul>
    </div>
  );
}

function Outcome({ question }: { question: GradedQuestion }) {
  const { label, isGood } = outcomeOf(question);
  return (
    <span
      className={`flex items-center gap-1.5 text-sm font-medium sm:pt-0.5 ${isGood ? "text-ink-soft" : "text-strike"}`}
    >
      {isGood ? <CheckIcon /> : <CloseIcon />}
      {label}
    </span>
  );
}

function GradedAnswer({ title, question }: { title: string; question: GradedQuestion }) {
  return (
    <section className="text-sm">
      <h4 className="font-semibold">{title}</h4>
      <Outcome question={question} />
      <p className="mt-2 font-serif text-sm">{question.answer}</p>
      {question.grade_reason && (
        <p className="mt-2 text-ink-soft">The judge: {question.grade_reason}</p>
      )}
    </section>
  );
}
