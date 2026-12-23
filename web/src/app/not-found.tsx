import type { Metadata } from "next";
import Link from "next/link";

import { buttonClass } from "@/components/button";

export const metadata: Metadata = { title: "Page not found" };

export default function NotFound() {
  return (
    <div className="m-auto max-w-md px-5 py-20 text-center">
      <h1 className="font-serif text-xl font-semibold">Not found in the contracts, or here</h1>
      <p className="mt-2 mb-5 text-ink-soft">There is no page at this address.</p>
      <Link href="/" className={buttonClass("primary")}>
        Go to the questions
      </Link>
    </div>
  );
}
