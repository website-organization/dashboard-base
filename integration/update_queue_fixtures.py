import hashlib

from app.database import database
from app.models import PortalRequest, UpdateRequest
from app.portal_updates import portal_digest
from integration.fixtures import approved_customer
from integration.support import IntegrationCase


class UpdateQueueCase(IntegrationCase):
    def setUp(self):
        super().setUp()
        self.customer = approved_customer(1)
        self.other = approved_customer(2)

    def request(self, index=1, customer=None):
        customer = customer or self.customer
        key, content = f"{index:032x}", f"Own isolated change {index}"
        message = "portal:" + hashlib.sha256((customer.id + "\0" + key).encode()).hexdigest()
        update = UpdateRequest(customer_id=customer.id, message_id=message, content=content)
        database.session.add(update)
        database.session.flush()
        database.session.add(
            PortalRequest(
                customer_id=customer.id,
                update_request_id=update.id,
                request_key=key,
                prompt=content,
                content_sha256=portal_digest(content, []),
            )
        )
        database.session.commit()
        return update
