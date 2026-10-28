class JobDeferred(RuntimeError):
    def __init__(self, reason, delay=30):
        if reason not in {"PUBLICATION_PENDING", "HEALTH_BUSY", "PAYMENT_BUSY"} or type(delay) is not int or not 1 <= delay <= 300:
            raise ValueError("Begrenzter Aufschub mit bekanntem Grund erforderlich")
        self.reason, self.delay = reason, delay
        super().__init__(reason)
