def phase_model_data(value):
    omitted = {"model_calls", "inspection_model_calls", "prompt_templates", "lead_git", "phase_time_history", "pipeline"}
    if isinstance(value, dict):
        return {key: phase_model_data(entry) for key, entry in value.items() if key not in omitted}
    if isinstance(value, list):
        return [phase_model_data(entry) for entry in value]
    return value
