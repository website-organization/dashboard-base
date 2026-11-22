def compact_previous_blockers(request, groups):
    blockers = request["blockers"]
    if len(blockers) < 32 or any(set(row) != {"subject", "reason", "next_action"} for row in blockers):
        return request
    positions = {item["id"]: [i, j] for i, group in enumerate(groups) for j, item in enumerate(group["items"])}
    messages, rows = {}, []
    for row in blockers:
        words = (row["reason"], row["next_action"])
        rows.append([positions.get(row["subject"], row["subject"]), messages.setdefault(words, len(messages))])
    reasons = list(messages)
    restored = [
        {
            "subject": groups[subject[0]]["items"][subject[1]]["id"] if isinstance(subject, list) else subject,
            "reason": reasons[message][0],
            "next_action": reasons[message][1],
        }
        for subject, message in rows
    ]
    if restored != blockers:
        raise ValueError("Verdichtete Planungsbefunde stimmen nicht mit dem vorherigen Versuch überein")
    return {
        **{key: value for key, value in request.items() if key != "blockers"},
        "blocker_messages": [list(message) for message in reasons],
        "blocker_rows": rows,
        "blocker_row_format": (
            "blocker_rows gibt alle bisherigen blockers in ursprünglicher Reihenfolge wieder. "
            "Jede Zeile besteht aus subject und einem nullbasierten Index in blocker_messages für reason und next_action. "
            "Ein als [Gruppe, Position] angegebener subject entspricht der ID von original.groups[Gruppe].items[Position]. "
            "Beide Einträge sind nullbasierte Indizes. Eine Zeichenkette ist der vollständige subject. "
            "Werte jeden einzelnen Befund aus und erhalte Inhalte und Pflichtentscheidungen vollständig."
        ),
    }


def compact_previous_findings(request, groups):
    plan = request["plan"]
    findings = plan["findings"]
    fields = ["id", "reason", "evidence", "resolution"]
    if len(findings) < 32 or any(set(row) != set(fields) for row in findings):
        return request
    positions = {item["id"]: [i, j] for i, group in enumerate(groups) for j, item in enumerate(group["items"])}
    rows = [
        [positions.get(row["id"], row["id"]), row["reason"], [positions.get(value, value) for value in row["evidence"]], row["resolution"]]
        for row in findings
    ]

    def decode(value):
        return groups[value[0]]["items"][value[1]]["id"] if isinstance(value, list) else value

    restored = [
        dict(zip(fields, [decode(identifier), reason, [decode(value) for value in evidence], resolution], strict=True))
        for identifier, reason, evidence, resolution in rows
    ]
    if restored != findings:
        raise ValueError("Verdichtete Originalentscheidungen stimmen nicht mit dem vorherigen Versuch überein")
    return {
        **request,
        "plan": {key: value for key, value in plan.items() if key != "findings"},
        "plan_finding_rows": rows,
        "plan_finding_row_format": (
            "plan.findings besteht vollständig und in dieser Reihenfolge aus plan_finding_rows. Die Spalten lauten id, reason, evidence, "
            "resolution. id und die einzelnen Werte in evidence sind entweder vollständige Kennungen oder [Gruppe, Position]. "
            "Löse diese nullbasierten Indizes über original.groups[Gruppe].items[Position].id auf. "
            "Bei Korrekturen stets die vollständige Originalkennung angeben."
        ),
    }
