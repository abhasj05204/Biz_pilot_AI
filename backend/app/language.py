"""Bounded Hindi input aliases for supported business contracts.

Unknown words are retained. No translation model, implied values or inferred
units are introduced. English and Romanized Hindi input stay unchanged.
"""
import re

ALIASES = {
    "प्रति इकाई बिक्री मूल्य": "price",
    "प्रति इकाई लागत": "variable cost",
    "प्रति माह निश्चित खर्च": "monthly fixed cost",
    "मासिक निश्चित लागत": "monthly fixed cost",
    "वार्षिक निश्चित लागत": "yearly fixed cost",
    "प्रति माह इकाइयाँ": "monthly units",
    "मासिक इकाइयाँ": "monthly units",
    "वार्षिक इकाइयाँ": "yearly units",
    "बिक्री मूल्य": "price",
    "परिवर्ती लागत": "variable cost",
    "निश्चित लागत": "fixed cost",
    "उपलब्ध नकद": "cash",
    "वार्षिक खर्च": "annual spend",
    "मासिक खर्च": "monthly spend",
    "संभावित खरीदार": "buyers",
    "सेवा योग्य हिस्सा": "serviceable share",
    "अपेक्षित हिस्सेदारी": "capture share",
    "वार्षिक राजस्व": "annual revenue",
    "मासिक राजस्व": "monthly revenue",
    "वार्षिक लाभ": "annual profit",
    "परिचालन लाभ": "operating profit",
    "ब्रेक ईवन": "break-even",
    "बाजार का आकार": "market size",
    "बाज़ार का आकार": "market size",
    "बाजार हिस्सेदारी": "market share",
    "बाज़ार हिस्सेदारी": "market share",
    "बाजार अनुसंधान": "market research",
    "व्यापार मॉडल": "business model",
    "व्यवसाय मॉडल": "business model",
    "मूल्य निर्धारण": "pricing",
    "पहले ग्राहक": "first customers",
    "विकास रणनीति": "growth strategy",
    "प्रतिस्पर्धी": "competitors",
    "जोखिम": "risk",
    "राजस्व": "revenue",
    "मुनाफा": "profit",
    "मुनाफ़ा": "profit",
    "लाभ": "profit",
    "इकाइयाँ": "units",
    "खरीदार": "buyers",
    "कीमत": "price",
    "लाख": "lakh",
    "करोड़": "crore",
    "रुपये": "INR",
    "रुपए": "INR",
    "प्रतिशत": "percent",
    "प्रति माह": "per month",
    "प्रति वर्ष": "per year",
    "बदलें": "update",
    "बदल दो": "update",
    "या": "or",
    "नहीं": "nahi",
    "और": "and",
    "है": "hai",
    "हैं": "hain",
}
PATTERN = re.compile(
    r"(?<![\u0900-\u097f])(?:"
    + "|".join(re.escape(x) for x in sorted(ALIASES, key=len, reverse=True))
    + r")(?![\u0900-\u097f])"
)
DIGITS = str.maketrans("०१२३४५६७८९", "0123456789")


def normalize_hindi(text: str) -> str:
    # Normalize digits before checking boundaries, including attached units.
    return PATTERN.sub(lambda m: ALIASES[m.group()].lower(), text.translate(DIGITS))



def response_language(query):
    if re.search(r"[\u0900-\u097f]", query):
        return "hi"
    if re.search(r"\b(?:kaise|mera|meri|mere|batao|kya|chahiye|karo|karu|mujhe|hai|liye|badha|kitna|kitni|laun)\b", query, re.I):
        return "hinglish"
    return "en"


def localize_calculator_message(status, intent, message, language):
    texts = {
        "hi": {
            "clarify": "दिए गए इनपुट जाँचें और खाली या गलत मान सुधारें।",
            "confirm": "गणना से पहले इन मानों की पुष्टि करें।",
            "calculated": "पुष्ट मानों से गणना की गई है। यह अनुमान है, वास्तविक बाजार आँकड़ा नहीं।",
        },
        "hinglish": {
            "clarify": "Listed inputs check karo aur missing ya galat values correct karo.",
            "confirm": "Calculation se pehle in assumptions ko confirm karo.",
            "calculated": "Confirmed inputs se calculation hui hai. Yeh estimate hai, actual market statistic nahi.",
        },
    }
    return texts.get(language, {}).get(status, message)
