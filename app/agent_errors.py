class CodexUnavailable(RuntimeError):
    pass


class CodexAuthenticationRequired(RuntimeError):
    pass


class CodexTimeout(RuntimeError):
    pass


class CodexExecutionError(RuntimeError):
    pass


class CodexOutputLimit(RuntimeError):
    pass


class CodexUsageLimit(RuntimeError):
    pass


class CodexModelUnavailable(RuntimeError):
    pass


class CodexConfigurationError(RuntimeError):
    pass


def cli_failure(diagnostics):
    diagnostics.seek(max(0, diagnostics.tell() - 131072))
    message = diagnostics.read().lower()
    if any(line.lstrip().startswith(b"error: incomplete response returned, reason: max_output_tokens") for line in message.splitlines()):
        return CodexOutputLimit("Agent-Ausgabelimit erreicht")
    categories = [
        (CodexAuthenticationRequired, [b"not logged in", b"refresh token", b"401 unauthorized", b"authentication required"]),
        (CodexUsageLimit, [b"usage limit", b"rate limit", b"quota exceeded", b"429 too many"]),
        (CodexModelUnavailable, [b"model is not supported", b"model not found", b"model_not_found", b"not have access to model"]),
        (CodexConfigurationError, [b"error loading config", b"unknown field", b"invalid configuration", b"failed to parse config"]),
    ]
    for category, fragments in categories:
        if any(fragment in message for fragment in fragments):
            return category("Codex-Aufruf nicht verfügbar")
    return CodexExecutionError("Codex-Aufruf fehlgeschlagen")
