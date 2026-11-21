import re

from app.source_document import SourceDocument


class StructuredSourceDocument(SourceDocument):
    def __init__(self, url):
        super().__init__(url)
        self.open_text_groups = []
        self.text_groups = []

    def handle_starttag(self, tag, attributes):
        super().handle_starttag(tag, attributes)
        if self.visibility.data() and tag in {"p", "form", "tr", "ul", "ol", "li", "dl", "dt", "dd", "h1", "h2", "h3", "h4", "h5", "h6"}:
            self.open_text_groups.append({"tag": tag, "start": len(self.text), "indent": None})

    def handle_data(self, content):
        if self.visibility.data() and content.strip():
            for group in self.open_text_groups:
                if group["indent"] is None:
                    prefix = content[: len(content) - len(content.lstrip())]
                    group["indent"] = prefix.count("\u00a0")
        super().handle_data(content)

    def handle_endtag(self, tag):
        matching = [index for index, group in enumerate(self.open_text_groups) if group["tag"] == tag]
        if matching:
            position = matching[-1]
            group = self.open_text_groups[position]
            if len(self.text) > group["start"]:
                self.text_groups.append({**group, "end": len(self.text)})
            del self.open_text_groups[position:]
        super().handle_endtag(tag)

    def coherent_groups(self):
        blocks = sorted(self.text_groups, key=lambda group: (group["start"], group["end"]))
        result = {(group["start"], group["end"]) for group in blocks}
        headings = {
            (group["start"], group["end"])
            for group in blocks
            if group["tag"].startswith("h")
            or group["end"] == group["start"] + 1
            and re.match(r"^(?:[0-9]{1,3}|[^\W\d_])[.)]\s+\S", self.text[group["start"]])
        }
        for start, end in headings:
            following = [group["end"] for group in blocks if group["start"] == end]
            if following:
                result.add((start, max(following)))
        for index, group in enumerate(blocks):
            end = group["end"]
            for following in blocks[index + 1 :]:
                if following["start"] != end or (following["indent"] or 0) <= (group["indent"] or 0):
                    break
                end = following["end"]
            if end > group["end"]:
                starts = [start for start, heading_end in headings if heading_end == group["start"]]
                result.add((min([group["start"], *starts]), end))
        return [list(group) for group in sorted(result)]
