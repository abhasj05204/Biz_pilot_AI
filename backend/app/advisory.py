"""Task prompts and bounded recommendation selection for Ask BizPilot."""
import re

from pydantic import BaseModel, ConfigDict, StrictInt, Field
from .language import response_language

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
    return "general" if intent in {"competitors", "market_research"} else intent


def local_option(query):
    return int(bool(re.search(r"\b(existing|repeat|renewal|churn|retention|current buyers|purane|late payments)\b", query, re.I)))


def render(topic, turns, option):
    query = turns[-1]
    lang = response_language(query)
    hindi = lang != "en"
    specific = targeted_advice(query, turns[0] if len(turns) > 1 else "", lang)
    if specific:
        return specific
    advice = OPTIONS[topic][option][int(hindi)]
    return " ".join(filter(None, (advice, contextual_test(turns, hindi))))


def targeted_advice(query, profile, lang):
    """Bounded, actionable advice; proposals are not observed facts."""
    q = query.lower()
    context = (q + " " + profile.lower())
    food = bool(re.search(r"cloud kitchen|meal|tiffin|lunch|food order", q))
    software = bool(re.search(r"software|saas|booking app|pay.per.booking", q))
    compare = bool(re.search(r"compare|versus|\bvs\b|trade.off", q))
    en = hi = roman = ""
    if compare and re.search(r"subscription", q):
        if software:
            en = "Subscription: predictable recurring revenue but requires ongoing workflow value and support. Pay-per-booking: lower commitment, but volatile revenue and dependence on completed bookings. Pilot both with repair businesses; compare margin after support, repeat bookings, retention and willingness to pay. Treat this as a separate software scenario if the saved project is different."
        elif food:
            en = "Meal subscriptions improve demand planning and repeat revenue but create menu, cancellation and fulfilment obligations. One-off orders offer flexibility and discovery but less predictable demand. Test both with comparable office workers; compare contribution per meal after packaging and delivery, renewals, waste and on-time delivery."
        else:
            en = "Subscription provides recurring revenue only when buyers receive recurring value; one-off or pay-per-use reduces upfront commitment but increases revenue variability. Pilot both with comparable buyers; compare contribution, retention, cancellation and support costs."
        roman = "Subscription mein recurring demand aur predictable revenue test karo; one-off/pay-per-use mein commitment kam hai par revenue uncertain hai. Dono pilots ka contribution, repeat purchases aur support cost compare karo."
        hi = "सदस्यता में नियमित मूल्य और आय का परीक्षण करें। एक बार की खरीद में प्रतिबद्धता कम है लेकिन आय अनिश्चित है। दोनों के योगदान, दोबारा खरीद और सेवा लागत की तुलना करें।"
    elif compare and re.search(r"swiggy|zomato|whatsapp|delivery platform", q):
        en = "Compare aggregator discovery and delivery support against direct WhatsApp orders: direct orders give more customer relationship control but require your own acquisition, payments and delivery coordination. Compare Swiggy and Zomato using their actual written fee schedules, visibility, service coverage and cancellation terms. Pilot each channel and measure net contribution per fulfilled order and repeat orders; no commission rate is assumed."
        roman = "Swiggy aur Zomato discovery aur delivery support de sakte hain; direct WhatsApp orders mein customer relationship control zyada hai, par marketing aur delivery khud manage karni hogi. Actual fee schedules lekar net contribution aur repeat orders compare karo."
        hi = "एग्रीगेटर और सीधे ऑर्डर में ग्राहक पहुँच, वास्तविक शुल्क, वितरण और दोबारा खरीद की तुलना करें। कोई शुल्क दर अनुमानित नहीं है।"
    elif re.search(r"(?:estimate|research|validate|measure).{0,80}demand", q):
        en = "Define the target segment and reachable geography. Count eligible buyers using dated sources, validate purchase frequency through interviews or paid preorders, and multiply reachable buyers by observed conversion and annual purchase frequency. Run low/base/high scenarios, document every assumption and uncertainty, and replace estimates with measured orders. Without surveys or transactions, label demand as a hypothesis, not a verified statistic."
        roman = "Target buyers aur area define karo. Dated sources se eligible buyers count karo, paid preorders se conversion aur repeat frequency validate karo. Low/base/high estimates banao; survey ya transactions ke bina demand ko hypothesis batao."
        hi = "लक्षित ग्राहक और क्षेत्र तय करें। स्रोतों से ग्राहक संख्या और भुगतान वाले परीक्षण से खरीद दर जाँचें। कम, मध्यम और अधिक अनुमान बनाएँ; बिना साक्ष्य इसे परिकल्पना कहें।"
    elif re.search(r"expand|second delivery zone|scal(?:e|ing)", q) and re.search(r"cloud kitchen|meal|tiffin|delivery zone", context):
        en = "Before expansion, measure orders per cook-hour, peak kitchen throughput, spare capacity, and delivery time in the existing zone. Week 1: cap second-zone preorders within measured spare capacity and batch deliveries. Week 2: repeat only if order contribution after packaging/delivery is positive and service quality is at least the baseline. Stop or reduce the pilot if either zone exceeds measured capacity, on-time delivery falls, waste rises or contribution turns negative. These are proposed gates, not measured performance."
        roman = "Pehle cook-hour capacity, peak orders aur delivery time measure karo. Week 1 mein spare capacity tak second-zone preorders lo; week 2 mein positive contribution aur baseline service quality ho tab repeat karo. Capacity exceed, delays, waste ya loss par pilot roko."
        hi = "पहले रसोई क्षमता और वितरण समय मापें। पहले सप्ताह अतिरिक्त क्षमता तक सीमित ऑर्डर लें। दूसरे सप्ताह तभी जारी रखें जब योगदान सकारात्मक और सेवा गुणवत्ता पहले जैसी हो। क्षमता, देरी, बर्बादी या हानि बिगड़े तो रोकें।"
    elif food and re.search(r"risk|jokhim", q):
        en = "Track orders per cook-hour and late deliveries for capacity risk; cap orders at measured throughput. Track spoilage and missed temperatures for waste and hygiene; use batch logs and food-safety checks. Track repeat orders and cancellation rates for demand risk; use preorders and stop adding capacity until demand is demonstrated."
        roman = "Cook-hour capacity aur late deliveries track karo; measured capacity par orders cap karo. Waste, hygiene aur cancellation logs rakho; repeat demand validate hone tak expansion mat karo."
        hi = "रसोई क्षमता, देर से वितरण, बर्बादी, स्वच्छता और रद्द ऑर्डर मापें। क्षमता के अनुसार ऑर्डर सीमित करें।"
    if not en:
        return None
    return {"en": en, "hinglish": roman, "hi": hi}[lang]


def contextual_test(context, hindi):
    """Use the most recent business description when choosing a validation metric."""
    tests = [
        (r"salon|appointment|clinic|alterations|tailor",
         "Offer a bookable slot and track attended appointments separately from enquiries.",
         "Booking slot offer karo aur enquiries se alag actual visits gino."),
        (r"cloud kitchen|meal|food order|delivery|courier|milk|dairy|tiffin|lunch",
         "Start with a single delivery route and track orders per stop, spoilage and repeat orders.",
         "Ek delivery route par har stop ke orders, wastage aur repeat orders track karo."),
        (r"factory|supplier|export|manufacturer",
         "Ask the purchasing lead to approve a sample and measure time from approval to a paid order.",
         "Purchase team se sample approve karao aur paid order tak ka time track karo."),
        (r"software|app\b|saas",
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

