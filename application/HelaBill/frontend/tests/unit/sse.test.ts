import { describe, expect, it } from "vitest";
import { SseParser, readSse } from "@/api/sse";
import type { SseEvent } from "@/api/sse";

describe("SseParser", () => {
  it("parses complete events", () => {
    const parser = new SseParser();
    const events = parser.push(
      'event: token\ndata: {"text":"Hel"}\n\nevent: token\ndata: {"text":"lo"}\n\n',
    );
    expect(events).toEqual([
      { event: "token", data: '{"text":"Hel"}' },
      { event: "token", data: '{"text":"lo"}' },
    ]);
  });

  it("buffers events split across chunks", () => {
    const parser = new SseParser();
    expect(parser.push("event: done\nda")).toEqual([]);
    expect(parser.push('ta: {"message_id":1}\n')).toEqual([]);
    expect(parser.push("\n")).toEqual([{ event: "done", data: '{"message_id":1}' }]);
  });

  it("joins multi-line data, ignores comments and handles CRLF", () => {
    const parser = new SseParser();
    const events = parser.push(
      ": keep-alive\r\nevent: citation\r\ndata: line1\r\ndata: line2\r\n\r\n",
    );
    expect(events).toEqual([{ event: "citation", data: "line1\nline2" }]);
  });

  it("defaults the event name to message and flushes a trailing event", () => {
    const parser = new SseParser();
    expect(parser.push("data: hi")).toEqual([]);
    expect(parser.end()).toEqual([{ event: "message", data: "hi" }]);
  });
});

describe("readSse", () => {
  it("reads a streaming Response body", async () => {
    const encoder = new TextEncoder();
    const body = new ReadableStream<Uint8Array>({
      start(controller) {
        controller.enqueue(encoder.encode('event: tool\ndata: {"name":"calculate"}\n\nevent: tok'));
        controller.enqueue(encoder.encode('en\ndata: {"text":"Rs"}\n\n'));
        controller.close();
      },
    });
    const seen: SseEvent[] = [];
    await readSse(new Response(body), (e) => seen.push(e));
    expect(seen.map((e) => e.event)).toEqual(["tool", "token"]);
  });
});
