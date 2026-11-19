from app.source_preservation import SourceFunctionUnavailable


def unavailable_source_image(progress, entry, reason):
    failure = {
        "source_sha256": entry["source_sha256"],
        "source_url": entry.get("source_url"),
        "original_size": list(entry["size"]),
        "reason": str(reason)[:2000],
        "next_action": "Originalgetreue scharfe Variante oder eine größere authentische Originaldatei bereitstellen und erneut prüfen.",
    }
    message = f"Originalbild {failure['source_url'] or failure['source_sha256']}: {reason}"
    progress.save("SOURCE_REVIEW", source_review=message[:2000], source_review_step="media_quality", source_image_failure=failure)
    raise SourceFunctionUnavailable(message[:2000])


def require_authentic_image(progress, entry, assessment):
    if assessment["decision"] == "AUTHENTIC_REQUIRED":
        unavailable_source_image(
            progress,
            entry,
            "Die technische Originalabbildung ist nicht ausreichend scharf. Eine scharfe authentische Abbildung ist erforderlich; "
            "Originalgröße allein behebt die Unschärfe nicht und technische Details dürfen nicht generativ erfunden werden.",
        )
