import type { Page } from "playwright";
import type { OriginalDom } from "./original-types.js";

export async function originalDom(page: Page): Promise<OriginalDom> {
  return page.evaluate(() => {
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
        attributes: Object.fromEntries(
          [...element.attributes]
            .filter((attribute) => /^(id|name|type|href|src|action|method|role|controls|data|aria-|on)/u.test(attribute.name))
            .map((attribute) => [attribute.name, bounded(attribute.value)]),
        ),
        text: bounded(normalize(element.textContent ?? "")),
      }));
    const frames = [...document.querySelectorAll<HTMLIFrameElement>("iframe[src]")].map((frame) => bounded(frame.src, 4096));
    if (links.length > 2048 || media.length > 2048 || controls.length > 2048 || frames.length > 32) throw new Error("ORIGINAL_DOM_ELEMENT_LIMIT");
    return { title: bounded(document.title), language: bounded(document.documentElement.lang, 64), texts, links, media, controls, frames };
  });
}
