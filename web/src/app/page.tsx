import { Suspense } from "react";

import type { Answer } from "@/api/types";
import { AskPage, FirstAnswer } from "@/features/ask/ask-page";
import firstAnswer from "@/generated/data/first-answer.json";
import questions from "@/generated/data/questions.json";

export default function Page() {
  const props = { firstAnswer: firstAnswer as Answer, questions };
  return (
    <Suspense fallback={<FirstAnswer {...props} />}>
      <AskPage {...props} />
    </Suspense>
  );
}
