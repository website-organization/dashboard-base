class MailConfigurationError(RuntimeError):
    pass


class MailContextUnavailable(RuntimeError):
    pass


class MailDeliveryUncertain(RuntimeError):
    pass


class MailProviderError(RuntimeError):
    def __init__(self, status=None):
        self.status = status
        super().__init__("Gmail-Anfrage fehlgeschlagen")
