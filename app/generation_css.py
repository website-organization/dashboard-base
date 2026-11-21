from app.generation_css_grammar import css_grammar_issue
from app.website_validation import SiteValidationError


def css_syntax_issue(content):
    stack, quote, comment, escaped = [], None, None, False
    for index, character in enumerate(content):
        if escaped:
            escaped = False
            continue
        if comment is not None:
            if index >= comment + 3 and content[index - 1 : index + 1] == "*/":
                comment = None
            continue
        if character == "\\":
            escaped = True
            continue
        if quote is not None:
            if character == quote[0]:
                quote = None
            elif character in "\r\n\f":
                return css_location(content, quote[1], "Unclosed string")
            continue
        if content[index : index + 2] == "/*":
            comment = index
        elif character in "\"'":
            quote = character, index
        elif character in "{([":
            stack.append((character, index))
        elif character in "})]":
            if not stack or stack[-1][0] != {"}": "{", ")": "(", "]": "["}[character]:
                return css_location(content, index, "Unexpected closing delimiter")
            stack.pop()
    if quote is not None:
        return css_location(content, quote[1], "Unclosed string")
    if comment is not None:
        return css_location(content, comment, "Unclosed comment")
    if stack:
        return css_location(content, stack[-1][1], "Unclosed block or function")
    return css_grammar_issue(content)


def css_location(content, index, message):
    return {"line": content.count("\n", 0, index) + 1, "column": index - content.rfind("\n", 0, index), "message": message}


def check_generation_css(response):
    issues = []
    for entry in response["files"]:
        if entry["path"].endswith(".css") and (issue := css_syntax_issue(entry["content"])):
            issues.append({"path": entry["path"], "code": "css-syntax", **issue})
    if issues:
        raise SiteValidationError({"step": "generation-css", "issues": issues[:30]})
