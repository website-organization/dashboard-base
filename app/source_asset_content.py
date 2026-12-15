import hashlib
from contextlib import contextmanager

from sqlalchemy import inspect

from app.database import database
from app.image_quality_cache import image_dimensions


def release_asset_content(asset):
    state = inspect(asset, raiseerr=False)
    if state is not None and state.persistent and not state.attrs.content.history.has_changes():
        database.session.expire(asset, ["content"])


@contextmanager
def asset_content(asset):
    try:
        yield asset.content
    finally:
        release_asset_content(asset)


def original_asset_dimensions(asset):
    with asset_content(asset) as content:
        return image_dimensions(content)


def cached_original_matches(asset, metadata):
    with asset_content(asset) as content:
        return (
            asset.source_sha256 == metadata["source_sha256"]
            and asset.sha256 == metadata["sha256"]
            and content is not None
            and hashlib.sha256(content).hexdigest() == asset.sha256
        )
