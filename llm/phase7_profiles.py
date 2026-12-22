"""Original fictional business briefs, authored for an offline development cohort.

One profile is one scenario family. No profile describes an actual company,
observed founder outcome, or externally collected record.
"""
from dataclasses import dataclass


@dataclass(frozen=True)
class Profile:
    family: str
    split: str
    geography: str
    business: str
    buyer: str
    unit: str
    observation: str
    uncertainty: str
    topic: str
    delivery: str
    recurring: bool
    inventory: bool
    b2b: bool
    low_capital: bool
    price: int
    cost: int
    fixed: int
    units: int
    cash: int
    startup: int
    growth: str


# Intentionally cover positive, zero and negative contribution, cash deficits,
# zero demand, shrinking demand, and business/consumer/physical/digital mixes.
# Monetary values are fictional INR assumptions, not reported market prices.
PROFILES = (
    Profile('battery-collection', 'train', 'Pune', 'collection of used rechargeable batteries',
            'apartment associations', 'collection stop', 'Two associations asked about a recurring collection route.',
            'Whether licensed disposal partners can accept the material at the proposed cost.', 'operations-risk',
            'physical', True, False, True, True, 800, 530, 12000, 60, 42000, 10000, '0.02'),
    Profile('workshop-booking', 'train', 'Jaipur', 'booking platform for pottery workshops',
            'hobby learners', 'completed booking', 'Workshop hosts can release a few seats on weekdays.',
            'Whether customers will book repeatedly at the proposed commission.', 'market-entry',
            'digital', True, False, False, True, 180, 95, 9000, 80, 22000, 3000, '0.05'),
    Profile('spice-packs', 'train', 'Kochi', 'small-batch spice sampler packs',
            'home cooks', 'sampler pack', 'Sample buyers asked for smaller trial quantities.',
            'Whether repeat purchase covers packaging and returns.', 'pricing',
            'physical', True, True, False, False, 249, 190, 7000, 90, 30000, 11000, '0.01'),
    Profile('invoice-reconciliation', 'train', 'Indore', 'invoice reconciliation for small distributors',
            'distributor accountants', 'account-month', 'One accountant described repeated manual reconciliation.',
            'Whether the product fits existing invoice formats without extra support.', 'customer-validation',
            'digital', True, False, True, True, 1400, 400, 30000, 20, 75000, 25000, '0.03'),
    Profile('book-repair', 'train', 'Lucknow', 'repair service for damaged library books',
            'school librarians', 'repair order', 'A school librarian identified an annual repair backlog.',
            'Whether batching repairs lowers collection and labor costs.', 'pricing',
            'physical', True, False, True, True, 140, 140, 5000, 110, 18000, 5000, '0.00'),
    Profile('uniform-alterations', 'train', 'Surat', 'uniform alteration and fitting desk',
            'hospital procurement teams', 'altered garment', 'A procurement team requested a sample fitting.',
            'Whether turnaround remains acceptable in peak months.', 'operations-risk',
            'physical', True, False, True, False, 210, 260, 6500, 100, 25000, 4000, '0.02'),
    Profile('language-audio', 'train', 'Bhopal', 'audio pronunciation practice subscriptions',
            'adult language learners', 'subscriber-month', 'Learners asked for feedback on short voice exercises.',
            'Whether repeated practice translates into paid retention.', 'customer-validation',
            'digital', True, False, False, True, 350, 70, 18000, 30, 15000, 24000, '0.08'),
    Profile('plant-care', 'train', 'Ahmedabad', 'plant care visits for office spaces',
            'office facility managers', 'maintenance visit', 'Facility managers requested predictable visit schedules.',
            'Whether travel time and replacement plants erode contribution.', 'unit-economics',
            'physical', True, False, True, True, 950, 430, 17000, 50, 42000, 8000, '-0.04'),
    Profile('catalog-photography', 'train', 'Rajkot', 'product catalogue photography service',
            'local product makers', 'photographed batch', 'Makers asked for consistent images across batches.',
            'Whether revisions can be limited without losing customers.', 'operations-risk',
            'hybrid', False, False, True, True, 1900, 850, 12000, 0, 35000, 9000, '0.07'),
    Profile('pet-grooming', 'train', 'Chennai', 'mobile pet grooming service',
            'pet owners', 'appointment', 'Owners expressed interest in home appointments.',
            'Whether travel and appointment cancellations allow sufficient throughput.', 'market-entry',
            'physical', True, False, False, False, 780, 320, 24000, 44, 48000, 12000, '-0.03'),
    Profile('lab-equipment-rental', 'train', 'Coimbatore', 'short-term rental of educational lab kits',
            'training institutes', 'rental week', 'An institute requested access without a large initial purchase.',
            'Whether kit damage and idle time make the rental uneconomic.', 'unit-economics',
            'physical', True, True, True, False, 2500, 1200, 22000, 18, 90000, 40000, '0.00'),
    Profile('accessibility-audit', 'train', 'Bengaluru', 'website accessibility review service',
            'small software companies', 'review', 'A software lead asked for a prioritized issue report.',
            'Whether findings can be reproduced and acted upon by client developers.', 'customer-validation',
            'digital', False, False, True, True, 5200, 2400, 16000, 8, 30000, 8000, '0.04'),
    Profile('linen-market', 'train', 'Udaipur', 'direct sale of home linen',
            'households', 'linen set', 'Trial visitors asked about size and wash instructions.',
            'Whether returns and stock turnover fit available cash.', 'pricing',
            'physical', False, True, False, False, 1050, 820, 16000, 45, 60000, 35000, '-0.05'),
    Profile('solar-maintenance', 'train', 'Nagpur', 'scheduled cleaning of installed solar panels',
            'commercial building owners', 'service visit', 'A building manager asked for a service schedule.',
            'Whether site access and trained staffing can meet commitments.', 'operations-risk',
            'physical', True, False, True, False, 2300, 1100, 40000, 28, 85000, 18000, '0.02'),
    Profile('food-traceability', 'train', 'Nashik', 'batch tracking for small food producers',
            'small food manufacturers', 'account-month', 'A producer requested faster batch lookup.',
            'Whether integration with existing labeling processes is feasible.', 'customer-validation',
            'digital', True, False, True, True, 2100, 600, 48000, 18, 125000, 15000, '0.10'),
    Profile('craft-repair-kits', 'train', 'Mysuru', 'repair kits for handmade craft products',
            'craft hobbyists', 'kit', 'Customers asked how to replace common worn parts.',
            'Whether shipping and replacements consume the expected margin.', 'pricing',
            'physical', False, True, False, True, 420, 280, 9000, 60, 19000, 6000, '0.00'),
    Profile('translation-desk', 'train', 'Guwahati', 'translation coordination for tourism operators',
            'tour operators', 'translation job', 'An operator requested consistent terminology across brochures.',
            'Whether seasonal bookings support staffing between peaks.', 'market-entry',
            'hybrid', True, False, True, True, 1800, 1000, 12500, 22, 33000, 5000, '-0.08'),
    Profile('cycle-parking', 'train', 'Delhi', 'reserved cycle parking at commuter hubs',
            'daily commuters', 'parking-month', 'Commuters asked about reserved spaces.',
            'Whether permits and space utilization can be confirmed.', 'operations-risk',
            'physical', True, True, False, False, 250, 110, 28000, 110, 75000, 55000, '0.05'),
    Profile('construction-stock', 'train', 'Patna', 'catalog search for building material wholesalers',
            'building supply shops', 'paid account-month', 'A buyer asked about searching part specifications.',
            'Whether suppliers can maintain accurate stock information.', 'market-entry',
            'digital', True, False, True, True, 900, 160, 25000, 24, 50000, 9000, '0.05'),
    Profile('water-testing', 'train', 'Visakhapatnam', 'coordination of laboratory water sample testing',
            'housing associations', 'sample coordination', 'Association officers asked how samples are tracked.',
            'Whether partner lab availability and collection schedules meet requirements.', 'unit-economics',
            'hybrid', True, False, True, False, 650, 460, 13000, 70, 25000, 5000, '0.00'),
    Profile('audio-postproduction', 'validation', 'Mumbai', 'audio cleanup for independent filmmakers',
            'film production teams', 'project', 'A producer asked for a consistent revision process.',
            'Whether short deadlines create unpaid rework.', 'operations-risk',
            'digital', False, False, True, True, 6500, 2200, 27000, 8, 40000, 7500, '-0.02'),
    Profile('shoe-restoration', 'validation', 'Kanpur', 'specialist footwear restoration',
            'shoe owners', 'restoration', 'A customer asked whether damaged soles can be repaired.',
            'Whether material variability creates unexpected labor time.', 'pricing',
            'physical', False, False, False, True, 580, 380, 8500, 55, 16000, 3500, '0.02'),
    Profile('museum-guides', 'validation', 'Kolkata', 'self-guided museum audio tours',
            'museum visitors', 'tour pass', 'A visitor asked for a short tour in another language.',
            'Whether licensing and venue permission can be established.', 'customer-validation',
            'hybrid', False, False, False, False, 120, 25, 16000, 100, 12000, 28000, '0.04'),
    Profile('furniture-components', 'validation', 'Jodhpur', 'wholesale replacement furniture hardware',
            'furniture workshops', 'batch', 'A workshop asked about repeat delivery of matching fittings.',
            'Whether stock carrying costs exceed contribution.', 'unit-economics',
            'physical', True, True, True, False, 2300, 2300, 10000, 28, 35000, 16000, '0.03'),
    Profile('club-ticketing', 'validation', 'Dehradun', 'event registration for neighborhood clubs',
            'community organizers', 'registration', 'Organizers requested fewer manual confirmations.',
            'Whether enough events recur to support ongoing fees.', 'market-entry',
            'digital', True, False, True, True, 35, 8, 8500, 0, 11000, 5000, '0.10'),
    Profile('instrument-calibration', 'devtest', 'Vadodara', 'calibration booking for small industrial instruments',
            'quality-control teams', 'instrument booking', 'A quality officer described delays in collecting instruments.',
            'Whether verified partner turnaround supports repeat bookings.', 'operations-risk',
            'hybrid', True, False, True, True, 3700, 2600, 19000, 35, 88000, 19000, '-0.06'),
    Profile('picnic-rental', 'devtest', 'Shillong', 'rental of picnic accessories',
            'weekend visitors', 'rental day', 'Visitors inquired about holding a reservation.',
            'Whether weather cancellations leave assets idle.', 'unit-economics',
            'physical', False, True, False, False, 450, 290, 11000, 90, 24000, 15000, '-0.10'),
    Profile('meeting-captions', 'devtest', 'Hyderabad', 'caption editing for nonprofit meetings',
            'nonprofit program coordinators', 'meeting recording', 'A coordinator requested editable captions.',
            'Whether correction time allows profitable quoting.', 'pricing',
            'digital', True, False, True, True, 1600, 1900, 12000, 18, 42000, 11000, '0.01'),
    Profile('school-garden', 'devtest', 'Raipur', 'garden learning visits for schools',
            'school activity coordinators', 'visit', 'A coordinator asked for small-group visits.',
            'Whether safety supervision and school schedules support demand.', 'customer-validation',
            'physical', False, False, True, False, 800, 250, 15000, 20, 22000, 25000, '0.00'),
    Profile('secondhand-patterns', 'devtest', 'Tiruppur', 'digital sewing pattern resale marketplace',
            'sewing enthusiasts', 'platform transaction', 'A seller asked how original designers would retain rights.',
            'Whether permission, creator payouts and buyer trust can be validated.', 'market-entry',
            'digital', True, False, False, True, 90, 35, 9000, 0, 30000, 2500, '0.05'),
)
