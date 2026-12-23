"use client";

import { type FormEvent, type KeyboardEvent, useId, useState } from "react";

import type { Contract } from "@/api/types";
import { Button } from "@/components/button";
import { StopIcon } from "@/components/icons";

export type AskMode = "answer" | "search" | "offline";

const MIN_LENGTH = 4;
const MAX_LENGTH = 400;

/** The question is the headline of the page, and also the field to change it in. */
export function QuestionForm({
  question,
  scope,
  contracts,
  mode,
  help,
  onSubmit,
  onStop,
}: {
  question: string;
  scope: string;
  contracts: Contract[];
  mode: AskMode;
  help: string;
  onSubmit: (question: string, scope: string) => void;
  /** Present while an answer is being written. */
  onStop: (() => void) | null;
}) {
  const [text, setText] = useState(question);
  const [chosen, setChosen] = useState(scope);
  const helpId = useId();
  const isAskable = text.trim().length >= MIN_LENGTH && mode !== "offline";

  const submit = (event?: FormEvent) => {
    event?.preventDefault();
    if (isAskable && !onStop) onSubmit(text.trim(), chosen);
  };
  const submitOnEnter = (event: KeyboardEvent) => {
    if (event.key !== "Enter" || event.shiftKey || event.nativeEvent.isComposing) return;
    event.preventDefault();
    submit();
  };

  return (
    <form onSubmit={submit} className="mt-3 mb-8 lg:mb-9">
      <h1 className="sr-only">Ask the contracts</h1>
      <textarea
        aria-label="Your question"
        aria-describedby={helpId}
        value={text}
        maxLength={MAX_LENGTH}
        rows={2}
        spellCheck={false}
        placeholder="Ask something about the contracts"
        onChange={(event) => setText(event.target.value)}
        onKeyDown={submitOnEnter}
        className="field-sizing-content -mx-2 block w-[calc(100%+1rem)] resize-none rounded-md border-0 bg-transparent px-2 py-1 font-serif text-xl font-medium tracking-[-0.012em] transition-colors placeholder:text-ink-soft hover:bg-raised focus:bg-raised focus-visible:outline-offset-0 lg:text-2xl"
      />
      <div className="mt-4 flex items-center gap-3">
        {onStop ? (
          // The keys keep these two apart. With one shared element, the click on Stop would
          // end on a submit button and ask the question again.
          <Button key="stop" onClick={onStop}>
            <StopIcon />
            Stop
          </Button>
        ) : (
          <Button key="ask" type="submit" look="primary" disabled={!isAskable}>
            {mode === "answer" ? "Ask" : "Find passages"}
          </Button>
        )}
        <label className="flex min-w-0 items-center gap-2 text-sm text-ink-soft">
          in
          <select
            value={chosen}
            onChange={(event) => setChosen(event.target.value)}
            className="field-sizing-content min-h-10 max-w-64 min-w-0 truncate rounded-md bg-transparent pr-1 font-medium text-ink hover:text-pen"
          >
            <option value="">all {contracts.length} contracts</option>
            {contracts.map((contract) => (
              <option key={contract.id} value={contract.id}>
                {contract.title}
              </option>
            ))}
          </select>
        </label>
      </div>
      {/* Two lines are kept free on a phone, because the text gets longer once the API answers. */}
      <p id={helpId} className="mt-2 min-h-[2lh] text-xs text-ink-soft lg:min-h-0">
        {help}
      </p>
    </form>
  );
}
