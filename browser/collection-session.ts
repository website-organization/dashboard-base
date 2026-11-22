import { createHash } from "node:crypto";
import type { Frame, Page, Route } from "playwright";
import type { FunctionCollectionContract } from "./collection-types.js";
import { collectionResponse } from "./collection-response.js";
import { collectionSearchCoordinates, type CollectionSearchCoordinates } from "./collection-search-proof.js";

const tileHosts = new Set([
  "tile.openstreetmap.org",
  "{s}.tile.openstreetmap.fr",
  "{s}.tile-cyclosm.openstreetmap.fr",
  "{s}.tile.openstreetmap.de",
  "{s}.tile.opentopomap.org",
  "{s}.piano.tiles.quaidorsay.fr",
  "{s}.forte.tiles.quaidorsay.fr",
  "tile.openstreetmap.bzh",
  "wms.openstreetmap.fr",
  "data.geopf.fr",
]);

export function collectionTilePattern(template: string): RegExp {
  const substitutions: Record<string, string> = { "{s}": "[abc]", "{r}": "(?:@2x)?", "{z}": "[0-9]{1,2}", "{x}": "[0-9]{1,8}", "{y}": "[0-9]{1,8}" };
  return new RegExp(
    "^" +
      template
        .split(/(\{[srzxy]\})/u)
        .map((part) => substitutions[part] ?? part.replace(/[.*+?^${}()|[\]\\]/gu, "\\$&"))
        .join("") +
      "$",
  );
}

async function collectionPrintFrame(frame: Frame): Promise<boolean> {
  const handle = await frame.frameElement();
  try {
    return await handle.evaluate(
      (node) => node instanceof HTMLIFrameElement && node.matches("body > .collection-print-frame:not([src]):not([srcdoc])"),
    );
  } finally {
    await handle.dispose();
  }
}

export class CollectionSession {
  private enabled = new Set<string>();
  private printing = new WeakMap<Page, FunctionCollectionContract>();
  readonly images = new Map<string, string>();
  searchResult?: CollectionSearchCoordinates;

  constructor(
    private contracts: FunctionCollectionContract[],
    private origin: string,
  ) {}

  get exportsEnabled(): boolean {
    return this.contracts.some((contract) => Boolean(contract.export_points?.length));
  }

  reset(): void {
    this.enabled.clear();
    this.printing = new WeakMap();
    this.searchResult = undefined;
  }

  async checkPrintedPage(page: Page, contract: FunctionCollectionContract, check: () => Promise<void>): Promise<void> {
    this.printing.set(page, contract);
    try {
      await check();
    } finally {
      this.printing.delete(page);
    }
  }

  activate(identifier: string): void {
    if (!this.contracts.some((entry) => entry.id === identifier)) throw new Error("FUNCTION_COLLECTION_NETWORK_SCOPE");
    this.enabled.add(identifier);
    this.searchResult = undefined;
  }

  async intercept(route: Route, errors: string[]): Promise<boolean> {
    const request = route.request(),
      address = new URL(request.url());
    const enabled = this.contracts.filter((entry) => this.enabled.has(entry.id));
    const tile =
      tileHosts.has(address.hostname.replace(/^[abc]\./u, "{s}.")) &&
      enabled.some((entry) => entry.backgrounds.some((background) => collectionTilePattern(background.template).test(address.href)));
    const keys = [...address.searchParams.keys()].sort().join();
    const search =
      address.origin === "https://photon.komoot.io" &&
      address.pathname === "/api/" &&
      ["limit,q", "lang,limit,q"].includes(keys) &&
      address.searchParams.get("q") === "Berlin" &&
      address.searchParams.get("limit") === "5" &&
      [null, "de", "en", "fr"].includes(address.searchParams.get("lang")) &&
      enabled.length > 0;
    if (!tile && !search) return false;
    try {
      const frame = request.frame();
      const parent = frame.parentFrame();
      const printing = this.printing.get(frame.page());
      const printable =
        tile &&
        printing?.backgrounds.some((background) => collectionTilePattern(background.template).test(address.href)) &&
        parent === frame.page().mainFrame() &&
        frame.url() === "about:blank" &&
        (await collectionPrintFrame(frame));
      if (
        request.method() !== "GET" ||
        address.protocol !== "https:" ||
        address.username ||
        address.password ||
        address.port ||
        address.hash ||
        (parent && !printable) ||
        new URL((parent ?? frame).url()).origin !== this.origin
      )
        throw new Error("FUNCTION_COLLECTION_REQUEST_SCOPE");
      const { body, type } = await collectionResponse(route, tile, this.origin);
      if (search) this.searchResult = collectionSearchCoordinates(body);
      if (tile) this.images.set(address.href, createHash("sha256").update(body).digest("hex"));
      await route.fulfill({ status: 200, headers: { "content-type": type, "access-control-allow-origin": this.origin }, body });
    } catch {
      errors.push("FUNCTION_COLLECTION_REMOTE_FAILED");
      await route.abort("failed").catch(() => undefined);
    }
    return true;
  }
}
