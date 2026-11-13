import { strict as assert } from "node:assert";
import { browserTask, type BrowserTask } from "../browser/protocol";
import { updateImageName, updateMarker } from "../browser/update-content";
import { example } from "./frontend";

export async function interactiveUpdateCycles(): Promise<void> {
  const current: BrowserTask = {
    id: "a".repeat(32),
    runId: "b".repeat(32),
    caseId: 1,
    slug: "target-mock-site-03",
    operation: "update",
    customerCode: "OwnCode001",
    reviewToken: null,
    version: "10:" + "c".repeat(40) + ":1",
    expiresAt: new Date(Date.now() + 30_000).toISOString(),
  };
  await example("Drei echte Änderungsrunden erhalten getrennte Bildnamen und sichtbare Marker", () => {
    const rounds = [10, 11, 12].map((build) => ({ ...current, version: `${build}:${"c".repeat(40)}:1` }));
    assert.equal(new Set(rounds.map(updateImageName)).size, 3);
    assert.equal(new Set(rounds.map(updateMarker)).size, 3);
    for (const task of rounds) {
      assert.equal(browserTask(task, task.id), task);
      assert.equal(updateImageName(task), `mock-update-03-bbbbbb-${task.version.split(":")[0]}.png`);
    }
  });
  await example("Die beiden bisherigen Mock-Abläufe behalten ihre vorhandenen Marker und Bildnamen", () => {
    for (const slug of ["target-mock-site-01", "target-mock-site-02"] as const) {
      const task = { ...current, slug };
      assert.equal(updateImageName(task), `mock-update-${slug.slice(-2)}-bbbbbb.png`);
      assert.equal(updateMarker(task), `Mock-Update ${slug.slice(-2)} bbbbbb`);
    }
  });
  await example("Nur die feste dritte Mockwebsite und der versionsgebundene Prüfzugang werden akzeptiert", () => {
    const review = { ...current, operation: "review", reviewToken: "d".repeat(64) };
    assert.equal(browserTask(review, current.id), review);
    assert.throws(() => browserTask({ ...current, slug: "target-mock-site-04" }, current.id), /TASK_SCOPE/);
    assert.throws(() => browserTask({ ...review, reviewToken: null }, current.id), /TASK_REVIEW_SCOPE/);
    assert.throws(() => browserTask({ ...current, otherCycle: 4 }, current.id), /TASK_FIELDS/);
  });
}
