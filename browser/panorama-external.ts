import type { Locator, Page, Route } from "playwright";

export async function panoramaExternalDestination(page: Page, action: Locator, destination: string): Promise<void> {
  let captured = 0;
  const intercept = async (route: Route): Promise<void> => {
    const request = route.request();
    if (request.url() !== destination || request.method() !== "GET" || !request.isNavigationRequest())
      throw new Error("FUNCTION_PANORAMA_EXTERNAL_REQUEST");
    captured++;
    await route.fulfill({ status: 200, contentType: "text/html", body: "<!doctype html><title>External destination dispatch proof</title>" });
  };
  const filter = (url: URL): boolean => url.href === destination;
  await page.context().route(filter, intercept);
  try {
    const popupPromise = page.waitForEvent("popup", { timeout: 5000 });
    await action.click();
    const popup = await popupPromise;
    try {
      await popup.waitForURL(destination, { timeout: 5000 });
      if (captured !== 1) throw new Error("FUNCTION_PANORAMA_EXTERNAL_DISPATCH_MISSING");
    } finally {
      await popup.close();
    }
  } finally {
    await page.context().unroute(filter, intercept);
  }
}
