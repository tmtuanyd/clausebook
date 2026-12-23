/**
 * Server-sent events from a `fetch` response. The browser's own EventSource can
 * only send GET requests, and asking a question is a POST.
 */
export class EventDecoder {
  private buffer = "";

  /** Take the next piece of text and return the data of every event that is now complete. */
  push(text: string): string[] {
    this.buffer += text;
    const blocks = this.buffer.split(/\r?\n\r?\n/);
    this.buffer = blocks.pop() ?? "";
    return blocks.map(dataOf).filter((data) => data !== "");
  }
}

function dataOf(block: string): string {
  return block
    .split(/\r?\n/)
    .filter((line) => line.startsWith("data:"))
    .map((line) => line.slice(5).replace(/^ /, ""))
    .join("\n");
}

export async function* readEvents(body: ReadableStream<Uint8Array>): AsyncGenerator<string> {
  const decoder = new EventDecoder();
  const reader = body.getReader();
  const text = new TextDecoder();
  try {
    for (;;) {
      const { done, value } = await reader.read();
      if (done) return;
      yield* decoder.push(text.decode(value, { stream: true }));
    }
  } finally {
    // Reached when the consumer stops early as well, so the request does not stay open.
    await reader.cancel().catch(() => undefined);
  }
}
