class AgentClarification(Exception):
    def __init__(self, question):
        super().__init__("Kundenangabe erforderlich")
        self.question = question
