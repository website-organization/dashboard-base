import type { Page } from "playwright";
import type { OriginalDom } from "./original-types.js";
import { originalControlSettings } from "./original-control-settings.js";

export async function originalDom(page: Page, observeState = false, intentOnly = false): Promise<OriginalDom> {
  return page.evaluate(
    ({ observeState, intentOnly, controlSettings }) => {
      const normalize = (value: string): string => value.normalize("NFKC").replace(/\s+/gu, " ").trim();
      const bounded = (value: string, maximum = 8192): string => {
        if (value.length > maximum) throw new Error("ORIGINAL_DOM_TEXT_LIMIT");
        return value;
      };
      const controlText = (element: Element): string => {
        const text = normalize(element.textContent ?? "");
        if (!intentOnly || text.length <= 8192) return bounded(text);
        return bounded(normalize(element.getAttribute("aria-label") ?? element.getAttribute("title") ?? ""));
      };
      const texts: string[] = [];
      const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
      while (walker.nextNode()) {
        const parent = walker.currentNode.parentElement;
        if (!parent || parent.closest("script,style,template,noscript")) continue;
        let visible = parent.getClientRects().length > 0;
        for (let node: Element | null = parent; node; node = node.parentElement) {
          const style = getComputedStyle(node);
          if (style.display === "none" || style.visibility !== "visible" || Number(style.opacity) === 0) visible = false;
        }
        if (!visible) continue;
        const value = normalize(walker.currentNode.textContent ?? "");
        if (value) {
          if (intentOnly) {
            let offset = 0;
            while (offset < value.length) {
              let end = Math.min(offset + 8192, value.length);
              if (end < value.length) {
                const boundary = value.lastIndexOf(" ", end);
                if (boundary > offset) end = boundary;
              }
              texts.push(value.slice(offset, end));
              offset = end + Number(value[end] === " ");
            }
          } else texts.push(bounded(value));
        }
        if (texts.length > 8192) throw new Error("ORIGINAL_DOM_TEXT_COUNT");
      }
      const links = [...document.querySelectorAll<HTMLAnchorElement>("a[href]")].map((element) => ({
        url: bounded(element.href, 4096),
        text: controlText(element),
      }));
      const media = [...document.images].map((image) => {
        const bounds = image.getBoundingClientRect();
        return {
          url: bounded(image.currentSrc || image.src, 4096),
          alt: bounded(image.alt),
          width: Math.round(bounds.width),
          height: Math.round(bounds.height),
          natural_width: image.naturalWidth,
          natural_height: image.naturalHeight,
        };
      });
      const controlElements = [...document.querySelectorAll(controlSettings.selector)]
        .filter(
          (element) =>
            !intentOnly || element.matches(controlSettings.nativeSelector) || controlSettings.roles.includes(element.getAttribute("role") ?? ""),
        )
        .filter((element) => !element.matches('input[type="hidden"],input[type="password"]'));
      const controls = controlElements.map((element) => ({
        tag: element.tagName.toLowerCase(),
        attributes: Object.fromEntries<string>(
          [...element.attributes]
            .filter((attribute) => /^(id|name|type|href|src|action|method|role|controls|data|aria-|on)/u.test(attribute.name))
            .map((attribute): [string, string] => [attribute.name, bounded(attribute.value)])
            .concat(
              observeState
                ? [
                    [
                      "data-observed-state",
                      JSON.stringify({
                        visible: element.getBoundingClientRect().width > 0 && element.getBoundingClientRect().height > 0,
                        value: element instanceof HTMLInputElement || element instanceof HTMLSelectElement ? element.value : null,
                        checked: element instanceof HTMLInputElement ? element.checked : null,
                        open: element instanceof HTMLDetailsElement ? element.open : null,
                      }),
                    ],
                  ]
                : [],
            ),
        ),
        text: controlText(element),
      }));
      let forms: OriginalDom["forms"] | undefined;
      if (intentOnly) {
        const originalForms = [...document.forms];
        if (originalForms.length > 128) throw new Error("ORIGINAL_FORM_COUNT");
        let total = 0;
        forms = originalForms.map((form) => {
          const clone = form.cloneNode(false) as HTMLFormElement;
          clone.action = new URL(form.getAttribute("action") || location.href, document.baseURI).href;
          const fields = [
            ...document.querySelectorAll<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement | HTMLButtonElement>(
              "input,select,textarea,button",
            ),
          ].filter((element) => element.form === form);
          for (const element of fields) {
            const field = element.cloneNode(true) as typeof element;
            field.toggleAttribute("disabled", element.matches(":disabled"));
            if (element instanceof HTMLInputElement && field instanceof HTMLInputElement) {
              field.setAttribute("value", ["hidden", "password"].includes(element.type) ? "" : element.value);
              if (["checkbox", "radio"].includes(element.type)) field.toggleAttribute("checked", element.checked);
            }
            if (element instanceof HTMLTextAreaElement) field.textContent = element.value;
            if (element instanceof HTMLSelectElement && field instanceof HTMLSelectElement) {
              for (let index = 0; index < element.options.length; index++)
                field.options[index]?.toggleAttribute("selected", !!element.options[index]?.selected);
            }
            clone.append(field);
          }
          const markup = clone.outerHTML;
          total += markup.length;
          if (markup.length > 262144 || total > 8388608) throw new Error("ORIGINAL_FORM_SIZE");
          const controls = controlElements.flatMap((element, index) => {
            const owned =
              element instanceof HTMLInputElement ||
              element instanceof HTMLSelectElement ||
              element instanceof HTMLTextAreaElement ||
              element instanceof HTMLButtonElement ||
              element instanceof HTMLOptionElement;
            return element === form || (owned ? element.form === form : element.closest("form") === form) ? [index] : [];
          });
          return { control: controlElements.indexOf(form), controls, markup, private_values_removed: true as const, base_url: document.baseURI };
        });
      }
      const frames = [...document.querySelectorAll<HTMLIFrameElement | HTMLFrameElement>("iframe[src],frame[src]")].map((frame) =>
        bounded(frame.src, 4096),
      );
      if (links.length > 2048 || media.length > 2048 || controls.length > 2048 || frames.length > 32) throw new Error("ORIGINAL_DOM_ELEMENT_LIMIT");
      return {
        title: bounded(document.title),
        language: bounded(document.documentElement.lang, 64),
        texts,
        links,
        media,
        controls,
        frames,
        ...(forms ? { forms } : {}),
      };
    },
    { observeState, intentOnly, controlSettings: originalControlSettings },
  );
}
