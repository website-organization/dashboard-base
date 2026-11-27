from copy import deepcopy


def original_browser_round(state, review):
    number = review.get("pipeline", {}).get("round", 0)
    if state.get("pipeline_round") == number:
        return state
    failed = {url: row for url, row in state.get("pages", {}).items() if "failure" in row}
    if failed:
        history = [*state.get("failed_rounds", []), {"round": state.get("pipeline_round"), "pages": deepcopy(failed)}]
        state = {**state, "failed_rounds": history, "pages": {url: row for url, row in state["pages"].items() if url not in failed}}
        state.pop("complete", None)
    return {**state, "pipeline_round": number}
