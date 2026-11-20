def invalidate_prepared_generation(progress):
    for key in ["response", "feedback", "validation_error", "source_functions", "validated_release", "function_execution", "function_planning"]:
        progress.state.pop(key, None)
    progress.state.update(generation_next_page=0, generation_repair_round=0, repair_round=0)
