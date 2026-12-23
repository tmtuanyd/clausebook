"use client";

import { useState } from "react";

import { formatPercent } from "@/lib/format";

import type { Cutoff, RetrievalConfig } from "./results";

const cutoffs: Cutoff[] = ["1", "3", "5", "8"];

/** Every configuration that was tried, with the held-out result drawn as a bar. */
export function RetrievalTable({ configs }: { configs: RetrievalConfig[] }) {
  const [cutoff, setCutoff] = useState<Cutoff>("8");
  return (
    <div>
      <fieldset className="mb-4 flex flex-wrap items-center gap-x-4 gap-y-2 text-sm">
        <legend className="float-left mr-1 text-ink-soft">Passages looked at</legend>
        {cutoffs.map((value) => (
          <label
            key={value}
            className="relative grid min-h-9 min-w-9 place-items-center rounded-md font-semibold tabular-nums transition-colors hover:bg-raised has-checked:bg-ink has-checked:text-paper has-focus-visible:outline-2 has-focus-visible:outline-offset-2 has-focus-visible:outline-pen"
          >
            <input
              type="radio"
              name="cutoff"
              value={value}
              checked={value === cutoff}
              onChange={() => setCutoff(value)}
              className="absolute inset-0 cursor-pointer opacity-0"
            />
            {value}
          </label>
        ))}
      </fieldset>
      <table className="w-full text-left text-sm">
        <caption className="sr-only">
          Share of the expert passages found among the first {cutoff} results
        </caption>
        <thead className="text-xs text-ink-soft">
          <tr className="border-b border-rule-strong align-bottom">
            <th scope="col" className="py-2 pr-4 font-medium">
              Search
            </th>
            <th scope="col" className="w-[38%] py-2 pr-4 font-medium max-sm:w-[34%]">
              Found, held-out contracts
            </th>
            <th scope="col" className="py-2 pr-4 text-right font-medium max-sm:hidden">
              Development
            </th>
            <th scope="col" className="py-2 text-right font-medium">
              Median time
            </th>
          </tr>
        </thead>
        <tbody>
          {configs.map((config) => {
            const share = config.recall.test[cutoff];
            return (
              <tr key={config.name} className="border-b border-rule">
                <th
                  scope="row"
                  className={`py-2.5 pr-4 ${config.used_by_app ? "font-semibold" : "font-normal"}`}
                >
                  {config.name}
                  {config.used_by_app && (
                    <span className="block text-xs font-normal text-ink-soft">Used by the app</span>
                  )}
                </th>
                <td className="py-2.5 pr-4">
                  <span className="flex items-center gap-3">
                    <span className="h-3 flex-1 max-sm:hidden">
                      <span
                        className={`block h-full rounded-r-sm transition-[width] duration-300 ease-settle ${
                          config.used_by_app ? "bg-ink" : "bg-rule-strong"
                        }`}
                        style={{ width: `${share * 100}%` }}
                      />
                    </span>
                    <span
                      className={`w-10 text-right tabular-nums ${config.used_by_app ? "font-semibold" : ""}`}
                    >
                      {formatPercent(share)}
                    </span>
                  </span>
                </td>
                <td className="py-2.5 pr-4 text-right text-ink-soft tabular-nums max-sm:hidden">
                  {formatPercent(config.recall.dev[cutoff])}
                </td>
                <td className="py-2.5 text-right text-ink-soft tabular-nums">
                  {Math.round(config.latency_ms.p50)} ms
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
