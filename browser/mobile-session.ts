import { createHash, X509Certificate } from "node:crypto";
import { readFileSync } from "node:fs";
import { createInterface } from "node:readline";
import { chromium, devices, type CDPSession, type Page } from "playwright";

interface Input {
  type: string;
  x?: number;
  y?: number;
  delta?: number;
  key?: string;
}

const profile = devices["Pixel 7"];
const captureScale = profile.deviceScaleFactor;
const lines = createInterface({ input: process.stdin })[Symbol.asyncIterator]();
const first = await lines.next();
if (first.done) process.exit(1);
const { url, proxy, certificate } = JSON.parse(first.value) as { url: string; proxy: number; certificate?: string };
const args = [
  `--force-device-scale-factor=${captureScale}`,
  "--disable-quic",
  "--force-webrtc-ip-handling-policy=disable_non_proxied_udp",
  "--proxy-bypass-list=<-loopback>",
];
if (certificate) {
  const key = new X509Certificate(readFileSync(certificate)).publicKey.export({ type: "spki", format: "der" });
  args.push("--ignore-certificate-errors-spki-list=" + createHash("sha256").update(key).digest("base64"));
}
const browser = await chromium.launch({ chromiumSandbox: true, proxy: { server: `socks5://127.0.0.1:${proxy}`, bypass: "<-loopback>" }, args });
const context = await browser.newContext({ ...profile, locale: "de-DE", acceptDownloads: false });
const page = await context.newPage();
const cdp = await context.newCDPSession(page);
let pageScale = 1;
let contentTop = 0;
context.on("page", (popup) => {
  if (popup === page) return;
  void popup
    .waitForURL(/^https?:/, { waitUntil: "commit", timeout: 5000 })
    .then(() => page.goto(popup.url()))
    .catch(() => undefined)
    .finally(() => popup.close().catch(() => undefined));
});
async function input(page: Page, cdp: CDPSession, event: Input) {
  const { type, delta = 0, key = "" } = event;
  const x = (event.x ?? 0) / pageScale;
  const y = ((event.y ?? 0) - contentTop) / pageScale;
  if (type === "back") await page.goBack({ waitUntil: "commit", timeout: 5000 });
  else if (type === "text") await page.keyboard.insertText(key);
  else if (type === "key") await page.keyboard.press(key);
  else if (type === "wheel") {
    await cdp.send("Input.dispatchMouseEvent", { type: "mouseWheel", x, y, deltaX: 0, deltaY: delta });
  } else {
    const touch = type === "down" ? "touchStart" : type === "move" ? "touchMove" : "touchEnd";
    await cdp.send("Input.dispatchTouchEvent", { type: touch, touchPoints: touch === "touchEnd" ? [] : [{ x, y }] });
  }
}

const pending: Input[] = [];
let processing = false;
function enqueue(event: Input) {
  const last = pending.at(-1);
  if (last?.type === "wheel" && event.type === "wheel" && event.x === last.x && event.y === last.y) {
    const delta = event.delta ?? 0;
    if (Math.sign(last.delta ?? 0) === Math.sign(delta)) {
      last.delta = (last.delta ?? 0) + delta;
      return;
    }
  }
  pending.push(event);
}
async function dispatchPending() {
  processing = true;
  try {
    let event: Input | undefined;
    while ((event = pending.shift())) await input(page, cdp, event).catch(() => undefined);
  } finally {
    processing = false;
  }
}
try {
  page.on("dialog", (dialog) => void dialog.dismiss());
  page.on("crash", () => process.exit(1));
  await page.goto(url, { waitUntil: "commit", timeout: 25000 });
  cdp.on("Page.screencastFrame", ({ data, sessionId, metadata }) => {
    pageScale = metadata.pageScaleFactor;
    contentTop = metadata.offsetTop;
    process.stdout.write(data + "\n", () => void cdp.send("Page.screencastFrameAck", { sessionId }).catch(() => undefined));
  });
  await cdp.send("Page.startScreencast", {
    format: "jpeg",
    quality: 86,
    maxWidth: Math.ceil(profile.viewport.width * captureScale),
    maxHeight: Math.ceil(profile.viewport.height * captureScale),
  });
  let dispatch = Promise.resolve();
  for await (const line of lines) {
    const events = JSON.parse(line) as Input[];
    for (const event of events) enqueue(event);
    if (!processing) dispatch = dispatchPending();
  }
  await dispatch;
} finally {
  await browser.close();
}
