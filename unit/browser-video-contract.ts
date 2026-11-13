import { strict as assert } from "node:assert";
import { browserTask } from "../browser/protocol";
import { example } from "./frontend";

export async function browserVideoContract(): Promise<void> {
  const id = "a".repeat(32);
  const legacy = {
    id,
    runId: "b".repeat(32),
    caseId: 1,
    slug: "target-mock-site-01",
    operation: "update",
    customerCode: "OwnCode001",
    reviewToken: null,
    version: "1:" + "c".repeat(40) + ":1",
    expiresAt: new Date(Date.now() + 30_000).toISOString(),
  };
  await example("Alter Browserauftrag bleibt ohne erfundene Videoanforderung unverändert", () => {
    assert.equal(browserTask(legacy, id), legacy);
    assert.equal(browserTask(legacy, id).videoRequired, undefined);
  });
  await example("Neuer Browserauftrag verlangt ausdrücklich Video", () => {
    const current = { ...legacy, videoRequired: true };
    assert.equal(browserTask(current, id), current);
    assert.equal(browserTask(current, id).videoRequired, true);
  });
  for (const value of [false, null, 0, 1, "true", undefined, [], {}]) {
    await example(`Kein stummes Abschalten durch Videoanforderung ${JSON.stringify(value)}`, () => {
      assert.throws(() => browserTask({ ...legacy, videoRequired: value }, id), /TASK_VIDEO_VERSION/);
    });
  }
  await example("Keine unbekannte zusätzliche Protokollfassung annehmen", () => {
    assert.throws(() => browserTask({ ...legacy, videoRequired: true, otherVersion: 1 }, id), /TASK_FIELDS/);
  });
  const review = { ...legacy, slug: "target-mock-site-03", operation: "review", reviewToken: "a".repeat(64) };
  const content = { texts: ["Own previous text"], images: [{ alt: "Own previous image", sha256: "c".repeat(64) }] };
  await example("Interaktive Browserprüfung verlangt auch frühere Texte und unveränderte Bilder", () => {
    assert.deepEqual(browserTask({ ...review, contentChecks: content }, id).contentChecks, content);
    assert.throws(() => browserTask({ ...legacy, contentChecks: content }, id), /CONTENT_CHECKS_SCOPE/);
  });
  for (const value of [null, [], {}, { texts: [], images: [], extra: true }, { texts: [1], images: [] }, { texts: [], images: [{}] }]) {
    await example(`Ungültige Inhaltsprüfung abweisen ${JSON.stringify(value)}`, () => {
      assert.throws(() => browserTask({ ...review, contentChecks: value }, id), /CONTENT_CHECKS_/);
    });
  }
}
