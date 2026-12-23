"use client";

import { useCallback, useSyncExternalStore } from "react";

/** `null` on the server and during hydration, when the answer is not known. */
export function useMediaQuery(query: string): boolean | null {
  const subscribe = useCallback(
    (onChange: () => void) => {
      const list = window.matchMedia(query);
      list.addEventListener("change", onChange);
      return () => list.removeEventListener("change", onChange);
    },
    [query],
  );
  return useSyncExternalStore<boolean | null>(
    subscribe,
    () => window.matchMedia(query).matches,
    () => null,
  );
}

/** Must agree with the `lg:` breakpoint that puts the document beside the answer. */
export const useIsWide = () => useMediaQuery("(min-width: 64rem)");
