class JobDeferred(RuntimeError):
    def __init__(self, reason, delay=30):
        reasons = {
            "WEBSITE_PREVIEW_PENDING",
            "ITERATION_BROWSER_PENDING",
            "TECHNICAL_CLEANUP_PENDING",
            "E2E_RUNTIME_PENDING",
            "E2E_CHILD_PENDING",
            "E2E_PREREQUISITE_PENDING",
            "ADMIN_LEAD_BROWSER_PENDING",
            "ADMIN_LEAD_BROWSER_UNAVAILABLE",
            "ADMIN_LEAD_CLEANUP_PENDING",
            "MOCK_BROWSER_PENDING",
            "SOURCE_FUNCTIONS_PENDING",
            "SOURCE_INTERACTIONS_PENDING",
            "ACCEPTANCE_CORRECTION_PENDING",
            "ACCEPTANCE_PREREQUISITES_PENDING",
            "SOURCE_AUDIT_PENDING",
            "SOURCE_AUDIT_DEPENDENCIES",
            "MOCK_SCENARIO_PENDING",
            "PUBLICATION_PENDING",
            "HEALTH_BUSY",
            "PAYMENT_BUSY",
            "DOMAIN_BUSY",
            "DOMAIN_DNS_PENDING",
            "DOMAIN_DEPLOYMENT_PENDING",
            "DOMAIN_TLS_PENDING",
            "UPDATE_BUSY",
            "UPDATE_REFERENCE_CAPTURE_PENDING",
            "UPDATE_INTERACTIONS_PENDING",
            "UPDATE_ORDER_PENDING",
            "DEMO_WORKFLOW_PENDING",
            "DEMO_WORKFLOW_REGISTRATION_PENDING",
            "HOSTING_CAPACITY_PENDING",
            "HOSTING_MEASUREMENT_PENDING",
        }
        if reason not in reasons or type(delay) is not int or not 1 <= delay <= 300:
            raise ValueError("Begrenzter Aufschub mit bekanntem Grund erforderlich")
        self.reason, self.delay = reason, delay
        super().__init__(reason)
