import { presentationIdentifier } from "./presentation-capture.js";
import { lstat, mkdir, readFile, readdir, rename, unlink, writeFile } from "node:fs/promises";
import { join } from "node:path";
import { setTimeout } from "node:timers/promises";
import { browserTask } from "./protocol.js";
import { execute } from "./execute.js";
import { chromium } from "playwright";
import { browserLaunchOptions } from "./launch.js";
import { leadTask } from "./lead-protocol.js";
import { executeLead } from "./lead-execute.js";
import { writeLeadProgress } from "./lead-progress.js";
import { readFunctionPayload, sourceFunctionTask } from "./function-task.js";
import { executeSourceFunctions } from "./source-functions.js";
import { originalAuditTask, originalPayload } from "./original-task.js";
import { executeOriginalAudit } from "./original-audit.js";
import { executeUpdateReference, updateReferenceTask } from "./update-reference.js";
import { iterationTask, readIterationPayload } from "./iteration-protocol.js";
import { executeIteration } from "./iteration-inspection.js";
import { inspectView } from "./view-inspection.js";
import { browserConcurrency } from "./browser-concurrency.js";

const requests = process.env.MOCK_BROWSER_REQUESTS ?? "/run/mock-browser/requests";
const responses = process.env.MOCK_BROWSER_RESPONSES ?? "/run/mock-browser/responses";
const uid = process.getuid?.();
if (uid === undefined) throw new Error("UNIX_USER_REQUIRED");

await mkdir(responses, { recursive: true, mode: 0o770 });
const directory = await lstat(responses);
if (!directory.isDirectory() || directory.isSymbolicLink() || directory.uid !== uid || directory.mode & 0o007)
  throw new Error("RESPONSE_DIRECTORY_INVALID");
await unlink(join(responses, ".ready")).catch((error: unknown) => {
  if (!(error instanceof Error) || !("code" in error) || error.code !== "ENOENT") throw error;
});
const preflight = await chromium.launch(browserLaunchOptions());
await preflight.close();
async function heartbeat(): Promise<void> {
  const temporary = join(responses, ".ready.partial");
  const previous = await lstat(temporary).catch((error: unknown) => {
    if (!(error instanceof Error) || !("code" in error) || error.code !== "ENOENT") throw error;
    return null;
  });
  if (previous) {
    if (!previous.isFile() || previous.isSymbolicLink() || previous.uid !== uid) throw new Error("READY_FILE_INVALID");
    await unlink(temporary);
  }
  await writeFile(temporary, JSON.stringify({ protocol: 1, uid, at: new Date().toISOString() }), { mode: 0o640, flag: "wx" });
  await rename(temporary, join(responses, ".ready"));
}

async function keepReady(): Promise<void> {
  while (true) {
    await heartbeat();
    await setTimeout(5000);
  }
}

const readiness = keepReady();
void readiness.catch(() => process.exit(1));

async function processRequest(name: string): Promise<void> {
  const id = name.slice(0, -5);
  const output = join(responses, name);
  try {
    await lstat(output);
    return;
  } catch (error) {
    if (!(error instanceof Error) || !("code" in error) || error.code !== "ENOENT") throw error;
  }
  const path = join(requests, name);
  const stat = await lstat(path);
  if (!stat.isFile() || stat.isSymbolicLink() || stat.size > 4096) throw new Error("TASK_FILE_INVALID");
  const value: unknown = JSON.parse(await readFile(path, "utf8"));
  const lead = typeof value === "object" && value !== null && "kind" in value && value.kind === "lead-flow";
  const functions = typeof value === "object" && value !== null && "kind" in value && value.kind === "source-functions";
  const original = typeof value === "object" && value !== null && "kind" in value && value.kind === "original-audit";
  const reference = typeof value === "object" && value !== null && "kind" in value && value.kind === "update-reference";
  const iteration = typeof value === "object" && value !== null && "kind" in value && value.kind === "iteration-inspection";
  const inspection = iteration ? iterationTask(value, id) : null;
  const task = functions ? sourceFunctionTask(value, id, process.env.WEBSITE_LOCAL_PREVIEW === "true") : null;
  const audit = original ? originalAuditTask(value, id) : null;
  const payload = inspection && (await readIterationPayload(requests, inspection, stat.uid));
  const proof =
    inspection && payload
      ? payload.scope === "WALK"
        ? await inspectView(inspection, payload, responses)
        : await executeIteration(inspection, payload, responses)
      : reference
        ? await executeUpdateReference(updateReferenceTask(value, id), responses)
        : audit
          ? await executeOriginalAudit(audit, await originalPayload(requests, audit, stat.uid), requests, responses, stat.uid)
          : task
            ? await executeSourceFunctions(task, await readFunctionPayload(requests, task, stat.uid), responses)
            : lead
              ? await executeLead(leadTask(value, id), (progress) => writeLeadProgress(responses, id, progress))
              : await execute(browserTask(value, id));
  const content = JSON.stringify(proof);
  if (Buffer.byteLength(content) > 4_194_304) throw new Error("PROOF_SIZE_LIMIT");
  const temporary = join(responses, id + ".partial");
  try {
    const previous = await lstat(temporary);
    if (!previous.isFile() || previous.isSymbolicLink() || previous.uid !== uid) throw new Error("PROOF_FILE_INVALID");
    await unlink(temporary);
  } catch (error) {
    if (!(error instanceof Error) || !("code" in error) || error.code !== "ENOENT") throw error;
  }
  await writeFile(temporary, content, { mode: 0o640, flag: "wx" });
  await rename(temporary, output);
}

const activeRequests = new Set<string>();
const maximumActiveRequests = await browserConcurrency();
process.stdout.write(`Mock-Browser: bis zu ${maximumActiveRequests} gleichzeitige Aufträge innerhalb der Ressourcenlimits.\n`);

while (true) {
  try {
    const files = (await readdir(requests)).filter((name) => /^[a-f0-9]{32}\.json$/.test(name)).sort();
    const completed = new Set(await readdir(responses));
    for (const name of files) {
      if (activeRequests.size >= maximumActiveRequests) break;
      if (activeRequests.has(name) || completed.has(name)) continue;
      activeRequests.add(name);
      void processRequest(name)
        .catch(() => process.stderr.write("Mock-Browserauftrag konnte nicht abgeschlossen werden.\n"))
        .finally(() => activeRequests.delete(name));
    }
    const artifacts = "(?:[0-9]{3,9}\\.jpg|download-[0-9]{3,9}\\.bin)(?:\\.partial)?";
    const generated = new RegExp(`^[a-f0-9]{32}(?:\\.(?:json|partial|progress|progress\\.partial)|-(?:1440|390)-${artifacts})$`);
    for (const name of (await readdir(responses)).filter((name) => generated.test(name))) {
      if ([...activeRequests].some((request) => name.startsWith(request.slice(0, 32)))) continue;
      try {
        const owner = files.find((request) => name.startsWith(request.slice(0, 32)) || name.startsWith(presentationIdentifier(request.slice(0, 32))));
        await lstat(join(requests, owner ?? name.slice(0, 32) + ".json"));
      } catch (error) {
        if (error instanceof Error && "code" in error && error.code === "ENOENT") await unlink(join(responses, name));
        else throw error;
      }
    }
  } catch {
    process.stderr.write("Mock-Browser-Verzeichnisse sind noch nicht verfügbar.\n");
  }
  await setTimeout(1000);
}
