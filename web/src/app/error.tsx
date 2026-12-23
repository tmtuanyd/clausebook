"use client";

import { Button } from "@/components/button";

export default function ErrorPage({ reset }: { error: Error; reset: () => void }) {
  return (
    <div className="m-auto max-w-md px-5 py-20 text-center">
      <h1 className="font-serif text-xl font-semibold">This page stopped working</h1>
      <p className="mt-2 mb-5 text-ink-soft">
        Nothing you saved is lost. Try again, and reload the page if that does not help.
      </p>
      <Button look="primary" onClick={reset}>
        Try again
      </Button>
    </div>
  );
}
