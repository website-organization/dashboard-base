import sys

from flask import current_app
from sqlalchemy import select

from app.database import database
from app.local_preview_configuration import local_preview_enabled
from app.mock_browser_files import browser_directories
from app.models import Customer, Target, WebsiteBuild
from app.preview_publish import publisher_environment
from app.runner_commands import run_command
from app.source_function_cleanup import remove_function_request
from app.website_publication import PublicationUnavailable, publication_root, published_website
from app.website_repository import website_repository
from app.working_preview import working_publication


def purge_job_preview(publication):
    from app.website_build import runner_options

    slug, commit, sequence = (publication[key] for key in ("slug", "commit", "sequence"))
    confirmation = f"PURGE:{slug}:{sequence}:{commit}"
    with website_repository(slug, **runner_options()) as repository:
        environment = publisher_environment(repository)
        if local_preview_enabled():
            command = [sys.executable, "scripts/purge_demo.py", slug, commit, str(sequence), str(publication_root()), confirmation]
        elif environment is not None:
            command = [sys.executable, "scripts/remote_release.py", "purge", slug, commit, str(sequence), confirmation]
        else:
            raise PublicationUnavailable("Veröffentlichte Vorschau kann ohne Publisher-Zugang nicht bereinigt werden")
        run_command(command, repository.root, environment, timeout=120)
    if published_website(slug) == publication:
        raise PublicationUnavailable("Veröffentlichte Vorschau wurde noch nicht entfernt")


def cleanup_build_preview(build):
    if not current_app.config.get("WEBSITE_STORAGE_DIRECTORY"):
        return
    customer = database.session.get(Customer, build.customer_id)
    if customer is None:
        return
    database.session.execute(select(Target).where(Target.id == customer.target_id).with_for_update())
    database.session.execute(select(Customer).where(Customer.id == customer.id).with_for_update())
    newer = database.session.scalar(select(WebsiteBuild.id).where(WebsiteBuild.customer_id == customer.id, WebsiteBuild.id > build.id).limit(1))
    if newer is not None:
        return
    remove_working_preview(build, customer.slug)
    publication = published_website(customer.slug)
    if publication is None:
        if (publication_root() / customer.slug).exists():
            raise PublicationUnavailable("Vorschauverzeichnis ohne eindeutige aktive Version benötigt eine gezielte Bereinigung")
        return
    if build.update_request_id is not None and publication["commit"] != build.commit_sha:
        return
    purge_job_preview(publication)


def remove_working_preview(build, slug):
    from app.website_build import runner_options

    if (build.review_summary or {}).get("independent_website"):
        from app.website_project_preview import stop_project_preview

        browser = (build.review or {}).get("iteration_browser", {})
        for identifier in [*browser.get("active", {}), (browser.get("current") or {}).get("id")]:
            if identifier:
                remove_function_request(browser_directories()[0], identifier)
        stop_project_preview(build.id)
        return
    publication = working_publication(slug)
    if not publication or publication["build_id"] != build.id:
        return
    with website_repository(slug, **runner_options()) as repository:
        environment = publisher_environment(repository)
        if local_preview_enabled():
            command = [sys.executable, "scripts/remove_working_preview.py", slug, str(publication_root()), str(build.id)]
        elif environment is not None:
            command = [sys.executable, "scripts/remote_release.py", "working-delete", slug, str(build.id)]
        else:
            raise PublicationUnavailable("Publisher-Zugang zum Bereinigen der Arbeitsvorschau fehlt")
        run_command(command, repository.root, environment)
    if working_publication(slug) is not None:
        raise PublicationUnavailable("Arbeitsvorschau wurde noch nicht entfernt")
