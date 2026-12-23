import { describe, expect, it } from "vitest";

import { EventDecoder } from "./sse";

const stream =
  'data: {"type":"draft","text":"a"}\n\n: ping\n\nevent: x\r\ndata: one\r\ndata: two\r\n\r\ndata: cut';

describe("EventDecoder", () => {
  it.each([1, 3, 1000])("gives the same events for pieces of %i characters", (size) => {
    const decoder = new EventDecoder();
    const events: string[] = [];
    for (let start = 0; start < stream.length; start += size) {
      events.push(...decoder.push(stream.slice(start, start + size)));
    }
    expect(events).toEqual(['{"type":"draft","text":"a"}', "one\ntwo"]);
  });
});
