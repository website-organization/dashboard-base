from app.hosting_history import complete_window, recent_samples
from app.hosting_policy import measured_resources, megabyte, policy


def assessment_record(state, reasons, samples, resources=None):
    return {
        "state": state,
        "reasons": reasons,
        "samples": len(samples),
        "window_minutes": policy["window_minutes"],
        "covered_seconds": round((samples[-1].observed_at - samples[0].observed_at).total_seconds()) if samples else 0,
        "resources": resources,
    }


def classify_resources(details, resources):
    reasons, blocked = [], False
    cpu = resources["cpu_average"] + resources["cpu_reserved_ratio"]
    network = (resources["network_p95_bps"] + resources["network_reserved_bps"]) / resources["bandwidth_ceiling_bps"]
    memory = resources["ram_available_p05_bytes"] - resources["ram_reserved_bytes"] - resources["ram_operating_bytes"]
    storage = details["available_bytes"]
    growth = details["disk_growth_bytes_per_day"] or 0
    disk_warning = max(2 * details["reference_release_bytes"], growth * policy["planning_days"], details["total_bytes"] // 10)
    if storage < disk_warning:
        reasons.append("Speicherreserve einschließlich ausstehender Veröffentlichungen und Drei-Tage-Trend wird knapp.")
        blocked |= storage < details["reference_release_bytes"]
    if cpu >= policy["cpu_warning"]:
        reasons.append("Anhaltende CPU-Belastung lässt zu wenig Reserve für zusätzliche Websites.")
        blocked |= cpu >= policy["cpu_stop"]
    if memory < max(128 * megabyte, resources["ram_total_bytes"] // 5):
        reasons.append("Verfügbarer RAM nach Betriebspuffer und Veröffentlichungsreservierungen wird knapp.")
        blocked |= memory < policy["publication_memory_bytes"]
    if network >= policy["network_warning"]:
        reasons.append("Gemessene Netzwerkbelastung nähert sich der bekannten Anbindungsobergrenze; Durchsatz ist nicht garantiert.")
        blocked |= network >= policy["network_stop"]
    if not blocked and (
        resources["cpu_current"] >= 0.95
        or resources["ram_current_available_bytes"] - resources["ram_reserved_bytes"] < resources["ram_operating_bytes"] + 64 * megabyte
    ):
        return "BUSY", ["Aktuelle CPU-/RAM-Lastspitze; vorübergehend keine weitere Veröffentlichung einreihen."]
    return ("EXHAUSTED" if blocked else "PREPARE" if reasons else "AVAILABLE"), reasons or ["Gemessene Reserven sind derzeit ausreichend."]


def assess_server(server, details, pending):
    samples = recent_samples(server)
    if not complete_window(server, samples):
        return assessment_record("UNKNOWN", ["Mindestens zwölf Minuten zusammenhängende aktuelle Ressourcenmessungen fehlen."], samples)
    resources = measured_resources(server, samples, pending)
    if not resources["request_windows_complete"] or not resources["bandwidth_ceiling_bps"]:
        return assessment_record("UNKNOWN", ["Anfrage-Messfenster oder verlässliche Anbindungsobergrenze fehlen."], samples, resources)
    if not resources["origin_healthy"] or resources["http_error_ratio_peak"] >= 0.01 or resources["network_faults"]:
        return assessment_record(
            "FAULT", ["HTTP-Dienst oder Netzwerk meldet Fehler; Störung prüfen, keine Kaufempfehlung ableiten."], samples, resources
        )
    if resources["origin_latency_peak_seconds"] > 1 or (resources["response_p95_peak_seconds"] or 0) > 2:
        return assessment_record(
            "FAULT", ["Antwortzeiten sind auffällig; Ursache prüfen, bevor zusätzliche Websites zugeteilt werden."], samples, resources
        )
    state, reasons = classify_resources(details, resources)
    return assessment_record(state, reasons, samples, resources)


def recovered_assessment(details, assessment):
    if assessment["state"] != "AVAILABLE" or not assessment["resources"]:
        return False
    resources = assessment["resources"]
    cpu = resources["cpu_average"] + resources["cpu_reserved_ratio"]
    network = (resources["network_p95_bps"] + resources["network_reserved_bps"]) / resources["bandwidth_ceiling_bps"]
    return bool(
        cpu < policy["cpu_recovery"]
        and network < policy["network_recovery"]
        and details["disk_ratio"] < 0.8
        and resources["ram_available_p05_bytes"] - resources["ram_reserved_bytes"] > resources["ram_operating_bytes"] + 128 * megabyte
    )
