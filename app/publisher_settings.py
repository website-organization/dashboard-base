import os


def publisher_settings():
    return {
        "WEBSITE_LOCAL_PREVIEW": os.environ.get("WEBSITE_LOCAL_PREVIEW") == "true",
        "WEBSITE_PUBLISH_HOST": os.environ.get("WEBSITE_PUBLISH_HOST", "31.70.152.194"),
        "WEBSITE_PUBLISH_KEY_FILE": os.environ.get("WEBSITE_PUBLISH_KEY_FILE"),
        "WEBSITE_PUBLISH_HOSTS_FILE": os.environ.get("WEBSITE_PUBLISH_HOSTS_FILE"),
        "WEBSITE_PUBLISH_USER": os.environ.get("WEBSITE_PUBLISH_USER", "website-publisher"),
        "WEBSITE_PUBLISH_PORT": os.environ.get("WEBSITE_PUBLISH_PORT", "22"),
        "WEBSITE_PUBLISH_STORAGE_DIRECTORY": os.environ.get("WEBSITE_PUBLISH_STORAGE_DIRECTORY", "/srv/website-project/websites"),
    }
