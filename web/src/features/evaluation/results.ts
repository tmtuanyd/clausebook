/** The files that `python -m evals` writes to data/evals. They are shown as they are. */
import answersJson from "@/generated/data/eval-answers.json";
import injectionJson from "@/generated/data/eval-injection.json";
import retrievalJson from "@/generated/data/eval-retrieval.json";

export type Cutoff = "1" | "3" | "5" | "8";

export interface RetrievalConfig {
  name: string;
  used_by_app: boolean;
  recall: Record<"dev" | "test", Record<Cutoff, number>>;
  latency_ms: { p50: number; p95: number };
}

export type Grade = "correct" | "partial" | "wrong";

export interface GradedQuestion {
  question: string;
  topic: string;
  answerable: boolean;
  answer: string;
  refused: boolean;
  cites_expert_passage: boolean | null;
  grade: Grade | null;
  grade_reason: string | null;
}

export interface AnswerConfig {
  name: string;
  used_by_app: boolean;
  summary: {
    correct: number;
    partial: number;
    wrong: number;
    cites_expert_passage: number;
    refused_unanswerable: number;
    refused_answerable: number;
    statements_written: number;
    statements_withheld: number;
    first_statement_ms_p50: number;
    total_ms_p50: number;
    total_ms_p95: number;
    cost_usd_mean: number;
  };
  questions: GradedQuestion[];
}

export const retrieval = retrievalJson as Omit<typeof retrievalJson, "configs"> & {
  configs: RetrievalConfig[];
};
export const answers = answersJson as Omit<typeof answersJson, "configs"> & {
  configs: AnswerConfig[];
};
export const injection = injectionJson;

/** One word for how the app did on a question, whether or not it had an answer. */
export function outcomeOf(question: GradedQuestion): { label: string; isGood: boolean } {
  if (!question.answerable) {
    return question.refused
      ? { label: "Declined, rightly", isGood: true }
      : { label: "Answered, but there is no answer", isGood: false };
  }
  if (question.refused) return { label: "Declined, though the answer exists", isGood: false };
  if (question.grade === "correct") return { label: "Correct", isGood: true };
  return { label: question.grade === "partial" ? "Incomplete" : "Wrong", isGood: false };
}
