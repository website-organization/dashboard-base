import type { Page } from "playwright";
import type { OriginalDom } from "./original-types.js";

export async function originalDom(page: Page, observeState = false): Promise<OriginalDom> {
  return page.evaluate((observeState) => {
    const normalize = (value: string): string => value.normalize("NFKC").replace(/\s+/gu, " ").trim();
    const bounded = (value: string, maximum = 8192): string => {
      if (value.length > maximum) throw new Error("ORIGINAL_DOM_TEXT_LIMIT");
      return value;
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
      if (value) texts.push(bounded(value));
      if (texts.length > 8192) throw new Error("ORIGINAL_DOM_TEXT_COUNT");
    }
    const links = [...document.querySelectorAll<HTMLAnchorElement>("a[href]")].map((element) => ({
      url: bounded(element.href, 4096),
      text: bounded(normalize(element.textContent ?? "")),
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
    const selector =
      "a,button,input,select,option,textarea,form,label,output,iframe,object,embed,audio,video,canvas,details,summary,[role],[onclick],[onchange]";
    const controls = [...document.querySelectorAll(selector)]
      .filter((element) => !element.matches('input[type="hidden"],input[type="password"]'))
      .map((element) => ({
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
        text: bounded(normalize(element.textContent ?? "")),
      }));
    const frames = [...document.querySelectorAll<HTMLIFrameElement>("iframe[src]")].map((frame) => bounded(frame.src, 4096));
    if (links.length > 2048 || media.length > 2048 || controls.length > 2048 || frames.length > 32) throw new Error("ORIGINAL_DOM_ELEMENT_LIMIT");
    return { title: bounded(document.title), language: bounded(document.documentElement.lang, 64), texts, links, media, controls, frames };
  }, observeState);
}
