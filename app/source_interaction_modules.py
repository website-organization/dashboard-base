import json

from app.source_map_modules import map_data_module


def interaction_module(files, prefix, kind, definition, messages, media):
    name = "navigation" if kind == "NAVIGATION" else "slideshow"
    function, datatype = ("mountNavigation", "NavigationDefinition") if kind == "NAVIGATION" else ("mountSlideshow", "SlideshowDefinition")
    lines = [
        "import { " + function + ' } from "../../../shared/' + name + '";',
        "import type { " + datatype + ' } from "../../../shared/site-interaction-types";',
    ]
    value = {key: value for key, value in definition.items() if key != "current"}
    lines.extend(map_data_module(files, prefix, name, {"definition": value, "messages": messages}))
    message_type = "NavigationMessages" if kind == "NAVIGATION" else "SlideshowMessages"
    lines.insert(2, "import type { " + message_type + ' } from "../../../shared/site-interaction-types";')
    lines.extend(
        [
            "const original = JSON.parse(data) as { definition: " + datatype + "; messages: " + message_type + " };",
            "const images: Record<string, string> = {",
            *(
                "  " + json.dumps(entry["path"]) + ": new URL(" + json.dumps("../" + entry["path"]) + ", import.meta.url).href,"
                for entry in sorted(media, key=lambda value: value["path"])
            ),
            "};",
            "export function mount(container: HTMLElement, root: URL): () => void {",
        ]
    )
    if kind == "NAVIGATION":
        lines.insert(3, 'import type { NavigationEntry, NavigationLink } from "../../../shared/site-interaction-types";')
        lines.extend(
            [
                '  const targets = [...container.querySelectorAll<HTMLAnchorElement>("a[data-source-language]")];',
                "  const languages = original.definition.languages.map(entry => {",
                "    const links = targets.filter(link => link.dataset.sourceLanguage === entry.language);",
                '    if (links.length !== 1) throw new Error("Eigene ursprüngliche Sprachziele fehlen oder sind mehrdeutig");',
                "    return { ...entry, href: links[0].href };",
                "  });",
                "  const link = (entry: NavigationLink): NavigationLink => ({ ...entry, href: new URL(entry.href, root).href,",
                "    image: entry.image ? { ...entry.image, src: images[entry.image.src] } : undefined });",
                "  const branch = (entry: NavigationEntry): NavigationEntry => ({ ...entry, ...link(entry), children: entry.children.map(branch) });",
                "  const definition: NavigationDefinition = { ...original.definition, current: location.href,",
                "    entries: original.definition.entries.map(branch), languages: languages.map(link) };",
            ]
        )
    else:
        lines.extend(
            [
                '  const alternatives = [...container.querySelectorAll<HTMLImageElement>("img[data-source-slide-image]")];',
                '  const information = [...container.querySelectorAll<HTMLElement>("[data-source-slide-information]")];',
                "  if ([alternatives.length, information.length].some(count => count !== Object.keys(images).length))",
                '    throw new Error("Vollständige eigene Bildbeschreibungen und Bannerinformationen fehlen");',
                "  const descriptions = new Map(Object.keys(images).map(path => {",
                "    const matches = alternatives.filter(image => image.dataset.sourceSlideImage === path);",
                "    const captions = information.filter(entry => entry.dataset.sourceSlideInformation === path);",
                "    if (matches.length !== 1 || matches[0].src !== images[path] || !matches[0].alt.trim() || matches[0].alt.length > 9600)",
                '      throw new Error("Eigene eindeutige Originalbildbeschreibung fehlt oder verweist auf ein fremdes Bild");',
                '    const text = captions.length === 1 ? captions[0].textContent?.replace(/\\s+/gu, " ").trim() : undefined;',
                '    if (!text || text.length > 9600) throw new Error("Eigene vollständige Originalbannerinformationen fehlen");',
                "    return [path, { alt: matches[0].alt, information: text }] as const;",
                "  }));",
                "  const definition: SlideshowDefinition = { ...original.definition, slides: original.definition.slides.map(slide => ({",
                "    ...slide, images: slide.images.map(image => ({ ...image, ...descriptions.get(image.src)!, src: images[image.src],",
                "      href: image.href ? new URL(image.href, root).href : undefined }))",
                "  })) };",
            ]
        )
    lines.extend(["  return " + function + "(container, definition, original.messages);", "}"])
    path = prefix + "/" + name + ".ts"
    files[path] = "\n".join(lines) + "\n"
    return path
