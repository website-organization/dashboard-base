import json
import posixpath

from app.agent_files import website_path, website_text
from app.source_catalog_data import source_catalog_data
from app.source_function_inventory import inventory_digest
from app.source_panorama_bindings import panorama_binding_data
from app.source_routes import page_routes


def quoted(value):
    return json.dumps(value, ensure_ascii=False)


def product_module(product):
    original = {key: product[key] for key in ["title", "description", "action"]}
    original["alt"] = product["image"]["alt"]
    lines = ['import type { CatalogProduct } from "../../../shared/catalog-types";', *panorama_binding_data(original)]
    bounds = {key: product["image"][key] for key in ("maxWidth", "maxHeight", "mobileSize") if key in product["image"]}
    lines.extend(
        [
            "const original = JSON.parse(data) as { title: string; description: string; action: string; alt: string };",
            "export const product: CatalogProduct = {",
            "  title: original.title, description: original.description, action: original.action,",
            "  href: " + quoted(product["href"]) + ",",
            "  image: { alt: original.alt, src: new URL(" + quoted("../" + product["image"]["src"]) + ", import.meta.url).href,",
            *("    " + key + ": " + quoted(value) + "," for key, value in bounds.items()),
            "  },",
            "};",
        ]
    )
    return "\n".join(lines) + "\n"


def group_module(group, product_names):
    products = list(dict.fromkeys(inventory_digest(product) for entry in group["entries"] for product in entry["products"]))
    original = {
        "letter": group["letter"],
        "title": group["title"],
        "entries": [
            {**entry, "products": [products.index(inventory_digest(product)) for product in entry["products"]]} for entry in group["entries"]
        ],
    }
    lines = ['import type { CatalogGroup, CatalogProduct } from "../../../shared/catalog-types";']
    lines.extend("import { product as p" + str(index) + ' } from "./' + product_names[digest] + '";' for index, digest in enumerate(products))
    lines.extend(panorama_binding_data(original))
    lines.extend(
        [
            "const original = JSON.parse(data) as {",
            "  letter: string; title: string; entries: {",
            "    id: string; label: string; products: number[]; anchors: { trigger: string | null; panel: string | null };",
            "  }[];",
            "};",
            "const products: CatalogProduct[] = [",
            *("  p" + str(index) + "," for index in range(len(products))),
            "];",
            "export const group: CatalogGroup = {",
            "  letter: original.letter, title: original.title,",
            "  entries: original.entries.map(entry => ({ ...entry, products: entry.products.map(index => products[index]) })),",
            "};",
        ]
    )
    return "\n".join(lines) + "\n"


def catalog_binding_files(source, originals, media_library, display_positions=None):
    files, bindings = {}, []
    routes = page_routes(source)
    for index, page in enumerate(source["pages"]):
        if not page.get("catalog_states"):
            continue
        root_relative = posixpath.relpath(".", posixpath.dirname(routes[page["url"]]) or ".") + "/"
        catalog, evidence = source_catalog_data(source, page, originals, media_library, display_positions)
        identity = inventory_digest({"policy": 1, "states": page["catalog_states"], "catalog": catalog})
        prefix = "source-catalog-" + identity[:16]
        products = {inventory_digest(product): product for group in catalog["groups"] for entry in group["entries"] for product in entry["products"]}
        names = {digest: "product-" + str(position) for position, digest in enumerate(products)}
        for digest, product in products.items():
            files[prefix + "/" + names[digest] + ".ts"] = product_module(product)
        for position, group in enumerate(catalog["groups"]):
            files[prefix + "/group-" + str(position) + ".ts"] = group_module(group, names)
        lines = ['import { mountCatalog } from "../../../shared/catalog";']
        lines.extend("import { group as g" + str(position) + ' } from "./group-' + str(position) + '";' for position in range(len(catalog["groups"])))
        lines.extend(panorama_binding_data(catalog["contact"]))
        lines.extend(
            [
                "const contact = JSON.parse(data) as { href: string; label: string };",
                "const groups = [",
                *("  g" + str(position) + "," for position in range(len(catalog["groups"]))),
                "];",
                "export function mount(container: HTMLElement, rootRelative = " + quoted(root_relative) + "): () => void {",
                "  const root = new URL(rootRelative, location.href);",
                "  const resolved = groups.map(group => ({ ...group, entries: group.entries.map(entry => ({ ...entry,",
                "    products: entry.products.map(product => ({ ...product, href: new URL(product.href, root).href }))",
                "  })) }));",
                "  return mountCatalog(container, { groups: resolved, contact: { ...contact, href: new URL(contact.href, root).href } });",
                "}",
            ]
        )
        module = prefix + "/catalog.ts"
        files[module] = "\n".join(lines) + "\n"
        bindings.append(
            {
                "source_page": index,
                "page": routes[page["url"]],
                "root_relative": root_relative,
                "prefix": prefix,
                "module": module,
                "mount_selector": f'[data-source-catalog-root="{prefix}"]',
                "source_sha256": identity,
                "source_state_sha256": inventory_digest(page["catalog_states"]),
                "files": sorted(name for name in files if name.startswith(prefix + "/")),
                "media": list(evidence["media"].values()),
                "decisions": evidence["decisions"],
            }
        )
    for path, content in files.items():
        website_path(path)
        website_text(content)
    return files, bindings
