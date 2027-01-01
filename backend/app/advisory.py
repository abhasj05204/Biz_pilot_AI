"""Task prompts and bounded recommendation selection for Ask BizPilot."""
import re

from pydantic import BaseModel, ConfigDict, StrictInt, Field

PROMPTS = {
    "financial": "Use only confirmed calculator results. Ask for missing inputs. Never estimate cash or costs.",
    "market_size": "Separate total, reachable and obtainable spend. Ask for absent inputs. Use the calculator.",
    "market_research": "Request dated evidence for this region and segment. Distinguish hypotheses from observed demand.",
    "competitors": "Ask for sources and geography before naming rivals. Compare offers and switching costs.",
    "strategy": "Choose a revenue model test tied to purchase frequency and delivery cost.",
    "pricing": "Test willingness to pay against delivery cost with comparable offers.",
    "gtm": "Pick an acquisition experiment with a buyer, channel, conversion metric and stop condition.",
    "growth": "Identify a capacity or retention bottleneck and a gate for expansion.",
    "risk": "Prioritize a failure mode, warning signal and mitigation. For SWOT distinguish internal and external factors.",
    "general": "Identify the decision and a practical experiment. Ask what is missing if the goal is vague.",
    "clarify": "Ask only for the missing or inconsistent information. Supply no assumed values.",
    "follow": "Apply the latest explicit change to the prior business context. Resolve conflicts before proceeding.",
}

# Each pair gives a low-cost test and a second option for a business with existing customers.
OPTIONS = {
    "strategy": [
        ("Offer a paid pilot before building a subscription. Track repeat orders and switch to recurring billing only if buyers reorder.",
         "Pehle paid pilot becho. Repeat orders track karo aur regular demand dikhe tab subscription test karo."),
        ("Offer existing buyers a fixed bundle and a pay-per-use option. Compare contribution after support time before picking a model.",
         "Purane buyers ko bundle aur pay-per-use dono offer karo. Support ka kharcha hata kar contribution compare karo.")],
    "pricing": [
        ("Quote the same scope at different prices to comparable leads. Track accepted quotes and contribution per lead before changing the list price.",
         "Similar buyers ko same offer alag daam par do. Accepted quotes aur har lead ka contribution compare karo."),
        ("Test a premium add-on with current buyers. Keep it only if extra margin covers fulfilment and support.",
         "Existing buyers ke saath premium add-on test karo. Extra margin se delivery aur support cover ho tab rakho.")],
    "gtm": [
        ("Invite prospective buyers to reserve a pilot through a local partner. Track paid reservations per introduction before buying ads.",
         "Local partner ke through pilot ki booking lo. Ads se pehle har referral par paid bookings dekho."),
        ("Ask repeat buyers for introductions. Compare paying referrals with direct outreach and stop the channel with higher acquisition cost.",
         "Repeat buyers se referrals lo. Direct outreach se compare karo aur mehenga channel roko.")],
    "growth": [
        ("Pilot the next territory with preorders. Expand only if delivery cost per order and on-time fulfilment match the existing territory.",
         "Naye area mein preorder lo. Delivery cost aur time purane area jaise rahein tab expand karo."),
        ("Review cancellations by customer cohort. Fix the largest recurring complaint and verify renewal rates before adding capacity.",
         "Customer groups ke cancellations dekho. Sabse common complaint fix karke renewal rate check karo.")],
    "risk": [
        ("List the strongest internal capability and weakest dependency. Test an external opportunity with a pilot and simulate a supplier outage. Assign an owner to track recovery time.",
         "Apni strength aur weak dependency likho. Naya mauka pilot se test karo. Supplier rukne par recovery time ka owner tay karo."),
        ("Stress-test late customer payments. Track overdue invoices and pause new credit when the agreed limit is reached.",
         "Late payments ka scenario test karo. Overdue invoices dekho aur limit par naya credit roko.")],
    "general": [
        ("Which customer and business decision should we focus on? Share the location and the constraint that matters most.",
         "Kis customer aur business decision par focus karein? Location aur sabse badi dikkat batao."),
        ("Interview recent buyers about the last purchase they made. Compare stated needs with actual purchases before committing resources.",
         "Recent buyers se unki last purchase pucho. Paise lagane se pehle demand ko actual purchases se milao.")],
}


class Choice(BaseModel):
    model_config = ConfigDict(extra="forbid")
    option: StrictInt = Field(ge=0, le=1)


def topic_for(intent, query):
    if intent == "strategy" and re.search(r"pric(?:e|ing)|monetiz|daam|kimat|keemat", query, re.I):
        return "pricing"
    return intent


def local_option(query):
    return int(bool(re.search(r"\b(existing|repeat|renewal|churn|retention|current buyers|purane|late payments)\b", query, re.I)))


def render(topic, turns, option):
    query = " ".join(turns)
    hindi = bool(re.search(r"[\u0900-\u097f]", query) or re.search(r"\b(kaise|mera|meri|batao|kya|chahiye|karo|karu|mujhe|hai|liye|badha)\b", query, re.I))
    advice = OPTIONS[topic][option][int(hindi)]
    return " ".join(filter(None, (advice, contextual_test(turns, hindi))))


def contextual_test(context, hindi):
    """Use the most recent business description when choosing a validation metric."""
    tests = [
        (r"salon|appointment|clinic|alterations|tailor",
         "Offer a bookable slot and track attended appointments separately from enquiries.",
         "Booking slot offer karo aur enquiries se alag actual visits gino."),
        (r"delivery|courier|milk|dairy|tiffin|lunch",
         "Start with a single delivery route and track orders per stop, spoilage and repeat orders.",
         "Ek delivery route par har stop ke orders, wastage aur repeat orders track karo."),
        (r"factory|b2b|supplier|export|manufacturer",
         "Ask the purchasing lead to approve a sample and measure time from approval to a paid order.",
         "Purchase team se sample approve karao aur paid order tak ka time track karo."),
        (r"software|app\\b|saas|subscription",
         "Track the first completed customer task and whether that same account returns without prompting.",
         "Pehla task complete hone ke baad dekho ki customer khud wapas aata hai ya nahi."),
        (r"school|hostel|tuition|tutor|coaching",
         "Separate the person using the service from the person paying, and test commitment with the payer.",
         "Service use karne wale aur payment karne wale ko alag samjho. Payer se commitment lo."),
    ]
    for turn in reversed(context):
        for pattern, english, hinglish in tests:
            if re.search(pattern, turn, re.I):
                return hinglish if hindi else english
    return ""
