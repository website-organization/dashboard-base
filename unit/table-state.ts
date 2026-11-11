import { strict as assert } from "node:assert";
import { configureTableState, savedState, saveState } from "../frontends/admin/table-state";
import { example } from "./frontend";

export async function tableStateIsolation(): Promise<void> {
  const descriptor = Object.getOwnPropertyDescriptor(globalThis, "sessionStorage");
  const values = new Map<string, string>();
  Object.defineProperty(globalThis, "sessionStorage", {
    configurable: true,
    value: {
      getItem: (key: string) => values.get(key) ?? null,
      setItem: (key: string, value: string) => values.set(key, value),
    },
  });
  try {
    await example("Filter und Seitennummer unverändert für eigenen Admin speichern", () => {
      configureTableState(7);
      const state = { page: 3, search: "Eigene ü Suche", status: "FAILED" };
      saveState("jobs", state);
      assert.deepEqual(savedState("jobs"), state);
      assert.equal(values.get("admin:7:jobs"), JSON.stringify(state));
      assert.deepEqual(state, { page: 3, search: "Eigene ü Suche", status: "FAILED" });
    });
    await example("Andere Tabelle und anderer Admin erhalten keine fremden Filter", () => {
      assert.deepEqual(savedState("customers"), {});
      configureTableState(8);
      assert.deepEqual(savedState("jobs"), {});
      saveState("jobs", { page: 1, status: "DONE" });
      configureTableState(7);
      assert.equal(savedState("jobs").page, 3);
      assert.equal(values.size, 2);
    });
  } finally {
    if (descriptor) Object.defineProperty(globalThis, "sessionStorage", descriptor);
    else Reflect.deleteProperty(globalThis, "sessionStorage");
  }
}

export async function tableStateRecovery(): Promise<void> {
  const descriptor = Object.getOwnPropertyDescriptor(globalThis, "sessionStorage");
  let content: string | null = null;
  let failed = false;
  Object.defineProperty(globalThis, "sessionStorage", {
    configurable: true,
    value: {
      getItem: () => {
        if (failed) throw new Error("Own blocked browser storage");
        return content;
      },
      setItem: (_key: string, value: string) => {
        if (failed) throw new Error("Own full browser storage");
        content = value;
      },
    },
  });
  try {
    for (const value of [null, "{", "null", "true", "4", '"own"', "[]"]) {
      await example(`Ungültiger gespeicherter Filter ${String(value)}`, () => {
        content = value;
        assert.deepEqual(savedState("own"), {});
      });
    }
    await example("Gesperrter Browserspeicher verhindert weder Laden noch Speichern", () => {
      failed = true;
      assert.deepEqual(savedState("own"), {});
      assert.doesNotThrow(() => saveState("own", { page: 2 }));
      failed = false;
      saveState("own", { page: 2 });
      assert.deepEqual(savedState("own"), { page: 2 });
    });
  } finally {
    if (descriptor) Object.defineProperty(globalThis, "sessionStorage", descriptor);
    else Reflect.deleteProperty(globalThis, "sessionStorage");
  }
}
