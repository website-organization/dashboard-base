import json

from app.agent_files import website_path
from app.source_map_markup import map_content_text
from app.source_panorama_bindings import panorama_binding_data


def map_data_module(files, prefix, name, value):
    serialized = json.dumps(value, ensure_ascii=False, separators=(",", ":"), allow_nan=False, sort_keys=True)
    if len(serialized) <= 4096:
        return panorama_binding_data(value)
    parts = [serialized[index : index + 4096] for index in range(0, len(serialized), 4096)]
    imports = []
    for index, part in enumerate(parts):
        module = name + "-data-" + str(index)
        lines = panorama_binding_data(part)
        files[prefix + "/" + module + ".ts"] = "\n".join([*lines, "export const fragment = JSON.parse(data) as string;"]) + "\n"
        imports.append("import { fragment as d" + str(index) + ' } from "./' + module + '";')
    return [*imports, "const data = [", *("  d" + str(index) + "," for index in range(len(parts))), '].join("");']


def content_image_paths(nodes):
    return {path for node in nodes for path in ([node["url"]] if node["kind"] == "image" else content_image_paths(node.get("children", [])))}


def image_module_lines(content):
    lines = ["const images: Record<string, string> = {"]
    for path in sorted(content_image_paths(content)):
        path = website_path(path, media=True)
        lines.extend(["  " + json.dumps(path) + ":", "    new URL(" + json.dumps("../" + path + "?no-inline") + ", import.meta.url).href,"])
    return [*lines, "};"]


def map_location_module(files, prefix, name, value):
    lines = ['import type { CollectionLocation } from "../../../shared/location-collection-types";']
    lines.append('import { resolveCollectionImages } from "../../../shared/location-collection-media";')
    lines.extend(map_data_module(files, prefix, name, value))
    lines.append("const original = JSON.parse(data) as CollectionLocation;")
    lines.extend(image_module_lines(value["content"]))
    lines.append("export const location = { ...original, content: resolveCollectionImages(original.content, images) };")
    files[prefix + "/" + name + ".ts"] = "\n".join(lines) + "\n"


def map_collection_modules(files, prefix, collection):
    for index, point in enumerate(collection["locations"]):
        map_location_module(files, prefix, "location-" + str(index), point)
    groups = []
    for start in range(0, len(collection["locations"]), 48):
        end = min(start + 48, len(collection["locations"]))
        name = "locations-" + str(start // 48)
        lines = ["import { location as p" + str(index) + ' } from "./location-' + str(index) + '";' for index in range(start, end)]
        lines.extend(["export const locations = [", *("  p" + str(index) + "," for index in range(start, end)), "];"])
        files[prefix + "/" + name + ".ts"] = "\n".join(lines) + "\n"
        groups.append(name)
    for index, background in enumerate(collection["backgrounds"]):
        name = "background-" + str(index)
        lines = ['import type { CollectionBackground } from "../../../shared/location-collection-types";']
        lines.extend(map_data_module(files, prefix, name, background))
        lines.append("export const background = JSON.parse(data) as CollectionBackground;")
        files[prefix + "/" + name + ".ts"] = "\n".join(lines) + "\n"
    header = {key: value for key, value in collection.items() if key not in {"locations", "backgrounds"}}
    lines = [
        "import { background as b" + str(index) + ' } from "./background-' + str(index) + '";' for index in range(len(collection["backgrounds"]))
    ]
    lines.extend(["export const backgrounds = [", *("  b" + str(index) + "," for index in range(len(collection["backgrounds"]))), "];"])
    files[prefix + "/backgrounds.ts"] = "\n".join(lines) + "\n"
    lines = ['import { mountLocationCollection } from "../../../shared/location-collection";']
    lines.extend(
        ['import type { LocationCollection } from "../../../shared/location-collection-types";', 'import { backgrounds } from "./backgrounds";']
    )
    lines.extend("import { locations as g" + str(index) + ' } from "./' + name + '";' for index, name in enumerate(groups))
    info = header.get("information", [])
    info_images = content_image_paths(info)
    if info_images:
        lines.append('import { resolveCollectionImages } from "../../../shared/location-collection-media";')
    lines.extend(map_data_module(files, prefix, "collection", header))
    lines.append('const header = JSON.parse(data) as Omit<LocationCollection, "locations" | "backgrounds">;')
    if info_images:
        lines.extend(image_module_lines(info))
        lines.append("header.information = resolveCollectionImages(header.information ?? [], images);")
    lines.extend(["const collection: LocationCollection = {", "  ...header,"])
    lines.extend(["  backgrounds,", "  locations: [", *("    ...g" + str(index) + "," for index in range(len(groups))), "  ],", "};"])
    lines.extend(["export function mount(container: HTMLElement): () => void {", "  return mountLocationCollection(container, collection);", "}"])
    files[prefix + "/collection.ts"] = "\n".join(lines) + "\n"
    texts = [text for point in collection["locations"] for text in [point["name"], map_content_text(point["content"])]]
    return {
        "texts": texts + ([map_content_text(info)] if info else []),
        "images": sorted(info_images | {path for point in collection["locations"] for path in content_image_paths(point["content"])}),
    }
