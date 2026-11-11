from app.demo_access import customer_demo_expired


def preview_message(customer, ready, accepted, active):
    if ready:
        return "Ihre aktuelle Vorschau ist bereit. Öffnen Sie sie und nehmen Sie anschließend genau diesen Stand an."
    if active:
        return "Wir bearbeiten Ihren Website-Auftrag. Die neue Vorschau erscheint hier automatisch, sobald sie geprüft ist."
    if accepted:
        return "Diesen Stand haben Sie angenommen. Bei einer neuen Änderung erhalten Sie wieder eine Vorschau."
    if customer.demo_retired_at:
        return "Die bisherige Vorschau wurde entfernt. Aktuell ist keine Vorschau zur Ansicht oder Annahme verfügbar."
    if customer_demo_expired(customer):
        return "Der Vorschauzeitraum ist abgelaufen. Aktuell ist keine Vorschau zur Ansicht oder Annahme verfügbar."
    return "Aktuell ist keine geprüfte Vorschau verfügbar. Es läuft derzeit kein Website-Auftrag. Bitte wenden Sie sich bei Fragen an uns."
