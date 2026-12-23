"use client";

import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useSearchParams } from "next/navigation";
import { type ComponentProps, type ReactNode, useCallback } from "react";

import { ApiError } from "@/api/client";
import { answerQuery, capabilitiesQuery, contractsQuery, searchQuery } from "@/api/queries";
import type { Answer, Capabilities } from "@/api/types";
import { Button } from "@/components/button";
import { Notice } from "@/components/notice";
import { Workspace } from "@/features/reader/workspace";
import { changeAddress } from "@/lib/address";
import { preparedContracts } from "@/lib/contracts";
import { plural } from "@/lib/format";

import { AnswerSheet } from "./answer-sheet";
import { asPartial, type LiveAnswer, type PartialAnswer } from "./answer-state";
import { PassageList } from "./passage-list";
import { type PreparedQuestion, PreparedQuestions } from "./prepared-questions";
import { Provenance } from "./provenance";
import { type AskMode, QuestionForm } from "./question-form";
import { useLiveAnswer } from "./use-live-answer";
import { useSource } from "./use-source";
import { type AskView, suggestsSearch, viewFrom } from "./view";

interface AskPageProps {
  firstAnswer: Answer;
  questions: PreparedQuestion[];
}

export function AskPage(props: AskPageProps) {
  const view = viewFrom(useSearchParams(), props.firstAnswer.id);
  return <AskScreen {...props} view={view} />;
}

/**
 * The first prepared answer, for the HTML that is built in advance. It uses no queries,
 * because those read the current time.
 */
export function FirstAnswer({ firstAnswer, questions }: AskPageProps) {
  const answer = asPartial(firstAnswer);
  return (
    <Workspace {...noSource}>
      <Column>
        <PreparedQuestions questions={questions} currentId={firstAnswer.id} />
        <QuestionForm
          question={firstAnswer.question}
          scope=""
          contracts={preparedContracts}
          mode="answer"
          help={helpFor(undefined, null)}
          onSubmit={doNothing}
          onStop={null}
        />
        <AnswerSheet answer={answer} isWriting={false} activeId="1.1" onSelect={doNothing} />
        <Provenance answer={firstAnswer} />
        <PassageDetails passages={answer.passages} activeId={null} onSelect={doNothing} />
      </Column>
    </Workspace>
  );
}

const doNothing = () => undefined;

const noSource = {
  target: null,
  marks: [],
  activeId: null,
  onSelect: doNothing,
  pinned: null,
  isSheetOpen: false,
  onCloseSheet: doNothing,
};

const nothing: PartialAnswer = {
  question: "",
  scope: [],
  searched: [],
  passages: [],
  statements: [],
  withheld: [],
  missing: [],
  draft: "",
};

function AskScreen({ firstAnswer, questions, view }: AskPageProps & { view: AskView }) {
  const client = useQueryClient();
  const capabilities = useQuery(capabilitiesQuery);
  const contracts = useQuery(contractsQuery).data ?? preparedContracts;
  const mode = modeFor(capabilities.data, capabilities.isError);

  const saved = useQuery({
    ...answerQuery(view.answer ?? { kind: "recorded", id: "" }),
    initialData: view.answer?.id === firstAnswer.id ? firstAnswer : undefined,
    enabled: view.search === null && view.answer !== null,
  });
  const search = useQuery({
    ...searchQuery(view.search ?? "", view.scope ? [view.scope] : []),
    enabled: view.search !== null,
  });

  const keepAnswer = useCallback(
    (answer: Answer) => {
      client.setQueryData(answerQuery({ kind: "saved", id: answer.id }).queryKey, answer);
      const [scope = null] = answer.scope;
      changeAddress({ a: answer.id, in: scope, q: null, find: null }, "push");
    },
    [client],
  );
  const address = `${view.answer?.kind} ${view.answer?.id} ${view.search}`;
  const { live, ask, stop } = useLiveAnswer(address, keepAnswer);

  const isLive = live.status !== "idle";
  const isWriting = live.status === "searching" || live.status === "writing";
  const answer = view.search === null ? saved.data : undefined;
  const isBlank = view.search === null && view.answer === null;
  const shown = isLive
    ? live
    : answer
      ? asPartial(answer)
      : { ...nothing, searched: isBlank ? [view.scope] : [], ...search.data };
  const source = useSource(shown, view.selected, contracts);

  const findPassages = (question: string, scope: string) =>
    changeAddress({ find: question, in: scope, a: null, q: null, c: null }, "push");
  const submit = (question: string, scope: string) => {
    if (mode === "search") return findPassages(question, scope);
    changeAddress({ c: null }, "replace");
    void ask(question, scope ? [scope] : []).finally(() => {
      // The number of questions left has changed.
      void client.invalidateQueries({ queryKey: capabilitiesQuery.queryKey });
    });
  };

  const prepared = questions.find(({ id }) => id === view.answer?.id);
  const question = isLive
    ? live.question
    : (view.search ?? prepared?.question ?? answer?.question ?? "");
  const isPrepared = !isLive && view.search === null && view.answer?.kind === "recorded";

  return (
    <Workspace
      target={source.target}
      marks={source.marks}
      activeId={source.activeId}
      onSelect={source.select}
      isSheetOpen={source.isSheetOpen}
      onCloseSheet={source.closeSheet}
      pinned={
        source.active && (
          <p className="font-serif text-base">
            <span className="mr-2 rounded-sm bg-marker px-1.5 font-semibold text-on-marker">
              {source.active.number}
            </span>
            {source.active.text}
          </p>
        )
      }
    >
      <Column>
        <PreparedQuestions
          questions={questions}
          currentId={isPrepared && prepared ? prepared.id : null}
        />
        <QuestionForm
          // A new question resets the field to its text.
          key={question}
          question={question}
          scope={isLive || answer ? (shown.scope[0] ?? "") : view.scope}
          contracts={contracts}
          mode={mode}
          help={helpFor(capabilities.data, capabilities.error)}
          onSubmit={submit}
          onStop={isWriting ? stop : null}
        />
        <LiveStatus live={live} onSearch={() => findPassages(question, view.scope)} />
        {isLive || answer ? (
          <AnswerSheet
            answer={shown}
            isWriting={isWriting}
            activeId={source.activeId}
            onSelect={source.select}
          />
        ) : view.search !== null ? (
          <SearchResult
            isLoading={search.isPending}
            error={search.error}
            passages={shown.passages}
            activeId={source.activeId}
            onSelect={source.select}
          />
        ) : isBlank ? (
          <p className="text-sm text-ink-soft">
            Ask, for example, how the contract ends, who carries which risk, or what has to be paid.
          </p>
        ) : saved.isError ? (
          <Notice tone="problem" title="This answer cannot be shown">
            {saved.error instanceof ApiError && saved.error.code === "not_found"
              ? "The link is wrong, or the answer was about an upload that has since been deleted. Choose a prepared question above, or ask your own."
              : saved.error.message}
          </Notice>
        ) : (
          <LoadingAnswer />
        )}
        {!isLive && answer && <Provenance answer={answer} />}
        {(answer || isLive) && shown.passages.length > 0 && (
          <PassageDetails
            passages={shown.passages}
            activeId={source.activeId}
            onSelect={source.select}
          />
        )}
      </Column>
    </Workspace>
  );
}

function Column({ children }: { children: ReactNode }) {
  return (
    <div className="mx-auto flex max-w-[44rem] flex-col px-5 pt-5 pb-16 lg:px-10 lg:pt-7">
      {children}
    </div>
  );
}

function PassageDetails(props: ComponentProps<typeof PassageList>) {
  return (
    <details
      // Open from the start if the address points at a passage.
      open={props.activeId?.startsWith("p") || undefined}
      className="mt-4 text-sm"
    >
      <summary className="min-h-10 content-center font-semibold text-pen hover:underline">
        The {props.passages.length} passages the model was given
      </summary>
      <PassageList {...props} />
    </details>
  );
}

function modeFor(capabilities: Capabilities | undefined, isError: boolean): AskMode {
  if (isError) return "offline";
  return capabilities?.answers === false ? "search" : "answer";
}

function helpFor(capabilities: Capabilities | undefined, error: Error | null): string {
  if (error) return `New questions are off. ${error.message}`;
  if (!capabilities) return "Change the question to ask your own.";
  if (!capabilities.answers) {
    return "No model is connected to this copy, so a new question finds the matching passages and does not write an answer. The prepared answers were recorded from real runs.";
  }
  return `Change the question to ask your own. ${plural(capabilities.questions_left, "question")} left today.`;
}

function LiveStatus({ live, onSearch }: { live: LiveAnswer; onSearch: () => void }) {
  return (
    <div className="-mt-3 mb-6 empty:m-0" aria-live="polite">
      {live.status === "searching" && (
        <p className="text-sm text-ink-soft">Searching the contracts</p>
      )}
      {live.status === "writing" && (
        <p className="text-sm text-ink-soft">
          Writing from {plural(live.passages.length, "passage")} in{" "}
          {plural(live.searched.length, "contract")}. Grey text is not checked yet.
        </p>
      )}
      {live.status === "stopped" && (
        <Notice title="Stopped">
          {live.statements.length > 0
            ? "The statements below were already checked. The rest was not written."
            : "Nothing had been checked yet, so there is nothing to show."}
        </Notice>
      )}
      {live.status === "failed" && (
        <Notice tone="problem" title={live.error.message}>
          {suggestsSearch(live.error.code) && (
            <Button look="quiet" className="-ml-4" onClick={onSearch}>
              Find the passages without an answer
            </Button>
          )}
        </Notice>
      )}
    </div>
  );
}

function SearchResult({
  isLoading,
  error,
  passages,
  activeId,
  onSelect,
}: {
  isLoading: boolean;
  error: Error | null;
  passages: PartialAnswer["passages"];
  activeId: string | null;
  onSelect: (id: string) => void;
}) {
  if (isLoading) return <LoadingAnswer />;
  if (error) return <Notice tone="problem" title={error.message} />;
  if (passages.length === 0) {
    return <Notice title="No passage matches">Try other words, or search all contracts.</Notice>;
  }
  return (
    <section>
      <h2 className="font-serif text-lg font-semibold">
        {plural(passages.length, "matching passage")}
      </h2>
      <p className="mt-1 mb-2 text-sm text-ink-soft">
        These come from the search alone. No model has read them.
      </p>
      <PassageList passages={passages} activeId={activeId} onSelect={onSelect} />
    </section>
  );
}

function LoadingAnswer() {
  return (
    <div className="space-y-4 pl-11" aria-busy="true">
      <span className="sr-only">Loading</span>
      {["w-full", "w-4/5", "w-11/12", "w-3/5"].map((width) => (
        <div key={width} className={`h-3 animate-wait rounded-full bg-rule ${width}`} />
      ))}
    </div>
  );
}
