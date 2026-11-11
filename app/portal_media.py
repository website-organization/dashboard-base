from app.portal_updates import stored_uploads


def portal_media(record):
    extensions = {
        "image/png": ".png",
        "image/jpeg": ".jpg",
        "image/webp": ".webp",
        "image/gif": ".gif",
        "application/pdf": ".pdf",
        "video/mp4": ".mp4",
        "video/webm": ".webm",
    }
    return [
        {
            "path": "assets/customer-" + value["sha256"][:24] + extensions[value["content_type"]],
            "name": value["filename"],
            "content_type": value["content_type"],
            "sha256": value["sha256"],
            "content": value["content"],
        }
        for value in stored_uploads(record)
    ]
