import { strict as assert } from "node:assert";
import { lstat, mkdtemp, readFile, rm, symlink, writeFile } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { measureLeadStep } from "../browser/lead-measurement";
import { writeLeadProgress } from "../browser/lead-progress";
import type { LeadProof } from "../browser/lead-protocol";
import type { LeadProgress } from "../browser/lead-progress";
import { example } from "./frontend";

function proof(): LeadProof {
  return { id: "a".repeat(32), jobId: 23, status: "FAILED", checkedAt: new Date().toISOString(), checks: [], steps: [], images: [], error: null };
}

export async function liveLeadMeasurement(): Promise<void> {
  await example("Bestehender Aufruf ohne Live-Reporter bleibt nutzbar", async () => {
    const value = proof();
    await measureLeadStep(value, "desktop_draft", () => Promise.resolve());
    assert.deepEqual(value.checks, ["desktop_draft"]);
    assert.equal(value.steps[0].status, "PASSED");
  });
  await example("Schrittstart vor Aktion und tatsächlicher Abschluss danach gemeldet", async () => {
    const value = proof();
    const records: { active: string | null; completed: number }[] = [];
    await measureLeadStep(
      value,
      "desktop_draft",
      () => {
        assert.deepEqual(records, [{ active: "desktop_draft", completed: 0 }]);
        return Promise.resolve();
      },
      (active) => {
        records.push({ active, completed: value.steps.length });
        return Promise.resolve();
      },
    );
    assert.deepEqual(records, [
      { active: "desktop_draft", completed: 0 },
      { active: null, completed: 1 },
    ]);
    assert.equal(value.steps[0].status, "PASSED");
    assert.ok(Number.isInteger(value.steps[0].duration_ms) && value.steps[0].duration_ms >= 0);
  });
  await example("Fehlgeschlagene Aktion bleibt Fehler und ohne erfolgreichen Prüfpunkt", async () => {
    const value = proof();
    const active: (string | null)[] = [];
    await assert.rejects(
      measureLeadStep(
        value,
        "desktop_draft",
        () => Promise.reject(new Error("OWN_ACTION_FAILURE")),
        (step) => {
          active.push(step);
          return Promise.resolve();
        },
      ),
      /OWN_ACTION_FAILURE/,
    );
    assert.deepEqual(active, ["desktop_draft", null]);
    assert.deepEqual(value.checks, []);
    assert.equal(value.steps[0].status, "FAILED");
  });
  for (const failureAt of [0, 1]) {
    await example(`Ausfall der Fortschrittsübermittlung an Position ${failureAt} wird nicht still übergangen`, async () => {
      const value = proof();
      let calls = 0;
      let actions = 0;
      await assert.rejects(
        measureLeadStep(
          value,
          "desktop_draft",
          () => {
            actions++;
            return Promise.resolve();
          },
          () => {
            return calls++ === failureAt ? Promise.reject(new Error("OWN_REPORT_FAILURE")) : Promise.resolve();
          },
        ),
        /OWN_REPORT_FAILURE/,
      );
      assert.equal(actions, failureAt);
      assert.equal(value.steps.length, failureAt);
      assert.equal(value.status, "FAILED");
    });
  }
}

export async function liveLeadProgressFiles(): Promise<void> {
  const root = await mkdtemp(join(tmpdir(), "own-native-progress-"));
  const value = proof();
  const progress: LeadProgress = { id: value.id, jobId: value.jobId, checkedAt: value.checkedAt, checks: [], steps: [], active_step: null };
  const output = join(root, value.id + ".progress");
  const temporary = output + ".partial";
  try {
    for (const mask of [0o022, 0o077]) {
      await example(`Fortschrittsdatei atomar mit exakt0640 bei Umask${mask.toString(8)} veröffentlichen`, async () => {
        const previous = process.umask(mask);
        try {
          await writeFile(temporary, "own interrupted write", { mode: 0o640 });
          await writeLeadProgress(root, value.id, progress);
          assert.deepEqual(JSON.parse(await readFile(output, "utf8")), progress);
          assert.equal((await lstat(output)).mode & 0o777, 0o640);
          await assert.rejects(lstat(temporary), { code: "ENOENT" });
        } finally {
          process.umask(previous);
        }
      });
    }
    await example("Verknüpfte Teildatei und fremde Kennungen verändern keine fremden Bytes", async () => {
      const unrelated = join(root, "own-unrelated");
      await writeFile(unrelated, "own unchanged bytes");
      await symlink(unrelated, temporary);
      await assert.rejects(writeLeadProgress(root, value.id, progress), /LEAD_PROGRESS_FILE/);
      assert.equal(await readFile(unrelated, "utf8"), "own unchanged bytes");
      await rm(temporary);
      for (const id of ["../foreign", "b".repeat(32), value.id + "extra"]) {
        await assert.rejects(writeLeadProgress(root, id, progress), /LEAD_PROGRESS_ID/);
      }
    });
    const base = Buffer.byteLength(JSON.stringify({ ...progress, checks: [""] }));
    for (const size of [8191, 8192, 8193]) {
      await example(`Tatsächliche Fortschrittsdateigröße ${size} Byte`, async () => {
        const next = { ...progress, checks: ["x".repeat(size - base)] };
        const before = await readFile(output, "utf8");
        if (size > 8192) {
          await assert.rejects(writeLeadProgress(root, value.id, next), /LEAD_PROGRESS_SIZE/);
          assert.equal(await readFile(output, "utf8"), before);
        } else {
          await writeLeadProgress(root, value.id, next);
          assert.equal((await lstat(output)).size, size);
          assert.deepEqual(JSON.parse(await readFile(output, "utf8")), next);
        }
      });
    }
  } finally {
    await rm(root, { recursive: true, force: true });
  }
}
