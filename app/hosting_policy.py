import math
from statistics import mean, median

from app.hosting_history import recent_samples

megabyte = 1024 * 1024
policy = {
    "window_minutes": 15,
    "minimum_coverage_seconds": 720,
    "freshness_seconds": 120,
    "maximum_gap_seconds": 120,
    "cpu_warning": 0.65,
    "cpu_stop": 0.80,
    "cpu_recovery": 0.55,
    "network_warning": 0.60,
    "network_stop": 0.80,
    "network_recovery": 0.50,
    "memory_reserve_minimum_bytes": 256 * megabyte,
    "publication_memory_bytes": 64 * megabyte,
    "publication_cpu_ratio": 0.05,
    "transfer_window_seconds": 60,
    "planning_days": 3,
}


def percentile(values, fraction=0.95):
    ordered = sorted(values)
    return ordered[max(0, math.ceil(len(ordered) * fraction) - 1)] if ordered else None


def operating_headroom(total):
    return max(512 * megabyte, min(total // 20, 2048 * megabyte))


def disk_growth(server):
    samples = recent_samples(server, 24 * 60)
    if len(samples) < 100 or (samples[-1].observed_at - samples[0].observed_at).total_seconds() < 20 * 3600:
        return None
    if any((right.observed_at - left.observed_at).total_seconds() > 180 for left, right in zip(samples, samples[1:], strict=False)):
        return None
    first = [sample for sample in samples if (sample.observed_at - samples[0].observed_at).total_seconds() <= 3600]
    last = [sample for sample in samples if (samples[-1].observed_at - sample.observed_at).total_seconds() <= 3600]
    elapsed = mean(sample.observed_at.timestamp() for sample in last) - mean(sample.observed_at.timestamp() for sample in first)
    growth = median(sample.value["used_bytes"] for sample in last) - median(sample.value["used_bytes"] for sample in first)
    return max(0, round(growth * 86400 / elapsed))


def measured_resources(server, samples, pending):
    values = [sample.value for sample in samples]
    rates = [value["resource_rates"] for value in values]
    cpu = [rate["busy"] for rate in rates]
    memory = [value["resources"]["memory"] for value in values]
    requests = [value["resources"]["requests"] for value in values]
    ceilings = [value["resources"]["network"]["reported_link_bps"] for value in values]
    measured_ceiling = min(ceiling for ceiling in ceilings if ceiling) if any(ceilings) else None
    ceiling = server.bandwidth_ceiling_bps if server.bandwidth_source else measured_ceiling
    traffic = [max(value["network_rates"].values()) * 8 for value in values]
    latencies = [value["response_p95_seconds"] for value in requests if value["response_p95_seconds"] is not None]
    return {
        "cpu_average": mean(cpu),
        "cpu_p95": percentile(cpu),
        "cpu_peak": max(cpu),
        "cpu_current": cpu[-1],
        "cpu_reserved_ratio": len(pending) * policy["publication_cpu_ratio"],
        "ram_available_min_bytes": min(value["available_bytes"] for value in memory),
        "ram_available_p05_bytes": percentile([value["available_bytes"] for value in memory], 0.05),
        "ram_current_available_bytes": memory[-1]["available_bytes"],
        "ram_total_bytes": min(value["total_bytes"] for value in memory),
        "ram_reserved_bytes": len(pending) * policy["publication_memory_bytes"],
        "ram_operating_bytes": max(policy["memory_reserve_minimum_bytes"], memory[-1]["total_bytes"] // 10),
        "network_p95_bps": percentile(traffic),
        "network_peak_bps": max(traffic),
        "network_reserved_bps": sum(row.artifact_bytes * 8 / policy["transfer_window_seconds"] for row in pending),
        "bandwidth_ceiling_bps": ceiling,
        "bandwidth_source": server.bandwidth_source if server.bandwidth_ceiling_bps else "Gemeldete Link-Obergrenze (keine Durchsatzgarantie)",
        "response_p95_peak_seconds": max(latencies, default=None),
        "origin_healthy": all(value["resources"]["origin"]["status"] == 204 and not value["resources"]["origin"]["error"] for value in values),
        "network_faults": sum(rate["network_faults"] for rate in rates),
        "http_error_ratio_peak": max((value["server_errors"] / value["requests"] if value["requests"] else 0 for value in requests), default=0),
        "request_windows_complete": all(value["complete"] and value["requests"] is not None for value in requests),
        "origin_latency_peak_seconds": max(value["resources"]["origin"]["seconds"] or 0 for value in values),
    }
