import type { Locator } from "playwright";

const controls: Record<string, [string, string]> = {
  de: ["Interaktive Karte laden", "Standorte filtern"],
  en: ["Load interactive map", "Filter locations"],
  es: ["Cargar mapa interactivo", "Filtrar ubicaciones"],
  fr: ["Charger la carte interactive", "Filtrer les sites"],
  ru: ["Загрузить интерактивную карту", "Фильтр представительств"],
};

export async function checkCollectionLanguage(root: Locator, language: string): Promise<void> {
  const expected = controls[language.toLowerCase().split("-")[0]];
  const declared = await root.evaluate((node) => node.closest("[lang]")?.getAttribute("lang")?.toLowerCase());
  const load = root.locator('[data-collection-action="load"]');
  const filter = root.locator("input[type=search]");
  if (
    !expected ||
    declared !== language.toLowerCase() ||
    (await load.innerText()).trim() !== expected[0] ||
    (await filter.getAttribute("aria-label")) !== expected[1]
  )
    throw new Error("FUNCTION_COLLECTION_INTERFACE_LANGUAGE");
}
