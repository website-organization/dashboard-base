from datetime import UTC, datetime, timedelta

from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert

from app.database import database
from app.models import HostingSample


def measurement_interval(current, previous):
    if not previous or previous["boot_id"] != current["boot_id"] or previous["network"]["interfaces"] != current["network"]["interfaces"]:
        return None
    elapsed = current["uptime_seconds"] - previous["uptime_seconds"]
    wall = (datetime.fromisoformat(current["observed_at"]) - datetime.fromisoformat(previous["observed_at"])).total_seconds()
    return elapsed if 10 <= elapsed <= 180 and abs(elapsed - wall) <= 5 else None


def network_rates(current, previous):
    elapsed = measurement_interval(current, previous)
    if elapsed is None:
        return None
    deltas = {name: current["network"][name] - previous["network"][name] for name in ["rx_bytes", "tx_bytes"]}
    if any(value < 0 for value in deltas.values()):
        return None
    return {name.replace("_bytes", "_bytes_per_second"): value / elapsed for name, value in deltas.items()}


def resource_rates(current, previous):
    elapsed = measurement_interval(current, previous)
    if elapsed is None or "resources" not in current or "resources" not in previous:
        return None
    cpu, old_cpu = current["resources"]["cpu"], previous["resources"]["cpu"]
    ticks = {name: cpu[name] - old_cpu[name] for name in ["total_ticks", "idle_ticks", "steal_ticks"]}
    network, old_network = current["resources"]["network"], previous["resources"]["network"]
    errors = {name: network[name] - old_network[name] for name in ["rx_errors", "tx_errors", "rx_dropped", "tx_dropped"]}
    if cpu["cores"] != old_cpu["cores"] or ticks["total_ticks"] <= 0 or any(value < 0 for value in [*ticks.values(), *errors.values()]):
        return None
    if ticks["idle_ticks"] + ticks["steal_ticks"] > ticks["total_ticks"]:
        return None
    return {
        "busy": 1 - ticks["idle_ticks"] / ticks["total_ticks"],
        "steal": ticks["steal_ticks"] / ticks["total_ticks"],
        "network_faults": sum(errors.values()),
        "elapsed_seconds": elapsed,
    }


def record_sample(server, value, observed):
    if value.get("version") != 2:
        return
    snapshot = {name: value[name] for name in ["boot_id", "total_bytes", "used_bytes", "free_bytes", "website_count", "resources"]}
    snapshot.update(network_rates=value.get("network_rates"), resource_rates=value.get("resource_rates"))
    database.session.execute(
        insert(HostingSample)
        .values(server_id=server.id, observed_at=observed, value=snapshot)
        .on_conflict_do_nothing(constraint="hosting_sample_time_unique")
    )
    database.session.execute(delete(HostingSample).where(HostingSample.observed_at < datetime.now(UTC) - timedelta(days=30)))


def recent_samples(server, minutes=15):
    cutoff = datetime.now(UTC) - timedelta(minutes=minutes)
    return list(
        database.session.scalars(
            select(HostingSample).where(HostingSample.server_id == server.id, HostingSample.observed_at >= cutoff).order_by(HostingSample.observed_at)
        )
    )


def complete_window(server, samples):
    if len(samples) < 10 or (samples[-1].observed_at - samples[0].observed_at).total_seconds() < 12 * 60:
        return False
    if samples[-1].observed_at != server.measured_at:
        return False
    boot = server.measurement["boot_id"]
    if any(sample.value["boot_id"] != boot or not sample.value.get("resource_rates") or not sample.value.get("network_rates") for sample in samples):
        return False
    return all((right.observed_at - left.observed_at).total_seconds() <= 120 for left, right in zip(samples, samples[1:], strict=False))
