from urllib.parse import urljoin

from app.source_javascript_literals import javascript_data_literal
from app.source_navigation_languages import original_interaction_image
from app.source_navigation_literal import original_document_base
from app.source_slider_observations import slider_observation_policy, slider_script_sha256


def slider_source_controls(page):
    return [
        (index, entry) for index, entry in enumerate(page["interactive_elements"]) if "cms4d_slider3" in entry["attributes"].get("class", "").split()
    ]


def slider_signature(observation):
    if observation.get("policy") != slider_observation_policy or observation.get("script_sha256") != slider_script_sha256:
        raise ValueError("Original-Bilderfolge benötigt ihren aktuellen eigenen tatsächlich ausgeführten Bedienungsnachweis")
    return [(entry["slider"], entry["slide"], entry["total"], [image["url"] for image in entry["media"]]) for entry in observation["states"]]


def source_slider_data(source, page_index, observations, library):
    page = source["pages"][page_index]
    controls = slider_source_controls(page)
    if len(observations) != 2 or slider_signature(observations[0]) != slider_signature(observations[1]):
        raise ValueError("Original-Bilderfolgen benötigen dieselben vollständigen eigenen Desktop- und Mobilzustände")
    elements, result, base = page["interactive_elements"], [], original_document_base(page)
    for slider_index, (control, element) in enumerate(controls):
        positions = {control}
        for index, candidate in enumerate(elements):
            if candidate.get("parent") in positions:
                positions.add(index)
        slides = [index for index in positions if "slide" in elements[index]["attributes"].get("class", "").split()]
        slides.sort()
        states = [entry for entry in observations[0]["states"] if entry["slider"] == slider_index]
        if not slides or len(states) != len(slides) or [entry["slide"] for entry in states] != list(range(len(slides))):
            raise ValueError("Original-Bilderfolge lässt tatsächlich erfasste oder sichtbare Zustände aus")
        definition, media, urls = [], {}, []
        for slide_index, (slide, state) in enumerate(zip(slides, states, strict=True)):
            descendants = {slide}
            for index, candidate in enumerate(elements):
                if candidate.get("parent") in descendants:
                    descendants.add(index)
            children = [(index, elements[index]) for index in sorted(descendants)]
            if any(entry["tag"] not in {"div", "img", "a"} or any(key.startswith("on") for key in entry["attributes"]) for _, entry in children):
                raise ValueError("Original-Bilderfolge enthält noch nicht vollständig übernommene zusätzliche Besucherfunktionen")
            images = []
            for _index, original in children:
                if original["tag"] != "img":
                    continue
                url = urljoin(base, original["attributes"]["src"])
                asset = library.get(url)
                if asset is None:
                    raise ValueError("Original-Bilderfolge benötigt jede eigene tatsächlich vorbereitete Bilddatei")
                image = original_interaction_image(asset, page_index, original["attributes"].get("alt", ""))
                parent = original.get("parent")
                while parent is not None and parent != slide:
                    ancestor = elements[parent]
                    if ancestor["tag"] == "a":
                        image["href"] = urljoin(base, ancestor["attributes"]["href"])
                        urls.append(image["href"])
                        break
                    parent = ancestor.get("parent")
                images.append(image)
                media[asset["path"]] = asset
            actual_urls = [urljoin(base, original["attributes"]["src"]) for _, original in children if original["tag"] == "img"]
            if not images or actual_urls != [image["url"] for image in state["media"]]:
                raise ValueError("Original-Bilderfolge widerspricht ihren tatsächlich angeklickten vollständigen Originalbildern")
            definition.append({"id": "slide-" + str(slide_index), "images": images})
        parameters = javascript_data_literal(element["attributes"].get("data-params", "{}"))
        if not isinstance(parameters, dict) or parameters.get("autoplay", 0) not in {0, 1}:
            raise ValueError("Original-Bilderfolge besitzt keine vollständig erfassten statischen Anfangsparameter")
        interval = parameters.get("wait_ms", 4000) if parameters.get("autoplay", 0) and len(slides) > 1 else 0
        initial = parameters.get("scursor", 0)
        if type(initial) is not int or not 0 <= initial < len(slides) or type(interval) is not int or (interval and not 1500 <= interval <= 120000):
            raise ValueError("Original-Bilderfolge benötigt ihre tatsächliche begrenzte Startposition und Zeitsteuerung")
        result.append(
            {
                "control": control,
                "slider": slider_index,
                "definition": {"slides": definition, "initialIndex": initial, "autoplayMilliseconds": interval},
                "parameters": parameters,
                "media": list(media.values()),
                "original_targets": urls,
            }
        )
    if set(entry["slider"] for entry in observations[0]["states"]) != set(range(len(controls))):
        raise ValueError("Original-Bilderfolgen besitzen zusätzliche nicht zugeordnete Originalzustände")
    return result
