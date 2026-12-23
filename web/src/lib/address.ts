/** Set or remove one parameter without loading anything. */
export function changeAddress(change: Record<string, string | null>, mode: "push" | "replace") {
  const params = new URLSearchParams(window.location.search);
  for (const [name, value] of Object.entries(change)) {
    if (value) params.set(name, value);
    else params.delete(name);
  }
  const address = params.size > 0 ? `?${params}` : window.location.pathname;
  if (mode === "push") window.history.pushState(null, "", address);
  else window.history.replaceState(null, "", address);
}
