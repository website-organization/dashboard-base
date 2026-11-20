import json

from app.form_feedback import form_contract


def form_signature(form):
    contract = form_contract(form)
    return json.dumps(
        {
            **contract,
            "fields": sorted(contract["fields"], key=lambda field: json.dumps(field, sort_keys=True)),
        },
        sort_keys=True,
    )
