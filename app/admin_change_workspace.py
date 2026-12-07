from app.website_project_workspace import WebsiteProjectWorkspace


class AdminChangeWorkspace(WebsiteProjectWorkspace):
    def apply(self, response, *, original_texts=False):
        return super().apply(response, original_texts=True)
