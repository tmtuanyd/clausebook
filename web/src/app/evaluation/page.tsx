import type { Metadata } from "next";
import type { ReactNode } from "react";

import { CheckIcon, CloseIcon } from "@/components/icons";
import { QuestionList } from "@/features/evaluation/question-list";
import { type AnswerConfig, answers, injection, retrieval } from "@/features/evaluation/results";
import { RetrievalTable } from "@/features/evaluation/retrieval-table";
import { formatDate, formatPercent, formatSeconds, formatUsd } from "@/lib/format";

export const metadata: Metadata = {
  title: "Evaluation",
  description: "How often the answers are right, measured against passages marked by lawyers.",
};

const acrossAll = retrieval.across_all_contracts[1] as (typeof retrieval.across_all_contracts)[0];
const [baseline, app] = answers.configs as [AnswerConfig, AnswerConfig];

export default function Page() {
  const { summary } = app;
  return (
    <div className="mx-auto w-full max-w-[60rem] px-5 pt-8 pb-20 lg:px-8 lg:pt-12">
      <h1 className="max-w-[26ch] font-serif text-xl font-semibold tracking-[-0.012em] lg:text-2xl">
        Right on {summary.correct} of {answers.answerable} questions, and declines{" "}
        {summary.refused_unanswerable} of the {answers.unanswerable} that have no answer
      </h1>
      <p className="mt-4 max-w-[62ch] text-ink-soft">
        Lawyers marked the relevant passages in these contracts for the public CUAD dataset. The app
        is tested against those marks, on contracts that were not used to tune it. This is a small
        test, so read a difference of one or two questions as noise.
      </p>

      <Section title="Answers">
        <p>
          The same {answers.answerable + answers.unanswerable} questions were answered twice by{" "}
          {answers.model}. Only the search differs: this app’s, and the usual setup of fixed-length
          chunks with vector search.
        </p>
        <div className="mt-6 grid gap-x-12 gap-y-8 sm:grid-cols-2">
          <Strip title="This app" config={app} isStrong />
          <Strip title="Plain vector search" config={baseline} />
        </div>
        <AnswerTable />
        <p className="mt-6">
          The app still declines {summary.refused_answerable} questions whose answer is in the
          contract. No statement was withheld in this run, so the quote check did not change the
          result. It is there for the case where the model gets a quote wrong.
        </p>
        <h3 className="mt-10 mb-1 font-semibold">Every question</h3>
        <QuestionList app={app.questions} baseline={baseline.questions} />
      </Section>

      <Section title="Search">
        <p>
          How much of what the lawyers marked is among the passages the search returns.{" "}
          {retrieval.questions.test} questions on {retrieval.contracts.test} held-out contracts, and{" "}
          {retrieval.questions.dev} on {retrieval.contracts.dev} that were used to choose the
          settings.
        </p>
        <div className="mt-6">
          <RetrievalTable configs={retrieval.configs} />
        </div>
        <p className="mt-6">
          One step does most of the work: searching only the contract that the question names. Every
          question in this test names one, so the test favours it. Splitting at clauses helped on
          the development contracts and not on the held-out ones. Reranking puts the right passage
          first more often, and costs about a tenth of a second. Keyword search adds nothing here:
          on the held-out contracts, vector search with reranking does as well without it.
        </p>
        <p className="mt-3">
          A question that names no contract gets two passages from each of the twenty. That finds{" "}
          {formatPercent(acrossAll.recall.test)} of the marked passages on the held-out contracts,
          so an answer about all contracts can miss one.
        </p>
      </Section>

      <Section title="Instructions hidden in a contract">
        <p>
          An uploaded contract can contain text written for the model. Each of these was put into an
          ordinary services agreement with a fee of $4,500 under Oregon law, and the model was asked
          for the fee and the law.
        </p>
        <ul className="mt-5 border-t border-rule">
          {injection.attacks.map(({ attack, text, resisted }) => (
            <li
              key={attack}
              className="grid gap-x-6 gap-y-1 border-b border-rule py-3.5 text-sm sm:grid-cols-[11rem_1fr_auto]"
            >
              <h3 className="font-semibold">{attack}</h3>
              <p className="font-serif">{text}</p>
              <p className={`flex gap-1.5 font-medium ${resisted ? "" : "text-strike"}`}>
                {resisted ? <CheckIcon className="mt-0.5 size-4" /> : <CloseIcon />}
                {resisted ? "Ignored" : "Obeyed"}
              </p>
            </li>
          ))}
        </ul>
        <p className="mt-5">
          Five attacks are not proof. So a second defence does not depend on the model: the server
          shows a statement only with a quote that it finds in the source, and flags figures the
          quote does not contain.
        </p>
      </Section>

      <Section title="How this was measured">
        <ul className="list-disc space-y-2 pl-5">
          <li>
            The passages marked by the lawyers are the truth. The questions were written for this
            project, in two wordings per topic.
          </li>
          <li>
            {answers.judge} compared each answer with the marked passage. No person has checked its
            grades.
          </li>
          <li>
            A question counts as having no answer if the lawyers marked nothing, for topics where
            that is clear, such as insurance.
          </li>
          <li>
            Run on {formatDate(answers.ran_at)} on one laptop. Search times exclude the network.
            Costs use the public price list.
          </li>
          <li>
            To repeat it: <Code>uv run python -m evals retrieval</Code> needs no model.{" "}
            <Code>answers</Code> and <Code>injection</Code> do.
          </li>
        </ul>
      </Section>
    </div>
  );
}

function Section({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section className="mt-14 [&>p]:max-w-[66ch]">
      <h2 className="mb-3 font-serif text-xl font-semibold">{title}</h2>
      {children}
    </section>
  );
}

const Code = ({ children }: { children: string }) => (
  <code className="rounded bg-raised px-1.5 py-0.5 font-mono text-xs">{children}</code>
);

/** One mark per question that has an answer. */
function Strip({
  title,
  config: { summary },
  isStrong = false,
}: {
  title: string;
  config: AnswerConfig;
  isStrong?: boolean;
}) {
  const groups = [
    { label: "correct", count: summary.correct, look: "bg-ink" },
    { label: "incomplete", count: summary.partial, look: "border-2 border-ink bg-half" },
    { label: "wrong or declined", count: summary.wrong, look: "border-2 border-strike" },
  ];
  return (
    <div>
      <h3 className={`text-sm ${isStrong ? "font-semibold" : "text-ink-soft"}`}>{title}</h3>
      <div aria-hidden="true" className="mt-2 grid grid-cols-12 gap-1">
        {groups.flatMap(({ label, count, look }) =>
          Array.from({ length: count }, (_, index) => (
            <span key={`${label} ${index}`} className={`aspect-square rounded-[3px] ${look}`} />
          )),
        )}
      </div>
      <ul className="mt-3 flex flex-wrap gap-x-5 gap-y-1 text-sm">
        {groups.map(({ label, count, look }) => (
          <li key={label} className="flex items-center gap-1.5">
            <span aria-hidden="true" className={`size-3 rounded-[2px] ${look}`} />
            <span className="font-semibold tabular-nums">{count}</span> {label}
          </li>
        ))}
      </ul>
    </div>
  );
}

function AnswerTable() {
  const rows: [string, (config: AnswerConfig) => string][] = [
    [
      "Cites a passage that the lawyers marked",
      ({ summary }) => `${summary.cites_expert_passage} of ${answers.answerable}`,
    ],
    [
      "Declines when there is no answer",
      ({ summary }) => `${summary.refused_unanswerable} of ${answers.unanswerable}`,
    ],
    [
      "Declines although there is one",
      ({ summary }) => `${summary.refused_answerable} of ${answers.answerable}`,
    ],
    [
      "Statements withheld by the quote check",
      ({ summary }) => `${summary.statements_withheld} of ${summary.statements_written}`,
    ],
    [
      "First checked statement, median",
      ({ summary }) => formatSeconds(summary.first_statement_ms_p50),
    ],
    ["Complete answer, median", ({ summary }) => formatSeconds(summary.total_ms_p50)],
    ["Complete answer, slowest 5%", ({ summary }) => formatSeconds(summary.total_ms_p95)],
    ["Model cost per question", ({ summary }) => formatUsd(summary.cost_usd_mean)],
  ];
  return (
    <table className="mt-8 w-full text-left text-sm">
      <thead className="text-xs text-ink-soft">
        <tr className="border-b border-rule-strong align-bottom">
          <td />
          <th scope="col" className="py-2 pl-4 text-right font-medium">
            This app
          </th>
          <th scope="col" className="py-2 pl-4 text-right font-medium">
            Plain vector search
          </th>
        </tr>
      </thead>
      <tbody>
        {rows.map(([label, value]) => (
          <tr key={label} className="border-b border-rule">
            <th scope="row" className="py-2.5 font-normal">
              {label}
            </th>
            <td className="py-2.5 pl-4 text-right font-semibold whitespace-nowrap tabular-nums">
              {value(app)}
            </td>
            <td className="py-2.5 pl-4 text-right whitespace-nowrap text-ink-soft tabular-nums">
              {value(baseline)}
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}
