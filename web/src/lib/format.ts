const dates = new Intl.DateTimeFormat("en-GB", {
  day: "numeric",
  month: "long",
  year: "numeric",
  timeZone: "UTC",
});
const times = new Intl.DateTimeFormat("en-GB", { dateStyle: "medium", timeStyle: "short" });

/** In UTC, so that the server and the browser write the same text. */
export const formatDate = (iso: string) => dates.format(new Date(iso));

/** In the visitor's own time zone. Only for text that the server does not render. */
export const formatDateTime = (iso: string) => times.format(new Date(iso));

export const formatSeconds = (ms: number) => `${(ms / 1000).toFixed(1)} s`;

export const formatUsd = (usd: number) => `$${usd.toFixed(3)}`;

export const formatPercent = (share: number) => `${Math.round(share * 100)}%`;

export const plural = (count: number, one: string, many = `${one}s`) =>
  `${count} ${count === 1 ? one : many}`;
