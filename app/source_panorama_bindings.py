import json
import re

from app.agent_files import website_path, website_text
from app.panorama_projection import panorama_original_faces
from app.source_function_inventory import inventory_digest
from app.source_panorama_attribution import bound_panorama_player_information, panorama_information_links
from app.source_routes import page_routes


def panorama_binding_data(value):
    serialized = json.dumps(value, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    chunks = [json.dumps(serialized[index : index + 64], ensure_ascii=False) for index in range(0, len(serialized), 64)]
    return ["const data = [", *("  " + chunk + "," for chunk in chunks), '].join("");']


def panorama_binding_files(source, media_library):
    panorama_original_faces(source)
    library = {}
    for entry in media_library:
        for url in [entry["url"], *entry.get("source_urls", [])]:
            if url in library and library[url] != entry:
                raise ValueError("Original-Rundgang besitzt widersprüchliche vorbereitete Medien")
            library[url] = entry
    files, bindings = {}, []
    routes = page_routes(source)
    for page_index, page in enumerate(source["pages"]):
        for tour in page.get("panoramas", []):
            player_information = bound_panorama_player_information(source, page, tour)
            identity = inventory_digest({"policy": 2, "source": tour, "media": media_library, "player_information": player_information})
            prefix = "source-panorama-" + identity[:16]
            if not 1 <= len(tour["scenes"]) <= 64:
                raise ValueError("Vorbereiteter Original-Rundgang benötigt eine begrenzte Szenenmenge")
            imports, names = [], []
            for index, scene in enumerate(tour["scenes"]):
                faces = [library.get(url) for url in scene["faces"]]
                if len(faces) != 6 or any(not face or face.get("quality") != "ORIGINAL_PROJECTION" for face in faces):
                    raise ValueError("Vorbereiteter Original-Rundgang benötigt alle sechs gebundenen Originalflächen")
                if any(not hotspot.get("scene") for hotspot in scene["hotspots"]):
                    raise ValueError("Original-Rundgang enthält einen noch ungeklärten Übergang")
                value = {key: scene[key] for key in ["url", "camera", "fov_mode", "control", "autorotate", "hotspots"]}
                value["label"] = scene.get("label", "")
                lines = ['import type { PanoramaScene } from "../../../shared/panorama-types";', *panorama_binding_data(value)]
                lines.extend(["export const scene: PanoramaScene = {", '  ...(JSON.parse(data) as Omit<PanoramaScene, "faces">),', "  faces: ["])
                for face in faces:
                    path = website_path(face["path"], media=True)
                    if not path.startswith("assets/panorama-") or not face.get("sha256"):
                        raise ValueError("Rundgangsfläche besitzt keinen gebundenen eigenen Medienpfad")
                    lines.append('    new URL("../' + path + '", import.meta.url).href,')
                lines.extend(["  ],", "};"])
                name = "scene-" + str(index)
                files[prefix + "/" + name + ".ts"] = "\n".join(lines) + "\n"
                imports.append("import { scene as scene" + str(index) + ' } from "./' + name + '";')
                names.append("scene" + str(index))
            texts, images, labels = [], [], []
            for original in tour.get("skin_images", []):
                if not original.get("informative"):
                    continue
                entry = library.get(original["url"])
                facts = entry.get("source_information") if entry else None
                if not facts or facts.get("uncertain"):
                    raise ValueError("Original-Rundgangsinformationen sind noch nicht vollständig unabhängig gelesen")
                if facts["kind"] in {"TEXT_GRAPHIC", "VISUAL_CONTENT"}:
                    texts.extend(facts["texts"])
                if facts["kind"] == "TEXT_GRAPHIC":
                    labels.append(re.sub(r"^(?:Navi|Icon)[-_]", "", original["label"]))
                if facts["kind"] == "VISUAL_CONTENT":
                    width, height = entry["width"], entry["height"]
                    if any(type(side) is not int or side <= 0 for side in [width, height]):
                        raise ValueError("Rundgangs-Informationsgrafik benötigt ihre geprüften Bildmaße")
                    images.append({"label": original["label"], "path": website_path(entry["path"], media=True), "width": width, "height": height})
            data = {
                "initial": tour["initial"],
                "navigation": tour["navigation"],
                "texts": list(dict.fromkeys([*texts, *(entry["text"] for entry in player_information)])),
                "links": panorama_information_links(player_information),
                "player_information": player_information,
                "images": images,
                "information_label": next((label for label in labels if label), page.get("title") or "Information"),
            }
            lines = ['import type { PanoramaTour } from "../../../shared/panorama-types";', *imports, *panorama_binding_data(data)]
            lines.extend(
                [
                    "const original = JSON.parse(data) as {",
                    '  initial: string; navigation: PanoramaTour["navigation"]; texts: string[]; information_label: string;',
                    "  links: { text: string; url: string }[];",
                    "  images: { label: string; path: string; width: number; height: number }[];",
                    "};",
                    "export const informationTexts = original.texts;",
                    "const imageSources: string[] = [",
                    *('  new URL("../' + image["path"] + '", import.meta.url).href,' for image in images),
                    "];",
                    "export const informationImages = original.images.map((image, index) => ({ ...image, src: imageSources[index] }));",
                    "export const tour: PanoramaTour = { initial: original.initial, navigation: original.navigation, scenes: [",
                    *("  " + name + "," for name in names),
                    "], information: { label: original.information_label, texts: informationTexts,",
                    "  images: informationImages, links: original.links } };",
                ]
            )
            module = prefix + "/tour.ts"
            files[module] = "\n".join(lines) + "\n"
            bindings.append({"source_page": page_index, "page": routes[page["url"]], "module": module, "source_sha256": identity})
    for path, content in files.items():
        website_path(path)
        website_text(content)
    return files, bindings
