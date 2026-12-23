import type { Metadata } from "next";
import { Suspense } from "react";

import type { ReviewTable } from "@/api/types";
import { RecordedReview, ReviewPage } from "@/features/review/review-page";
import recorded from "@/generated/data/review.json";

export const metadata: Metadata = {
  title: "Review table",
  description: "Eight questions read from twenty contracts, each finding with its quote.",
};

export default function Page() {
  const table = recorded as ReviewTable;
  return (
    <Suspense fallback={<RecordedReview recorded={table} />}>
      <ReviewPage recorded={table} />
    </Suspense>
  );
}
