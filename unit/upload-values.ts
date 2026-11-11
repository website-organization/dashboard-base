import { strict as assert } from "node:assert";
import { validateFiles } from "../frontends/customer/uploads";
import { example } from "./frontend";

export async function uploadBoundaries(): Promise<void> {
  const mebibyte = 1024 * 1024;
  for (const type of ["image/png", "application/pdf", "", "video/mp4", "video/webm", "video/ogg"]) {
    const limit = (type === "video/mp4" || type === "video/webm" ? 20 : 6) * mebibyte;
    for (const difference of [-1, 0, 1]) {
      await example(`Dateigrenze ${type || "unbekannt"} ${difference}`, () => {
        const files = [{ type, size: limit + difference }];
        if (difference > 0) assert.throws(() => validateFiles(files));
        else assert.doesNotThrow(() => validateFiles(files));
      });
    }
  }
  for (const count of [0, 7, 8, 9]) {
    await example(`Dateianzahl ${count}`, () => {
      const files = Array.from({ length: count }, () => ({ type: "image/png", size: 1 }));
      if (count > 8) assert.throws(() => validateFiles(files));
      else assert.doesNotThrow(() => validateFiles(files));
    });
  }
  for (const difference of [-1, 0, 1]) {
    await example(`Gesamtgrenze 32 MiB ${difference}`, () => {
      const files = [
        { type: "video/mp4", size: 20 * mebibyte },
        { type: "image/png", size: 6 * mebibyte },
        { type: "image/png", size: 3 * mebibyte },
        { type: "image/png", size: 3 * mebibyte + difference },
      ];
      if (difference > 0) assert.throws(() => validateFiles(files));
      else assert.doesNotThrow(() => validateFiles(files));
    });
  }
  for (const size of [-1, 1.5, NaN, Infinity]) {
    await example(`Ungültige Dateigröße ${size}`, () => assert.throws(() => validateFiles([{ type: "image/png", size }])));
  }
}
