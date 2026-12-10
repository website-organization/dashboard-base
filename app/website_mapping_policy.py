from app.goal_capacity import maximum_parallel_mapping_goals

mapping_batch_size = 8
mapping_parallel_calls = maximum_parallel_mapping_goals
mapping_model_options = {"model": "gpt-6-luna", "reasoning_effort": "high", "maximum_result_bytes": 524288, "app_server": True}
