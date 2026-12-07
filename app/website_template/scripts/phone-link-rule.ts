import { definePlugin, Rule } from "html-validate";

class PhoneNumberNonBreaking extends Rule {
  setup(): void {
    this.on("element:ready", ({ target }) => {
      if (!target.is("a") || !target.getAttribute("href")?.valueMatches(/^tel:/, false)) return;
      if (["nowrap", "pre"].includes(target.style["white-space"] ?? "")) return;
      const numbers = target.textContent.matchAll(/(?:\+?\d|\(\+?\d)[\d() \u00a0\u202f\u2011/-]*\d/g);
      for (const match of numbers) {
        if (match[0].includes(" ")) {
          this.report(target, "Angezeigte Telefonnummer benötigt geschützte Leerzeichen (U+00A0) statt normaler Leerzeichen.");
        }
        if (match[0].includes("-")) {
          this.report(target, "Angezeigte Telefonnummer benötigt geschützte Bindestriche (U+2011) statt normaler Bindestriche.");
        }
      }
    });
  }
}

export const phoneLinkPlugin = definePlugin({
  name: "website-phone-links",
  rules: { "website/phone-number-non-breaking": PhoneNumberNonBreaking },
});
