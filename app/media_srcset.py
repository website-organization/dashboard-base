import math
import re

whitespace = " \t\n\r\f"


def valid_descriptors(descriptors):
    width, density, height = False, False, False
    for value in descriptors:
        if re.fullmatch(r"[0-9]+w", value):
            if width or density or not int(value[:-1]):
                return False
            width = True
        elif re.fullmatch(r"[0-9]+h", value):
            if height or density or not int(value[:-1]):
                return False
            height = True
        elif re.fullmatch(r"-?(?:[0-9]+(?:\.[0-9]+)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?x", value):
            number = float(value[:-1])
            if width or density or height or number < 0 or not math.isfinite(number):
                return False
            density = True
        else:
            return False
    return not height or width


def srcset_addresses(content):
    addresses, position = [], 0
    while position < len(content):
        while position < len(content) and content[position] in whitespace + ",":
            position += 1
        start = position
        while position < len(content) and content[position] not in whitespace:
            position += 1
        address = content[start:position]
        descriptors, current, parentheses = [], "", False
        if address.endswith(","):
            address = address.rstrip(",")
        else:
            while position < len(content):
                character = content[position]
                position += 1
                if character == "," and not parentheses:
                    break
                if character in whitespace and not parentheses:
                    if current:
                        descriptors.append(current)
                        current = ""
                else:
                    current += character
                    if character == "(":
                        parentheses = True
                    elif character == ")":
                        parentheses = False
            if current:
                descriptors.append(current)
        if address and valid_descriptors(descriptors):
            addresses.append(address)
    return addresses
