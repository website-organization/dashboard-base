import { strict as assert } from "node:assert";
import { request, ApiError } from "../frontends/admin/generated/runtime";
import { example } from "./frontend";

export async function clientBodies(): Promise<void> {
  const original = globalThis.fetch;
  try {
    for (const body of [
      undefined,
      null,
      { value: 1 },
      { test_ids: new Set(["one", "two", "one"]) },
      { nested: { ids: new Set(["x"]) } },
      new FormData(),
    ]) {
      await example(`JSON/FormData: ${body instanceof FormData ? "FormData" : body === undefined ? "undefined" : JSON.stringify(body)}`, async () => {
        globalThis.fetch = (url, options) => {
          assert.equal(url, "https://own.example.invalid/api?search=a%26b");
          assert.equal(options?.credentials, "same-origin");
          assert.deepEqual(options?.headers, {
            Extra: "test",
            Authorization: "own-authorization",
            "X-CSRF-Token": "own-csrf",
            ...(body !== undefined && !(body instanceof FormData) ? { "Content-Type": "application/json" } : {}),
          });
          if (body instanceof FormData) assert.equal(options?.body, body);
          else if (body === undefined) assert.equal(options?.body, undefined);
          else {
            const serialized = options?.body;
            assert(typeof serialized === "string");
            const actual: unknown = JSON.parse(serialized);
            const expected: unknown = JSON.parse(JSON.stringify(body, (_key, value: unknown) => (value instanceof Set ? [...value] : value)));
            assert.deepEqual(actual, expected);
            if (typeof actual === "object" && actual !== null && "test_ids" in actual) assert.deepEqual(actual.test_ids, ["one", "two"]);
          }
          return Promise.resolve(new Response("{}", { headers: { "Content-Type": "application/json" } }));
        };
        await request(
          { baseUrl: "https://own.example.invalid", csrfToken: () => "own-csrf", authorization: () => "own-authorization" },
          "/api",
          "POST",
          new URLSearchParams({ search: "a&b" }),
          body,
          { Extra: "test" },
        );
      });
    }
  } finally {
    globalThis.fetch = original;
  }
}

export async function clientResponses(): Promise<void> {
  const original = globalThis.fetch;
  try {
    for (const [type, content] of [
      ["application/json", '{"value":1}'],
      ["text/html; charset=utf-8", "<p>own</p>"],
      ["application/pdf", "own-pdf"],
      ["image/png", "own-png"],
      ["application/octet-stream", "own-bytes"],
    ]) {
      await example(`Antworttyp ${type}`, async () => {
        globalThis.fetch = () => Promise.resolve(new Response(content, { headers: { "Content-Type": type } }));
        const result = await request<unknown>({}, "/api", "GET", new URLSearchParams());
        if (type.startsWith("text/")) assert.equal(result, content);
        else if (type === "application/json") assert.deepEqual(result, { value: 1 });
        else {
          assert(result instanceof Blob);
          assert.equal(await result.text(), content);
        }
      });
    }
    await example("Leere 204-Antwort", async () => {
      globalThis.fetch = () => Promise.resolve(new Response(null, { status: 204 }));
      assert.equal(await request({}, "/api", "DELETE", new URLSearchParams()), undefined);
    });
    for (const content of ['{"message":"Eigener Fehler"}', "not-json", '{"message":123}']) {
      await example(`Fehlerantwort ${content}`, async () => {
        globalThis.fetch = () => Promise.resolve(new Response(content, { status: 403 }));
        await assert.rejects(
          () => request({}, "/api", "POST", new URLSearchParams()),
          (error: unknown) =>
            error instanceof ApiError &&
            error.status === 403 &&
            error.message === (content.includes("Eigener") ? "Eigener Fehler" : "Anfrage fehlgeschlagen (403)."),
        );
      });
    }
  } finally {
    globalThis.fetch = original;
  }
}
