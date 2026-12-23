import type { ReactNode } from "react";

/** Something went wrong, or something needs to be known. Always says what to do next. */
export function Notice({
  tone = "plain",
  title,
  children,
}: {
  tone?: "plain" | "problem";
  title: string;
  children?: ReactNode;
}) {
  const isProblem = tone === "problem";
  return (
    <div
      role={isProblem ? "alert" : undefined}
      className={`rounded-lg px-4 py-3 text-sm ${isProblem ? "bg-strike-wash" : "bg-raised"}`}
    >
      <p className={`font-semibold ${isProblem ? "text-strike" : ""}`}>{title}</p>
      {children && <div className="mt-1 text-ink-soft">{children}</div>}
    </div>
  );
}
