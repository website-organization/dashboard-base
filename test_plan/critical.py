from test_plan.access_payments import behaviors as access_payment_behaviors
from test_plan.controller import behaviors as controller_behaviors
from test_plan.domain_authorization import behaviors as domain_authorization_behaviors
from test_plan.foundation import behaviors as foundation_behaviors
from test_plan.frontend_values import behaviors as frontend_value_behaviors
from test_plan.hosting_reservations import behaviors as hosting_reservation_behaviors
from test_plan.mail import behaviors as mail_behaviors
from test_plan.media import behaviors as media_behaviors
from test_plan.orders import behaviors as order_behaviors
from test_plan.portal import behaviors as portal_behaviors
from test_plan.preview_acceptance import behaviors as preview_acceptance_behaviors
from test_plan.queue import behaviors as queue_behaviors
from test_plan.retirement import behaviors as retirement_behaviors
from test_plan.source_build import behaviors as source_build_behaviors

behaviors = list(foundation_behaviors)
behaviors.extend(access_payment_behaviors)
behaviors.extend(controller_behaviors)
behaviors.extend(frontend_value_behaviors)
behaviors.extend(portal_behaviors)
behaviors.extend(queue_behaviors)
behaviors.extend(hosting_reservation_behaviors)
behaviors.extend(media_behaviors)
behaviors.extend(preview_acceptance_behaviors)
behaviors.extend(retirement_behaviors)
behaviors.extend(domain_authorization_behaviors)
behaviors.extend(order_behaviors)
behaviors.extend(mail_behaviors)
behaviors.extend(source_build_behaviors)
