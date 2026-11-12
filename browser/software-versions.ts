import type { Page } from "playwright";
import type { E2ESoftwareVersion } from "../frontends/admin/generated/models/E2ESoftwareVersion.js";

export type SoftwareVersion = E2ESoftwareVersion & { component: "browser" | "admin" | "freelancer" | "portal" };

export function validRelease(value: unknown): value is string {
  return typeof value === "string" && (value === "local" || (value.length === 40 && /^[a-f0-9]{40}$/.test(value)));
}

export function nativeVersions(): SoftwareVersion[] {
  const release = process.env.DASHBOARD_RELEASE ?? "local";
  return validRelease(release) ? [{ component: "browser", release }] : [];
}

export function addSoftwareVersion(versions: SoftwareVersion[], component: SoftwareVersion["component"], release: unknown): SoftwareVersion[] {
  if (!validRelease(release) || versions.some((entry) => entry.component === component && entry.release === release)) return versions;
  return [...versions, { component, release }];
}

export async function pageVersion(
  page: Page,
  proof: { software_versions?: SoftwareVersion[] },
  component: SoftwareVersion["component"],
): Promise<void> {
  const release = await page
    .locator('meta[name="dashboard-release"]')
    .evaluateAll((elements) => (elements.length === 1 ? elements[0].getAttribute("content") : null));
  proof.software_versions = addSoftwareVersion(proof.software_versions ?? [], component, release);
}
