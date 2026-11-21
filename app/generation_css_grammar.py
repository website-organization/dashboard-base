from collections import deque

from tinycss2 import parse_blocks_contents, parse_stylesheet


def css_grammar_issue(content):
    pending = deque(parse_stylesheet(content, skip_comments=True, skip_whitespace=True))
    while pending:
        node = pending.popleft()
        if node.type == "error":
            return {"line": node.source_line, "column": node.source_column, "message": node.message}
        body = getattr(node, "content", None)
        if body is not None:
            if node.type in {"qualified-rule", "at-rule"}:
                pending.extend(parse_blocks_contents(body, skip_comments=True, skip_whitespace=True))
            else:
                pending.extend(body)
        for field in ["prelude", "value", "arguments"]:
            tokens = getattr(node, field, None)
            if isinstance(tokens, list):
                pending.extend(tokens)
    return None
