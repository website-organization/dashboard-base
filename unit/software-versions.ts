import { strict as assert } from "node:assert";
import { addSoftwareVersion, nativeVersions, validRelease } from "../browser/software-versions";
import type { SoftwareVersion } from "../browser/software-versions";
import { example } from "./frontend";

export async function softwareReleaseValues(): Promise<void> {
  const values: [unknown, boolean][] = [
    ["a".repeat(40), true],
    ["0".repeat(40), true],
    ["local", true],
    [undefined, false],
    [null, false],
    [true, false],
    [1, false],
    [[], false],
    [{}, false],
    ["", false],
    ["a".repeat(39), false],
    ["a".repeat(41), false],
    ["A".repeat(40), false],
    ["g".repeat(40), false],
    ["local\n", false],
    ["local\r\n", false],
    ["a".repeat(40) + "\n", false],
    ["a".repeat(39) + "\n", false],
  ];
  for (const [value, accepted] of values) {
    await example(`Software-Release ${JSON.stringify(value)}: ${accepted ? "gültig" : "ungültig"}`, () => {
      assert.equal(validRelease(value), accepted);
    });
  }
}

export async function softwareVersionSnapshots(): Promise<void> {
  const previous = process.env.DASHBOARD_RELEASE;
  try {
    for (const release of [undefined, "a".repeat(40), "local", "invalid", "local\n"]) {
      await example(`Native tatsächliche Laufzeitversion ${String(release)}`, () => {
        if (release === undefined) delete process.env.DASHBOARD_RELEASE;
        else process.env.DASHBOARD_RELEASE = release;
        const expected = release === undefined ? "local" : release;
        assert.deepEqual(nativeVersions(), ["invalid", "local\n"].includes(expected) ? [] : [{ component: "browser", release: expected }]);
      });
    }
  } finally {
    if (previous === undefined) delete process.env.DASHBOARD_RELEASE;
    else process.env.DASHBOARD_RELEASE = previous;
  }
  const versions: SoftwareVersion[] = [{ component: "admin", release: "a".repeat(40) }];
  for (const invalid of [null, true, "unknown", "a".repeat(40) + "\n"]) {
    await example(`Unbekannte Seitennachweise ${JSON.stringify(invalid)} nicht erfinden`, () => {
      assert.equal(addSoftwareVersion(versions, "admin", invalid), versions);
    });
  }
  await example("Gleiche Version deduplizieren; tatsächlichen Wechsel und andere Oberfläche erhalten", () => {
    assert.equal(addSoftwareVersion(versions, "admin", "a".repeat(40)), versions);
    const changed = addSoftwareVersion(versions, "admin", "b".repeat(40));
    const combined = addSoftwareVersion(changed, "freelancer", "a".repeat(40));
    assert.deepEqual(combined, [versions[0], { component: "admin", release: "b".repeat(40) }, { component: "freelancer", release: "a".repeat(40) }]);
    assert.deepEqual(versions, [{ component: "admin", release: "a".repeat(40) }]);
  });
}
