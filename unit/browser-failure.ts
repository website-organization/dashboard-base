import { strict as assert } from "node:assert";
import { browserFailureCode } from "../browser/failure-code";
import { example } from "./frontend";

export async function browserFailureCodes(): Promise<void> {
  const values: [unknown, string | undefined][] = [
    [new Error("DOMAIN_SAVE_REJECTED"), "DOMAIN_SAVE_REJECTED"],
    [new Error("DNS_CHECK_FAILED\n\n409 !== 200\nprivate request data"), "DNS_CHECK_FAILED"],
    [new Error("DOMAIN_STATE_FAILED\r\nprivate request data"), "DOMAIN_STATE_FAILED"],
    [new Error("A".repeat(80)), "A".repeat(80)],
    [new Error("A".repeat(81)), undefined],
    [new Error("token=private-value"), undefined],
    [new Error("https://private.example/secret"), undefined],
    [new Error("CODE with private data"), undefined],
    [new Error("CODE_403"), undefined],
    [new Error(""), undefined],
    [new Error(" CODE"), undefined],
    [new Error("CODE\rprivate data"), undefined],
    [null, undefined],
    [{ message: "PRIVATE" }, undefined],
    ["PRIVATE", undefined],
  ];
  for (const [index, [error, expected]] of values.entries()) {
    await example(`Begrenzter Browserfehlercode ${index + 1}`, () => assert.equal(browserFailureCode(error), expected));
  }
  await example("Tatsächlicher Node-Assertion-Fehler erhält nur den technischen ersten Code", () => {
    let failure: unknown;
    try {
      assert.equal(409, 200, "DOMAIN_DNS_REQUEST_REJECTED");
    } catch (error) {
      failure = error;
    }
    assert.equal(browserFailureCode(failure), "DOMAIN_DNS_REQUEST_REJECTED");
  });
}
