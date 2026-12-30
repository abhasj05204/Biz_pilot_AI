"""Shared industry interview and pilot hypotheses."""
import re

# These are proposed experiments. The founder can correct the segment in the brief.
PLAYBOOKS = [
    ('meal|tiffin|lunch|food|bakery|cafe', 'regular lunch buyers', 'predictable pickup and fresh portions',
     'office and campus groups', 'Run a preorder window on a single route, weigh unsold portions and track paid repeat orders'),
    ('saas|software|app|platform|automation|dashboard', 'teams doing the task manually',
     'less repetitive work', 'workflow demos', 'Replace one spreadsheet task and observe unaided repeat use'),
    ('fashion|clothing|store|shop|retail|commerce', 'buyers already shopping this category',
     'clear fit and reliable delivery', 'local pop-ups', 'Offer a small preorder batch and log returns by reason'),
    ('tutor|learning|education|course|students', 'learners preparing for a specific assessment',
     'feedback on weak topics', 'study groups', 'Run a sample lesson and compare independent work before and after'),
    ('clinic|hospital|health', 'clinic administrators', 'shorter intake queues', 'clinic manager interviews',
     'Simulate an appointment using fictional records and observe handoff delays'),
    ('freelance|agency|consulting|service', 'buyers outsourcing a recurring task',
     'predictable scope and deadlines', 'professional referrals', 'Deliver a fixed-scope paid trial and log revisions'),
]



def playbook(idea):
    fallback = ('people paying for a workaround', 'lower effort or cost', 'customer referrals',
                'Deliver the core outcome manually and record what the buyer would replace')
    return next((row[1:] for row in PLAYBOOKS if re.search(r"\b(" + row[0] + r")s?\b", idea, re.I)), fallback)

# Place specialized sectors ahead of broad words such as "service" or "platform".
PLAYBOOKS[:0] = [
    ('marketplace|two-sided', 'buyers with unfilled requests and available providers', 'reliable matches', 'concierge introductions', 'Manually match a real request and record time to fulfilment on both sides'),
    ('wholesale|factory|manufacturer|procurement', 'purchasing managers placing repeat orders', 'consistent specifications and lead times', 'sample approvals', 'Ask purchasing to accept a sample and track time to a paid order'),
    ('repair|maintenance|workshop', 'owners with unplanned downtime', 'a reliable repair window', 'technician referrals', 'Book one repair slot and log travel time, parts and return visits'),
    ('farm|crop|agriculture', 'growers buying seasonal inputs', 'reliable supply during a narrow planting window', 'grower demonstrations', 'Run a small field demonstration and record repeat purchase commitments'),
    ('courier|freight|logistics', 'dispatchers with recurring routes', 'predictable on-time delivery', 'dispatcher introductions', 'Run one route and measure paid loads, delays and empty returns'),
    ('hotel|tourism|travel', 'travellers comparing refundable bookings', 'a dependable itinerary', 'local operator referrals', 'Collect refundable reservations and track cancellations before adding capacity'),
    ('energy|solar', 'facility operators budgeting utility costs', 'verifiable operating savings', 'facility audits', 'Measure a consenting pilot site against its own baseline before quoting savings'),
    ('media|publisher|newsletter', 'readers returning for a narrow topic', 'relevant recurring coverage', 'reader referrals', 'Publish a pilot issue and measure returning readers and sponsor enquiries separately'),
    ('tiffin|khana|dabba', 'regular lunch buyers', 'predictable pickup and fresh portions', 'office and campus groups', 'Test a prepaid lunch route and record waste and repeat orders'),
    ('dukaan|kirana', 'neighbourhood shoppers', 'reliable stock and convenient pickup', 'in-store trials', 'Compare prepaid pickup and walk-in orders for a small basket'),
]
