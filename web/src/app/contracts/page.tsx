import type { Metadata } from "next";
import { Suspense } from "react";

import { ContractsPage, PreparedContracts } from "@/features/contracts/contracts-page";

export const metadata: Metadata = {
  title: "Contracts",
  description: "The prepared contracts with their clauses, and a place to add your own.",
};

export default function Page() {
  return (
    <Suspense fallback={<PreparedContracts />}>
      <ContractsPage />
    </Suspense>
  );
}
