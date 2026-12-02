from app.pipeline_check_collection import collect_check
from app.source_document import SourceDocument
from app.source_navigation_forms import original_navigation_forms
from app.source_text_constants import rendered_source_files


def generated_source_documents(files, allowed_navigation, issues):
    documents, navigations = {}, {}
    for name, content in rendered_source_files(files).items():
        if not name.endswith(".html"):
            continue

        def parse_document(name=name, content=content):
            text = content.decode("utf-8")
            parser = SourceDocument("https://website.invalid/" + name, include_hidden=False)
            parser.feed(text)
            parser.close()
            navigation = original_navigation_forms(text, name, allowed_navigation)
            documents[name], navigations[name] = parser.document(), navigation

        collect_check("source_document", name, parse_document, issues)
    return documents, navigations
