export function initializeMockOriginal(): void {
  const filter = document.querySelector<HTMLSelectElement>("#service-filter");
  const applyFilter = (): void => {
    const category = filter?.value ?? "all";
    for (const card of document.querySelectorAll<HTMLElement>("[data-service]")) {
      card.hidden = category !== "all" && card.dataset.service !== category;
    }
  };
  filter?.addEventListener("change", applyFilter);
  applyFilter();
  const calculator = document.querySelector<HTMLFormElement>("#calculator");
  if (calculator) {
    const updatePrice = (): void => {
      const hours = calculator.querySelector<HTMLInputElement>('[name="hours"]');
      const extra = calculator.querySelector<HTMLInputElement>('[name="extra"]');
      const output = calculator.querySelector<HTMLOutputElement>("output");
      if (!hours || !extra || !output) return;
      const quantity = Number(hours.value);
      if (!hours.validity.valid || !Number.isFinite(quantity)) {
        output.value = "Bitte eine gültige Menge zwischen 1 und 8 eingeben.";
        return;
      }
      const total = Number(calculator.dataset.base) + Number(calculator.dataset.rate) * quantity + (extra.checked ? 15 : 0);
      output.value = new Intl.NumberFormat("de-DE", { style: "currency", currency: "EUR" }).format(total);
    };
    calculator.addEventListener("submit", (event) => {
      event.preventDefault();
      updatePrice();
    });
    calculator.addEventListener("input", updatePrice);
    updatePrice();
  }
  const contact = document.querySelector<HTMLFormElement>("#contact");
  contact?.addEventListener("submit", (event) => {
    event.preventDefault();
    const status = document.querySelector<HTMLElement>("#contact-status");
    const name = contact.querySelector<HTMLInputElement>('[name="name"]')?.value.trim();
    if (status) status.textContent = `${name ?? "Danke"}, Ihre Testanfrage wurde lokal angezeigt. Es wird keine Nachricht versendet.`;
  });
}
