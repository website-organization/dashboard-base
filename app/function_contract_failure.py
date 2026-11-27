def contract_failure(findings, page, group, identifier, error):
    if findings is None:
        raise error
    findings.append(
        {
            "path": page["path"],
            "code": "check-not-executable",
            "check": group,
            "capability": identifier,
            "source_page": page["source_page"],
            "message": str(error)[:4000],
        }
    )
