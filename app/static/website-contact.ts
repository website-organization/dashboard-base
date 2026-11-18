const messages: Record<string, [string, string]> = {
  de: ["Sicherheitscode", "Der Sicherheitscode konnte nicht geladen werden. Bitte laden Sie die Seite neu."],
  en: ["Security code", "The security code could not be loaded. Please reload this page."],
  fr: ["Code de sécurité", "Le code de sécurité ne peut pas être chargé. Veuillez recharger cette page."],
  es: ["Código de seguridad", "No se pudo cargar el código de seguridad. Vuelva a cargar esta página."],
  ru: ["Код безопасности", "Не удалось загрузить код безопасности. Пожалуйста, перезагрузите страницу."],
};

for (const form of document.querySelectorAll<HTMLFormElement>("form[data-website-contact]")) {
  const field = form.querySelector<HTMLInputElement>('input[name="f_sicherheitscode"]');
  if (!field) continue;
  const [alternative, failure] = messages[document.documentElement.lang.split("-")[0] ?? ""] ?? messages.en ?? ["Security code", "Reload this page."];
  const image = document.createElement("img");
  image.alt = alternative;
  image.width = 220;
  image.height = 64;
  image.style.maxWidth = "100%";
  image.style.objectFit = "contain";
  const status = document.createElement("p");
  status.setAttribute("role", "status");
  image.addEventListener("error", () => {
    status.textContent = failure;
  });
  field.before(image, status);
  field.required = true;
  field.autocomplete = "off";
  field.value = "";
  image.src = form.action + "/challenge.png?r=" + crypto.randomUUID();
  const trap = document.createElement("input");
  trap.name = "website_url";
  trap.type = "text";
  trap.tabIndex = -1;
  trap.autocomplete = "off";
  trap.setAttribute("aria-hidden", "true");
  trap.style.cssText = "position:absolute;left:-10000px;width:1px;height:1px;overflow:hidden";
  form.append(trap);
}
