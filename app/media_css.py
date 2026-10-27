from tinycss2 import parse_component_value_list


def css_resources(content, forbid_import=False):
    addresses = []

    def visit(tokens):
        imported = False
        for index, token in enumerate(tokens):
            if token.type == "error":
                raise ValueError("Medien-CSS ist nicht lesbar")
            if token.type == "at-keyword" and token.lower_value == "import":
                if forbid_import:
                    raise ValueError("Externe SVG-Stylesheets sind nicht erlaubt")
                following = next((value for value in tokens[index + 1 :] if value.type not in {"whitespace", "comment"}), None)
                if following is not None and following.type == "string":
                    addresses.append((following.value, "stylesheet"))
                imported = True
            if token.type == "url":
                addresses.append((token.value, "stylesheet" if imported else "css"))
                imported = False
            elif token.type == "function":
                if token.lower_name == "url":
                    values = [value for value in token.arguments if value.type not in {"whitespace", "comment"}]
                    if len(values) != 1 or values[0].type not in {"string", "url"}:
                        raise ValueError("Medien-CSS-URL ist nicht eindeutig")
                    addresses.append((values[0].value, "stylesheet" if imported else "css"))
                    imported = False
                else:
                    if token.lower_name in {"image-set", "-webkit-image-set"}:
                        addresses.extend((value.value, "css") for value in token.arguments if value.type == "string")
                    visit(token.arguments)
            elif hasattr(token, "content"):
                visit(token.content)
            if token.type == "literal" and token.value in {";", "{"}:
                imported = False

    visit(parse_component_value_list(content, skip_comments=True))
    return addresses


def css_addresses(content):
    return [address for address, _ in css_resources(content, forbid_import=True)]
