import type { Route } from "playwright";

interface CollectionResponse {
  body: Buffer;
  type: string;
  expires: number;
}

const cachedTiles = new Map<string, Promise<CollectionResponse>>();
let cachedBytes = 0;

export async function collectionResponse(route: Route, tile: boolean, origin: string): Promise<CollectionResponse> {
  const address = route.request().url();
  const known = tile ? cachedTiles.get(address) : undefined;
  if (known) {
    const result = await known;
    if (result.expires > Date.now()) return result;
    cachedBytes -= result.body.length;
    cachedTiles.delete(address);
  }
  const pending = (async (): Promise<CollectionResponse> => {
    const headers = {
      accept: tile ? "image/png,image/jpeg,image/webp" : "application/json",
      "user-agent": "WebsiteProjectPreviewVerifier/1.0 (+https://bievjucs-websites.de/info)",
      ...(tile ? { referer: origin + "/" } : {}),
    };
    const response = await route.fetch({ headers, maxRedirects: 0, timeout: 15000 });
    const type = response.headers()["content-type"] ?? "";
    const limit = tile ? 2 * 1024 * 1024 : 65536;
    if (response.status() !== 200 || Number(response.headers()["content-length"] ?? 0) > limit) throw new Error("FUNCTION_COLLECTION_REMOTE_FAILED");
    const body = await response.body();
    if (body.length > limit || !(tile ? /^image\/(?:png|jpeg|webp)/u.test(type) : type.includes("application/json")))
      throw new Error("FUNCTION_COLLECTION_REMOTE_CONTENT");
    if (tile) {
      const png = body.length >= 24 && body.subarray(0, 8).equals(Buffer.from([137, 80, 78, 71, 13, 10, 26, 10]));
      const jpeg = body.length >= 12 && body[0] === 255 && body[1] === 216 && body[2] === 255;
      const webp = body.length >= 12 && body.toString("ascii", 0, 4) === "RIFF" && body.toString("ascii", 8, 12) === "WEBP";
      if (!(type.startsWith("image/png") ? png : type.startsWith("image/jpeg") ? jpeg : webp))
        throw new Error("FUNCTION_COLLECTION_REMOTE_IMAGE_INVALID");
    }
    const control = response.headers()["cache-control"] ?? "";
    const age = /(?:^|,)\s*max-age="?(\d+)/u.exec(control);
    const elapsed = Number(response.headers().age ?? 0);
    const seconds =
      /(?:no-cache|no-store|private)/u.test(control) || !Number.isFinite(elapsed)
        ? 0
        : Math.max(0, (age ? Math.min(Number(age[1]), 604800) : 604800) - Math.max(0, elapsed));
    if (tile) cachedBytes += body.length;
    return { body, type, expires: Date.now() + seconds * 1000 };
  })();
  if (tile) {
    if (cachedBytes >= 32 * 1024 * 1024 || cachedTiles.size >= 1024) {
      cachedTiles.clear();
      cachedBytes = 0;
    }
    cachedTiles.set(address, pending);
  }
  try {
    return await pending;
  } catch (error) {
    cachedTiles.delete(address);
    throw error;
  }
}
