from copy import deepcopy

from app.website_iteration_context import iteration_phase_context
from app.website_project_results import project_phases

runtime_fields = {"pipeline", "request", "token", "version", "independent_website", "stage"}


class WebsitePhaseProgress:
    def __init__(self, progress, phase):
        self.progress = progress
        self.build_id = progress.build_id
        self.payload = progress.payload
        self.brief = {**progress.brief, "independent_website": True}
        self.phase = phase
        self.context = iteration_phase_context(progress, phase)
        if self.context["round"] > 1 and progress.state["pipeline"].get("policy", 1) < 5:
            self.brief = {"slug": progress.brief["slug"], "independent_website": True}
        self.state = {key: deepcopy(progress.state[key]) for key in runtime_fields if key in progress.state}
        if self.context["round"] > 1 and progress.state["pipeline"].get("policy", 1) < 5:
            baseline = next((entry.get("context_data", {}) for entry in self.context["instructions"] if "context_data" in entry), {})
            values = baseline.get("state", {})
            if phase == 0 and any(entry["finding_ids"] for entry in self.context["instructions"]):
                values = {key: values[key] for key in ("form_backend_id",) if key in values}
            self.merge_state(values)
        else:
            self.merge_state({key: progress.state[key] for key in ("form_backend_id",) if key in progress.state})
        for _, result in sorted(self.context["results"].items(), key=lambda entry: project_phases[int(entry[0])]):
            self.merge_state(result.get("data", {}).get("state", {}))
        active = progress.state.get("active_phase_data") or {}
        self.changed = deepcopy(active.get("values", {})) if active.get("round") == self.context["round"] and active.get("phase") == phase else {}
        if self.context["round"] == 1 or phase == 0:
            self.changed.update({key: self.state[key] for key in ("form_backend_id",) if key in self.state})
        self.state.update(self.changed)

    def merge_state(self, values):
        stages = {**self.state.get("website_planning", {}), **deepcopy(values.get("website_planning", {}))}
        self.state.update({key: deepcopy(value) for key, value in values.items() if key not in runtime_fields})
        if stages:
            self.state["website_planning"] = stages

    def verify(self, lock=False):
        self.progress.verify(lock)

    def save(self, stage, **values):
        self.state["stage"] = stage
        self.state.update(values)
        self.changed.update({key: deepcopy(value) for key, value in values.items() if key not in runtime_fields})
        active = {"round": self.context["round"], "phase": self.phase, "values": deepcopy(self.changed)}
        self.progress.save(stage, **values, active_phase_data=active)
        self.state["pipeline"] = self.progress.state["pipeline"]
