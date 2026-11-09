from sqlalchemy import select

from app.database import database
from app.models import MockRun, MockRunSite


def mock_payment_allowed(invoice, transaction):
    case = database.session.scalar(select(MockRunSite).join(MockRun).where(MockRunSite.invoice_id == invoice.id, MockRun.active_slot == 1))
    simulated = transaction.account == "MOCK-ACCEPTANCE-LEDGER"
    if case is None:
        return not simulated
    return bool(simulated and transaction.details == {"source": "ADMIN_MOCK_ACCEPTANCE", "run_id": case.run_id, "case_id": case.id})
