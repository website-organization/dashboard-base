import { navigationMount, navigationTitle } from "./navigation-title.js";
import type { FunctionInformation } from "./function-information.js";
import type { FunctionMedia } from "./function-media.js";
import { digest, functionPath, record, string } from "./function-values.js";

export function functionInformation(value: unknown, path: string): FunctionInformation {
  const information = record(value);
  const fields = Object.keys(information).filter((key) => key !== "navigation_title" && key !== "navigation_mounts");
  if (!["aliases,media,paths,texts", "media,paths,texts"].includes(fields.sort().join())) throw new Error("FUNCTION_INFORMATION_FIELDS");
  const { paths, texts } = information;
  if (!Array.isArray(paths) || paths.length < 1 || paths.length > 512 || !paths.every(functionPath)) throw new Error("FUNCTION_INFORMATION_PATHS");
  if (new Set(paths).size !== paths.length || !paths.includes(path)) throw new Error("FUNCTION_INFORMATION_SCOPE");
  if (!Array.isArray(texts) || texts.length > 4096 || !texts.every((text): text is string => string(text, 262144)))
    throw new Error("FUNCTION_INFORMATION_TEXTS");
  if (!Array.isArray(information.media) || information.media.length > 1024) throw new Error("FUNCTION_INFORMATION_MEDIA");
  const media = information.media.map((entry: unknown): FunctionMedia => {
    const image = record(entry);
    const fields = Object.keys(image).sort().join();
    if (!["native_height,native_width,sha256", "native_height,native_width,sha256,viewport_limits"].includes(fields) || !digest(image.sha256))
      throw new Error("FUNCTION_INFORMATION_IMAGE");
    const dimensions = [image.native_width, image.native_height];
    if (
      !dimensions.every((size) => size === null) &&
      !dimensions.every((size) => typeof size === "number" && Number.isSafeInteger(size) && size > 0 && size <= 40_000_000)
    )
      throw new Error("FUNCTION_INFORMATION_IMAGE_SIZE");
    if ("viewport_limits" in image) {
      const limits = Object.entries(record(image.viewport_limits));
      if (!limits.length || typeof image.native_width !== "number" || typeof image.native_height !== "number")
        throw new Error("FUNCTION_INFORMATION_IMAGE_SIZE");
      for (const [viewport, size] of limits) {
        if (
          !["390", "1440"].includes(viewport) ||
          !Array.isArray(size) ||
          size.length !== 2 ||
          !size.every((value: unknown) => typeof value === "number" && Number.isSafeInteger(value) && value > 0) ||
          size[0] > image.native_width ||
          size[1] > image.native_height
        )
          throw new Error("FUNCTION_INFORMATION_IMAGE_SIZE");
      }
    }
    return image as unknown as FunctionMedia;
  });
  if (new Set(media.map((image) => image.sha256)).size !== media.length) throw new Error("FUNCTION_INFORMATION_IMAGE_DUPLICATE");
  const title = "navigation_title" in information ? { navigation_title: navigationTitle(information.navigation_title, path) } : {};
  const fallbackMounts = title.navigation_title ? [title.navigation_title.mount] : [];
  const mounts = "navigation_mounts" in information ? information.navigation_mounts : fallbackMounts;
  if (!Array.isArray(mounts) || mounts.length > 512 || !mounts.every(navigationMount) || new Set(mounts).size !== mounts.length)
    throw new Error("FUNCTION_NAVIGATION_MOUNT_CONTRACT");
  if (title.navigation_title && !mounts.includes(title.navigation_title.mount)) throw new Error("FUNCTION_NAVIGATION_MOUNT_CONTRACT");
  const navigation = mounts.length ? { ...title, navigation_mounts: mounts } : title;
  if (!("aliases" in information)) return { paths, texts, media, ...navigation };
  const aliases = information.aliases;
  const validAlias = (alias: unknown): alias is string =>
    string(alias, 151) &&
    /^\/(?:[a-zA-Z0-9][a-zA-Z0-9_.-]*\/)*[a-zA-Z0-9][a-zA-Z0-9_.-]*\/?$/u.test(alias) &&
    !["assets", "api", "pages"].includes(alias.split("/")[1] ?? "");
  if (!Array.isArray(aliases) || !aliases.length || !aliases.every(validAlias) || new Set(aliases).size !== aliases.length)
    throw new Error("FUNCTION_ALIAS_PATHS");
  return { paths, texts, media, aliases, ...navigation };
}
