"use client";

import { useState } from "react";

import { Button } from "./button";

export function CopyBlock({ text }: { text: string }) {
  const [label, setLabel] = useState("Copy");
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(text);
      setLabel("Copied");
    } catch {
      // The browser can forbid it. The text can still be selected.
      setLabel("Select the text to copy it");
    }
    setTimeout(() => setLabel("Copy"), 2000);
  };
  return (
    <div className="rounded-lg bg-raised p-4">
      <pre
        className="scrollbar-quiet overflow-x-auto font-mono text-xs leading-relaxed"
        tabIndex={0}
      >
        {text}
      </pre>
      <Button look="quiet" className="-mb-2 -ml-4" onClick={() => void copy()}>
        <span aria-live="polite">{label}</span>
      </Button>
    </div>
  );
}
