from sqlalchemy import func, select

from app.database import database
from app.media_process import MediaUnavailable
from app.models import WebsiteAsset
from app.website_limits import maximum_website_bytes, website_budget_bytes


def require_asset_budget(build_id, path, content, previous=None):
    sizes = database.session.execute(select(WebsiteAsset.path, func.octet_length(WebsiteAsset.content)).where(WebsiteAsset.build_id == build_id))
    total = sum(website_budget_bytes(name, size or 0) for name, size in sizes)
    previous_bytes = website_budget_bytes(previous.path, len(previous.content or b"")) if previous else 0
    if total - previous_bytes + website_budget_bytes(path, len(content)) > maximum_website_bytes:
        raise MediaUnavailable("Nicht bildbezogene Website-Medien überschreiten die Website-Grenze")
