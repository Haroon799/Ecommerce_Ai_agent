"""Multilingual E-Commerce NLU, Slot Extraction, Contradiction Handling, and Smart Cart Offers."""

from __future__ import annotations

import json
import re
import urllib.error
import urllib.request
from typing import Any

from backend.config import get_setting, load_rules
from backend.language import LANGUAGE_NAMES, detect_language

PROMPTS: dict[str, dict[str, str]] = {
    "greeting_inbound": {
        "en": "Vanakkam and welcome to VeloraCart! I am Tara, your personal shopping concierge. How may I gently help you find the right product, compare offers, or manage an order today?",
        "ta": "வணக்கம்! VeloraCart-க்கு அன்புடன் வரவேற்கிறேன். நான் தாரா, உங்கள் ஷாப்பிங் ஆலோசகர். இன்று உங்களுக்குப் பிடித்த பொருளைத் தேடவோ, சலுகைகளை அறியவோ எப்படி உதவ முடியும்?",
        "hi": "नमस्ते! VeloraCart में आपका हार्दिक स्वागत है। मैं तारा हूँ, आपकी शॉपिंग सलाहकार। आज मैं सही प्रोडक्ट चुनने, ऑफर देखने या ऑर्डर में आपकी किस प्रकार सहायता कर सकती हूँ?",
    },
    "greeting_outbound": {
        "en": "Good day! This is Tara calling gently from VeloraCart regarding the items in your wishlist and cart, along with an exclusive discount code. Is this a convenient moment, and may I know your good name?",
        "ta": "வணக்கம்! நான் VeloraCart-லிருந்து தாரா அன்புடன் பேசுகிறேன். உங்கள் கார்ட்டில் உள்ள பொருட்களுக்கான சிறப்புத் தள்ளுபடி குறித்து பேச அழைத்தேன். இப்போது பேச வசதியாக உள்ளதா? உங்கள் பெயர் என்ன?",
        "hi": "नमस्ते! मैं VeloraCart से तारा बोल रही हूँ। आपके कार्ट में मौजूद प्रोडक्ट्स और विशेष डिस्काउंट कोड के बारे में विनम्रता से बात करने के लिए कॉल किया है। क्या अभी बात करना ठीक रहेगा, और आपका शुभ नाम क्या है?",
    },
    "returning_customer": {
        "en": "Welcome back, {name}! So lovely to assist you again. Earlier you were exploring {product}. Would you like to continue with that or shop a different category today?",
        "ta": "மீண்டும் வரவேற்கிறேன், {name}! உங்களுக்கு மீண்டும் உதவுவதில் மகிழ்ச்சி. முன்பு நீங்கள் {product} குறித்து கேட்டிருந்தீர்கள். அதையே தொடரலாமா அல்லது வேறு பொருள் பார்க்கலாமா?",
        "hi": "पुनः स्वागत है, {name} जी! आपसे दोबारा बात करके खुशी हुई। पिछली बार आप {product} देख रहे थे। क्या आप उसी के साथ आगे बढ़ना चाहेंगे या आज कुछ नया देखना है?",
    },
    "language_switched": {
        "en": "Certainly! I have switched to English so you can shop comfortably. ",
        "ta": "நிச்சயமாக! இனி நாம் தமிழில் அன்புடன் பேசலாம். ",
        "hi": "जी बिल्कुल! अब हम हिन्दी में आराम से बात कर सकते हैं। ",
    },
    "interruption_ack": {
        "en": "Please go ahead, I am listening attentively. ",
        "ta": "தயவுசெய்து சொல்லுங்கள், நான் கவனமாகக் கேட்கிறேன். ",
        "hi": "जी कृपया बताइए, मैं ध्यान से सुन रही हूँ। ",
    },
    "silence_retry_1": {
        "en": "Hello, are you still on the line? Please take your time—I am right here whenever you are ready.",
        "ta": "ஹலோ, நீங்கள் இணைப்பில் இருக்கிறீர்களா? அவசரமில்லை, நீங்கள் தயாராக இருக்கும்போது பேசலாம்.",
        "hi": "हैलो, क्या आप अभी भी कॉल पर हैं? कृपया आराम से समय लें, जब आप तैयार हों तब बताएं।",
    },
    "silence_retry_2": {
        "en": "I still cannot hear you clearly. You may speak in English, Tamil, or Hindi, or let me know a better delivery or callback time.",
        "ta": "உங்கள் குரல் இன்னும் தெளிவாகக் கேட்கவில்லை. நீங்கள் தமிழ், ஆங்கிலம் அல்லது இந்தியில் பேசலாம், அல்லது பிறகு அழைக்கச் சொல்லலாம்.",
        "hi": "आपकी आवाज़ अभी भी स्पष्ट नहीं आ रही है। आप हिन्दी, तमिल या अंग्रेज़ी में बात कर सकते हैं, या बाद में कॉलबैक समय बता सकते हैं।",
    },
    "silence_disconnect": {
        "en": "Since I haven't heard back, I will gently close this call for now and send your cart link over message. Have a wonderful day!",
        "ta": "தற்போது பதில் கிடைக்காததால் இந்த அழைப்பை மரியாதையுடன் முடிக்கிறேன். உங்கள் கார்ட் இணைப்பைச் செய்தியாக அனுப்புகிறோம். நன்றி!",
        "hi": "अभी उत्तर न मिलने के कारण मैं यह कॉल विनम्रतापूर्वक समाप्त कर रही हूँ। हम आपका कार्ट लिंक संदेश में भेज देंगे। आपका दिन शुभ हो!",
    },
    "unclear_retry": {
        "en": "I beg your pardon, I didn't catch that clearly. Could you please repeat your product choice or budget in English, Tamil, or Hindi?",
        "ta": "மன்னிக்கவும், நீங்கள் சொன்னது தெளிவாகப் புரியவில்லை. தயவுசெய்து மீண்டும் ஒருமுறை மெதுவாகச் சொல்ல முடியுமா?",
        "hi": "माफ़ कीजिए, मैं आपकी बात स्पष्ट समझ नहीं पाई। क्या आप कृपया अपना प्रोडक्ट या बजट दोबारा बता सकते हैं?",
    },
    "unclear_fail": {
        "en": "I am so sorry for the connection issue. Let me connect you with a human shopping specialist to complete your order smoothly. Thank you!",
        "ta": "இணைப்புத் தடங்கலுக்கு மிகவும் வருந்துகிறேன். எங்கள் ஷாப்பிங் அதிகாரி உங்களை நேரடியாகத் தொடர்பு கொண்டு உதவுவார். நன்றி!",
        "hi": "कनेक्शन में असुविधा के लिए क्षमा चाहती हूँ। मैं अपने वरिष्ठ शॉपिंग विशेषज्ञ से आपको कॉल करवाती हूँ। धन्यवाद!",
    },
    "off_topic": {
        "en": "That is a fun question! While I specialize in VeloraCart shopping and deals, I would love to help you lock in your best offer today. ",
        "ta": "நல்ல கேள்வி! நான் VeloraCart ஷாப்பிங் மற்றும் சலுகைகளுக்கான ஆலோசகர் என்பதால், உங்கள் சிறந்த ஆர்டரைத் தேர்வுசெய்ய உதவ விரும்புகிறேன். ",
        "hi": "बहुत अच्छा सवाल है! चूँकि मैं VeloraCart शॉपिंग और ऑफर्स में आपकी सहायता के लिए हूँ, आइए आपका बेहतरीन डील फाइनल करते हैं। ",
    },
    "requirement_changed": {
        "en": "Of course, tastes and needs change! I have gently updated your wishlist from {old_product} to {new_product} without losing your other details. ",
        "ta": "நிச்சயமாக, விருப்பங்கள் மாறுவது இயல்பே! உங்கள் மற்ற விவரங்களைப் பாதுகாத்து, உங்கள் தேர்வை {old_product} என்பதிலிருந்து {new_product} என மாற்றியுள்ளேன். ",
        "hi": "जी बिल्कुल, पसंद बदलना स्वाभाविक है! आपकी बाकी जानकारी सुरक्षित रखते हुए मैंने आपकी पसंद {old_product} से बदलकर {new_product} कर दी है। ",
    },
    "contradiction_budget": {
        "en": "Just to make sure I pick the exact right match—earlier you mentioned {old_val}, and now you mentioned {new_val}. Which budget should I apply for your {product}?",
        "ta": "சரியான பொருளைத் தேர்ந்தெடுக்க ஒரு சிறிய உறுதிப்படுத்தல்—முன்பு {old_val} என்று கூறினீர்கள், இப்போது {new_val} என்கிறீர்கள். உங்கள் {product} தேர்வுக்கு எதைப் பதிவு செய்யட்டும்?",
        "hi": "सही प्रोडक्ट चुनने के लिए कृपया स्पष्ट करें—पहले आपने {old_val} बताया था और अभी {new_val} कहा है। आपके {product} के लिए मैं कौन सा बजट दर्ज करूँ?",
    },
    "contradiction_interest": {
        "en": "I completely respect your choice—earlier you seemed ready to schedule delivery or a callback, and now it sounds like you may want to skip. Should I clear your cart reminder or confirm a callback?",
        "ta": "உங்கள் விருப்பத்திற்கு முழு மதிப்பளிக்கிறேன்—முன்பு டெலிவரி நேரம் குறித்து பேசினீர்கள், இப்போது வேண்டாம் எனத் தோன்றுகிறது. இதை முடித்துவிடலாமா அல்லது பிறகு அழைக்கலாமா?",
        "hi": "मैं आपकी पसंद का पूरा सम्मान करती हूँ—पहले आप डिलीवरी या कॉलबैक के लिए सहमत थे, और अब शायद आगे नहीं बढ़ना चाहते। क्या मैं रिमाइंडर बंद कर दूँ या कॉलबैक तय करूँ?",
    },
    "opt_out": {
        "en": "Thank you for letting me know so politely. I have paused cart reminders respectfully. Wishing you a lovely day ahead!",
        "ta": "தெளிவாகத் தெரிவித்தமைக்கு நன்றி. கார்ட் நினைவூட்டல்களை மரியாதையுடன் நிறுத்திவிட்டேன். இனிய நாளாக அமைய வாழ்த்துக்கள்!",
        "hi": "स्पष्ट रूप से बताने के लिए धन्यवाद। मैंने आपके कार्ट रिमाइंडर सम्मानपूर्वक बंद कर दिए हैं। आपका दिन शुभ हो!",
    },
    "qualified_wrap": {
        "en": "Thank you so much, {name}! Your {product} ({budget}) selection is ready with promo code {promo}. Our concierge will reach out at {callback} to confirm delivery. Anything else I can help with?",
        "ta": "மிக்க நன்றி, {name}! உங்கள் {product} ({budget}) தேர்வு {promo} சலுகையுடன் தயாராக உள்ளது. {callback} நேரத்தில் எங்கள் குழு உங்களை அழைக்கும். வேறு ஏதேனும் உதவ வேண்டுமா?",
        "hi": "बहुत-बहुत धन्यवाद, {name} जी! आपका {product} ({budget}) चुनाव प्रोमो कोड {promo} के साथ तैयार है। डिलीवरी कन्फर्म करने के लिए हमारी टीम {callback} पर कॉल करेगी। क्या कोई और सहायता चाहिए?",
    },
}

CATEGORY_LABELS_MULTILINGUAL: dict[str, dict[str, str]] = {
    "electronics": {"en": "Smartphones & Laptops", "ta": "ஸ்மார்ட்போன் & லேப்டாப்", "hi": "स्मार्टफोन और लैपटॉप"},
    "appliances": {"en": "Smart Home Appliances", "ta": "வீட்டு உபயோகப் பொருட்கள்", "hi": "होम अप्लायंसेस"},
    "fashion": {"en": "Fashion & Footwear", "ta": "ஃபேஷன் & காலணிகள்", "hi": "फैशन और फुटवियर"},
    "beauty": {"en": "Beauty & Wellness", "ta": "அழகு & ஆரோக்கியம்", "hi": "ब्यूटी और वेलनेस"},
    "furniture": {"en": "Workspace & Furniture", "ta": "பர்னிச்சர் & மேசை", "hi": "फर्नीचर और वर्कस्पेस"},
    "order_support": {"en": "Warranty & Exchange Upgrade", "ta": "வாரண்டி & மாற்றம்", "hi": "वारंटी और एक्सचेंज"},
}

CATEGORY_KEYWORDS: dict[str, list[str]] = {
    "electronics": [
        "laptop", "phone", "smartphone", "mobile", "earbuds", "headphones", "tablet", "electronics",
        "லேப்டாப்", "போன்", "மொபைல்", "கணினி", "ஹெட்போன்",
        "लैपटॉप", "फोन", "स्मार्टफोन", "मोबाइल", "इयरबड्स",
    ],
    "appliances": [
        "tv", "television", "washing machine", "fridge", "refrigerator", "ac", "air conditioner", "appliance", "microwave",
        "டிவி", "பிரிட்ஜ்", "வாஷிங்", "ஏசி",
        "टीवी", "फ्रिज", "वॉशिंग मशीन", "एसी", "अपलायंस",
    ],
    "fashion": [
        "shirt", "saree", "dress", "jacket", "shoes", "sneakers", "fashion", "clothes", "kurta", "watch",
        "சட்டை", "புடவை", "துணி", "ஷூ", "காலணி", "thuni", "sattai",
        "कपड़े", "शर्ट", "जूते", "साड़ी", "जैकेट", "फैशन", "kapde", "joota",
    ],
    "beauty": [
        "skincare", "serum", "perfume", "beauty", "grooming", "cream", "wellness", "cosmetics",
        "அழகு", "கிரீம்", "வாசனை",
        "स्किनकेयर", "परफ्यूम", "ब्यूटी", "क्रीम",
    ],
    "furniture": [
        "chair", "desk", "table", "sofa", "bed", "furniture", "ergonomic", "wardrobe",
        "நாற்காலி", "மேசை", "சோபா", "பர்னிச்சர்",
        "कुर्सी", "मेज", "सोफा", "फर्नीचर",
    ],
    "order_support": [
        "exchange", "warranty", "return", "replace", "care pass", "protection",
        "வாரண்டி", "மாற்றம்", "ரிட்டர்ன்",
        "वारंटी", "एक्सचेंज", "रिटर्न",
    ],
}

OFF_TOPIC_KEYWORDS = [
    "weather", "rain", "cricket", "score", "match", "movie", "song", "joke",
    "recipe", "biryani", "news", "politics", "traffic",
    "வானிலை", "கிரிக்கெட்", "சினிமா", "நகைச்சுவை", "மழை",
    "मौसम", "क्रिकेट", "फिल्म", "चुटकुला", "खाना",
]

CHANGE_SIGNALS = [
    "actually", "changed my mind", "change to", "instead", "rather", "switch to",
    "no wait", "correction", "not that", "make it", "earlier i said",
    "இல்லை", "மாற்ற", "பதிலாக", "மாத்திடுங்க", "illa", "maathunga",
    "नहीं", "बदल", "बजाय", "अरे नहीं", "दूसरा", "nahi", "badal",
]

UNCLEAR_PATTERNS = re.compile(r"^[\W_]*(?:uh+|um+|hmm+|\?+|\.+|noise|static|inaudible|hello\??)?[\W_]*$", re.IGNORECASE)


def format_inr(amount: int) -> str:
    if amount >= 100_000:
        return f"₹{amount / 100_000:.2f} Lakhs"
    return f"₹{amount:,}"


def extract_budget(text: str) -> tuple[str | None, int | None]:
    cleaned = text.replace(",", "").strip()
    patterns = [
        (r"(\d+(?:\.\d+)?)\s*(?:l|lac|lacs|lakh|lakhs|லட்சம்|latcham|laksham|लाख)(?=\s|[.,!?]|$)", 100_000),
        (r"(\d+(?:\.\d+)?)\s*(?:k|thousand|ஆயிரம்|aayiram|हज़ार|हजार|hazar)(?=\s|[.,!?]|$)", 1_000),
        (r"(?:rs\.?|inr|₹)\s*(\d{3,8})(?=\s|[.,!?]|$)", 1),
        (r"\b(\d{4,8})\b", 1),
    ]
    for pat, mult in patterns:
        m = re.search(pat, cleaned, re.IGNORECASE)
        if m:
            val = int(float(m.group(1)) * mult)
            return format_inr(val), val
    return None, None


def extract_name(text: str) -> str | None:
    patterns = [
        (r"(?:my name is|call me)\s+([A-Za-z][A-Za-z\s]{1,28}?)(?:[,.!]|$|\s+(?:and|from|looking|calling|need|want))", True),
        (r"(?:i am|i'm|this is)\s+([A-Za-z][A-Za-z\s]{1,28}?)(?:[,.!]|$|\s+(?:and|from|looking|calling|need|want))", False),
        (r"(?:என் பெயர்)\s+([^\s,.!?]{2,24})", True),
        (r"(?:நான்)\s+([^\s,.!?]{2,24})", False),
        (r"(?:मेरा नाम)\s+([^\s,.!?]{2,24})", True),
        (r"(?:मैं)\s+([^\s,.!?]{2,24})", False),
        (r"(?:peru|peyar|naam)\s+([A-Za-z]{2,24})", True),
    ]
    blocked = {
        "interested", "calling", "looking", "tara", "good", "fine", "speaking",
        "here", "sorry", "not", "ready", "confused", "very", "really", "so",
        "quite", "extremely", "currently", "already", "still", "just", "also",
        "exploring", "comparing", "thinking", "glad", "happy", "available",
        "sure", "ok", "okay", "only", "unable", "back", "muted", "shopping",
    }
    for pat, _explicit in patterns:
        m = re.search(pat, text, re.IGNORECASE)
        if m:
            candidate = m.group(1).strip(" .,!?")
            words = [w.lower() for w in candidate.split()]
            if any(w in blocked for w in words):
                continue
            if len(candidate) >= 2:
                return candidate.title() if candidate.isascii() else candidate
    return None


def extract_callback_time(text: str) -> str | None:
    patterns = [
        r"\b(today|tomorrow|monday|tuesday|wednesday|thursday|friday|saturday|sunday)(?:\s+(?:at|around|morning|afternoon|evening))?(?:\s+\d{1,2}(?::\d{2})?\s*(?:am|pm)?)?",
        r"\b(\d{1,2}(?::\d{2})?\s*(?:am|pm))\b",
        r"\b(morning|afternoon|evening|weekend|tonight|after\s+\d{1,2}\s*(?:am|pm)?)\b",
        r"(நாளை|இன்று|மாலை|காலை|\d{1,2}\s*மணி)",
        r"(कल|आज|सुबह|शाम|\d{1,2}\s*बजे)",
    ]
    for pat in patterns:
        m = re.search(pat, text, re.IGNORECASE)
        if m:
            return m.group(0).strip()
    return None


def extract_interest(text: str) -> str | None:
    lower = text.lower()
    neg_phrases = [
        "not interested", "no thanks", "don't call", "do not call", "cancel",
        "stop calling", "don't want", "not looking", "drop it", "remove cart",
        "வேண்டாம்", "விருப்பம் இல்லை", "vendaam",
        "नहीं चाहिए", "रुचि नहीं", "मत कॉल",
    ]
    if any(p in lower for p in neg_phrases):
        return "not_interested"

    high_phrases = [
        "very interested", "definitely", "urgent", "buy", "order now", "checkout",
        "proceed", "deliver", "call me", "confirm", "yes please", "book",
        "நிச்சயமாக", "அவசரம்", "ஆர்டர்", "தொடரலாம்", "வாங்க",
        "ज़रूर", "तुरंत", "ऑर्डर", "बहुत रुचि", "हाँ बिल्कुल", "खरीदना",
    ]
    if any(p in lower for p in high_phrases):
        return "high"

    med_phrases = [
        "exploring", "checking", "maybe", "thinking", "comparing", "tell me more",
        "discount", "offer", "price", "பார்க்கிறேன்", "தெரிந்து", "जानना", "सोच",
    ]
    if any(p in lower for p in med_phrases):
        return "medium"
    return None


def extract_product(text: str) -> str | None:
    lower = text.lower()
    for cat_key, keywords in CATEGORY_KEYWORDS.items():
        for kw in keywords:
            if kw.isascii():
                if re.search(rf"\b{re.escape(kw)}\b", lower):
                    return cat_key
            elif kw in lower:
                return cat_key
    return None


def detect_sentiment(
    text: str,
    interest: str | None = None,
    interrupted: bool = False,
    clarifying: bool = False,
) -> str:
    lower = text.lower()
    if interest == "not_interested" or any(w in lower for w in ("angry", "annoyed", "stop calling", "waste")):
        return "declining"
    if clarifying or any(w in lower for w in ("confused", "wait", "actually", "changed my mind", "expensive", "புரியல", "समझ")):
        return "hesitant"
    if interrupted or interest == "high" or any(w in lower for w in ("thank", "great", "love", "please", "நன்றி", "धन्यवाद")):
        return "receptive"
    if any(w in lower for w in ("discount", "offer", "price", "how", "compare", "எவ்வளவு", "कितना")):
        return "curious"
    return "receptive"


def compute_ecommerce_offer(lead: dict[str, Any]) -> dict[str, Any] | None:
    """Create a dynamic smart-cart product match, promo discount, and loyalty reward preview."""
    req = lead.get("requirement")
    amount = lead.get("budget_inr")
    if not req or not amount or amount <= 0:
        return None
    rules = load_rules()
    cfg = rules["products"].get(req)
    if not cfg:
        return None

    catalog_picks = {
        "electronics": ("AeroBook Pro 14 OLED" if amount >= 45000 else "NovaPhone 5G Ultra"),
        "appliances": ("CrystalVision 55\" 4K QLED TV" if amount >= 35000 else "EcoWash Inverter 7kg"),
        "fashion": ("Heritage Silk & Tailored Capsule" if amount >= 8000 else "UrbanStride Sneakers + Jacket"),
        "beauty": ("Botanical Radiance Luxury Ritual" if amount >= 5000 else "Daily HydraCare Essential Kit"),
        "furniture": ("ErgoFlow Mesh Chair + Oak Desk" if amount >= 25000 else "Studio Compact Study Desk"),
        "order_support": "VeloraCare 2-Year Total Protection",
    }
    discount_pct = cfg.get("discount_pct", 10)
    savings = int(round(amount * (discount_pct / 100.0)))
    final_price = max(0, amount - savings)
    loyalty_coins = max(50, int(final_price / 100))

    return {
        "category_label": cfg["label"],
        "recommended_item": catalog_picks.get(req, cfg["label"]),
        "original_budget": format_inr(amount),
        "promo_code": cfg.get("promo_code", "VELORA10"),
        "discount_pct": discount_pct,
        "savings_formatted": format_inr(savings),
        "final_price_formatted": format_inr(final_price),
        "delivery_eta": cfg.get("delivery_eta", "Express Delivery"),
        "loyalty_coins": loyalty_coins,
        "tier": "VIP Express Cart" if amount >= cfg.get("high_value_inr", 25000) else "Smart Saver Cart",
    }


def _try_cloud_llm(text: str, active_language: str, lead: dict[str, Any], history: list[dict[str, Any]]) -> str | None:
    gemini_key = get_setting("GEMINI_API_KEY")
    openai_key = get_setting("OPENAI_API_KEY")
    groq_key = get_setting("GROQ_API_KEY")
    if not (gemini_key or openai_key or groq_key):
        return None
    lang_name = LANGUAGE_NAMES.get(active_language, "English")
    recent_turns = "\n".join(f"{t['speaker']}: {t['text']}" for t in history[-6:])
    system_prompt = (
        f"You are Tara, a warm, professional, gentle e-commerce shopping concierge at VeloraCart. "
        f"Respond strictly in {lang_name} in 2-3 concise voice-friendly sentences. "
        f"Context: {json.dumps(lead, ensure_ascii=False)}.\nHistory:\n{recent_turns}\nShopper: {text}"
    )
    try:
        if gemini_key:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.0-flash:generateContent?key={gemini_key}"
            req = urllib.request.Request(url, data=json.dumps({"contents": [{"parts": [{"text": system_prompt}]}]}).encode(), headers={"Content-Type": "application/json"}, method="POST")
            with urllib.request.urlopen(req, timeout=8) as resp:
                return json.loads(resp.read().decode())["candidates"][0]["content"]["parts"][0]["text"].strip()
        api_url = "https://api.openai.com/v1/chat/completions" if openai_key else "https://api.groq.com/openai/v1/chat/completions"
        token = openai_key or groq_key
        model = "gpt-4o-mini" if openai_key else "llama-3.3-70b-versatile"
        req = urllib.request.Request(api_url, data=json.dumps({"model": model, "messages": [{"role": "system", "content": system_prompt}, {"role": "user", "content": text}], "temperature": 0.4, "max_tokens": 180}).encode(), headers={"Content-Type": "application/json", "Authorization": f"Bearer {token}"}, method="POST")
        with urllib.request.urlopen(req, timeout=8) as resp:
            return json.loads(resp.read().decode())["choices"][0]["message"]["content"].strip()
    except (urllib.error.URLError, KeyError, IndexError, TimeoutError, ValueError):
        return None


def analyze_turn(
    text: str,
    current_language: str,
    lead: dict[str, Any],
    history: list[dict[str, Any]],
    pending_clarification: dict[str, Any] | None = None,
    interrupted: bool = False,
) -> dict[str, Any]:
    rules = load_rules()
    new_lang, lang_switched = detect_language(text, current_language)

    if UNCLEAR_PATTERNS.match(text.strip()):
        return {
            "language": new_lang,
            "language_switched": lang_switched,
            "intent": "unclear_input",
            "event_type": "unclear_retry",
            "sentiment": "hesitant",
            "updates": {},
            "revisions": [],
            "pending_clarification": pending_clarification,
            "reply": None,
            "opt_out": False,
        }

    new_name = extract_name(text)
    new_prod = extract_product(text)
    new_budget_raw, new_budget_inr = extract_budget(text)
    new_interest = extract_interest(text)
    new_callback = extract_callback_time(text)
    lower = text.lower()
    is_change_signal = any(sig in lower for sig in CHANGE_SIGNALS)
    is_off_topic = any(kw in lower for kw in OFF_TOPIC_KEYWORDS) and not new_prod and not new_budget_inr

    updates: dict[str, Any] = {}
    revisions: list[dict[str, Any]] = []
    event_type = "interruption" if interrupted else ("language_switch" if lang_switched else "normal")
    intent = "provide_details"
    prefix = ""

    if interrupted:
        prefix += PROMPTS["interruption_ack"][new_lang]
    if lang_switched:
        prefix += PROMPTS["language_switched"][new_lang]

    if pending_clarification:
        ctype = pending_clarification.get("type")
        if ctype == "budget" and new_budget_inr is not None:
            revisions.append({"field": "budget", "old": lead.get("budget_raw"), "new": new_budget_raw, "reason": "clarified_contradiction"})
            updates["budget_raw"] = new_budget_raw
            updates["budget_inr"] = new_budget_inr
            pending_clarification = None
            event_type = "contradiction_resolved"
            intent = "clarify_budget"
        elif ctype == "interest":
            if new_interest == "not_interested" or any(w in lower for w in ("close", "no", "stop", "வேண்டாம்", "नहीं")):
                updates["interest_level"] = "not_interested"
                return {
                    "language": new_lang, "language_switched": lang_switched, "intent": "opt_out",
                    "event_type": "customer_declined", "sentiment": "declining", "updates": updates,
                    "revisions": revisions, "pending_clarification": None,
                    "reply": prefix + PROMPTS["opt_out"][new_lang], "opt_out": True,
                }
            if new_callback or new_interest in ("high", "medium") or any(w in lower for w in ("callback", "schedule", "yes", "deliver", "ஆம்", "हाँ")):
                updates["interest_level"] = new_interest or "medium"
                if new_callback:
                    updates["preferred_callback_time"] = new_callback
                pending_clarification = None
                event_type = "contradiction_resolved"
                intent = "confirm_callback"

    if is_off_topic:
        follow_q = _next_discovery_question(new_lang, {**lead, **updates})
        return {
            "language": new_lang, "language_switched": lang_switched, "intent": "off_topic_question",
            "event_type": "off_topic", "sentiment": "curious", "updates": updates,
            "revisions": revisions, "pending_clarification": pending_clarification,
            "reply": prefix + PROMPTS["off_topic"][new_lang] + follow_q, "opt_out": False,
        }

    if new_interest == "not_interested" and not new_prod:
        prior_engaged = lead.get("preferred_callback_time") or lead.get("interest_level") == "high"
        if prior_engaged and event_type != "contradiction_resolved":
            return {
                "language": new_lang, "language_switched": lang_switched, "intent": "contradiction_interest",
                "event_type": "contradiction", "sentiment": "hesitant", "updates": updates,
                "revisions": revisions, "pending_clarification": {"type": "interest"},
                "reply": prefix + PROMPTS["contradiction_interest"][new_lang], "opt_out": False,
            }
        updates["interest_level"] = "not_interested"
        return {
            "language": new_lang, "language_switched": lang_switched, "intent": "opt_out",
            "event_type": "customer_declined", "sentiment": "declining", "updates": updates,
            "revisions": revisions, "pending_clarification": None,
            "reply": prefix + PROMPTS["opt_out"][new_lang], "opt_out": True,
        }

    if new_name:
        updates["customer_name"] = new_name
    if new_callback:
        updates["preferred_callback_time"] = new_callback
    if new_interest:
        updates["interest_level"] = new_interest
    elif (new_prod or new_budget_inr or new_callback) and not lead.get("interest_level"):
        updates["interest_level"] = "high" if new_callback else "medium"

    old_prod = lead.get("requirement")
    if new_prod and old_prod and new_prod != old_prod:
        old_label = CATEGORY_LABELS_MULTILINGUAL.get(old_prod, {}).get(new_lang, old_prod)
        new_label = CATEGORY_LABELS_MULTILINGUAL.get(new_prod, {}).get(new_lang, new_prod)
        revisions.append({"field": "requirement", "old": old_prod, "new": new_prod, "reason": "mid_call_category_change"})
        updates["requirement"] = new_prod
        updates["requirement_label"] = rules["products"][new_prod]["label"]
        if new_budget_inr is not None:
            revisions.append({"field": "budget", "old": lead.get("budget_raw"), "new": new_budget_raw, "reason": "updated_with_new_category"})
            updates["budget_raw"] = new_budget_raw
            updates["budget_inr"] = new_budget_inr
        event_type = "requirement_change"
        intent = "change_requirement"
        prefix += PROMPTS["requirement_changed"][new_lang].format(old_product=old_label, new_product=new_label)
    elif new_prod and not old_prod:
        updates["requirement"] = new_prod
        updates["requirement_label"] = rules["products"][new_prod]["label"]

    old_budget_inr = lead.get("budget_inr")
    if new_budget_inr is not None and old_budget_inr and event_type not in ("requirement_change", "contradiction_resolved") and new_budget_inr != old_budget_inr:
        ratio = max(new_budget_inr, old_budget_inr) / max(1, min(new_budget_inr, old_budget_inr))
        if ratio >= 3.0 and not is_change_signal:
            prod_key = updates.get("requirement") or lead.get("requirement") or "electronics"
            prod_label = CATEGORY_LABELS_MULTILINGUAL.get(prod_key, {}).get(new_lang, "product")
            return {
                "language": new_lang, "language_switched": lang_switched, "intent": "contradiction_budget",
                "event_type": "contradiction", "sentiment": "hesitant", "updates": updates,
                "revisions": revisions, "pending_clarification": {"type": "budget", "old": lead.get("budget_raw"), "new": new_budget_raw},
                "reply": prefix + PROMPTS["contradiction_budget"][new_lang].format(old_val=lead.get("budget_raw"), new_val=new_budget_raw, product=prod_label),
                "opt_out": False,
            }
        revisions.append({"field": "budget", "old": lead.get("budget_raw"), "new": new_budget_raw, "reason": "budget_updated"})
        updates["budget_raw"] = new_budget_raw
        updates["budget_inr"] = new_budget_inr
    elif new_budget_inr is not None and not old_budget_inr:
        updates["budget_raw"] = new_budget_raw
        updates["budget_inr"] = new_budget_inr

    merged_lead = {**lead, **updates}
    cloud_reply = _try_cloud_llm(text, new_lang, merged_lead, history)
    reply = prefix + (cloud_reply or _build_ecommerce_reply(new_lang, merged_lead, updates, rules, text))

    return {
        "language": new_lang,
        "language_switched": lang_switched,
        "intent": intent,
        "event_type": event_type,
        "sentiment": detect_sentiment(text, new_interest, interrupted, pending_clarification is not None),
        "updates": updates,
        "revisions": revisions,
        "pending_clarification": pending_clarification,
        "reply": reply,
        "opt_out": False,
    }


def _build_ecommerce_reply(lang: str, lead: dict[str, Any], updates: dict[str, Any], rules: dict[str, Any], raw_text: str) -> str:
    prod_key = lead.get("requirement")
    prod_cfg = rules["products"].get(prod_key) if prod_key else None
    prod_local = CATEGORY_LABELS_MULTILINGUAL.get(prod_key or "", {}).get(lang, "")

    if any(w in raw_text.lower() for w in ("delivery", "shipping", "return", "warranty", "fast", "டெலிவரி", "வாரண்டி", "डिलीवरी", "वारंटी")):
        eta = prod_cfg.get("delivery_eta", "Express 24-48 Hour Delivery") if prod_cfg else "Express 24-48 Hour Delivery"
        del_msg = {
            "en": f"We offer {eta} with an easy 7-day no-questions-asked replacement and 1-year brand warranty. ",
            "ta": f"{eta} வசதியுடன் 7 நாட்கள் எளிதான மாற்றும் வசதி மற்றும் 1 ஆண்டு வாரண்டியும் வழங்குகிறோம். ",
            "hi": f"हम {eta}, 7-दिन आसान एक्सचेंज और 1 साल की ब्रांड वारंटी देते हैं। ",
        }[lang]
        return del_msg + _next_discovery_question(lang, lead)

    if any(w in raw_text.lower() for w in ("recommend", "best", "suggest", "which one", "பரிந்துரை", "सुझाव")):
        offer = compute_ecommerce_offer(lead)
        pick = offer["recommended_item"] if offer else (prod_local or "AeroBook Pro 14 OLED")
        rec_msg = {
            "en": f"Based on your preference, I gently recommend {pick}—it is top-rated and eligible for express promo savings. ",
            "ta": f"உங்கள் விருப்பத்திற்கு ஏற்ப {pick} சிறந்த தேர்வாக இருக்கும்—சிறப்புத் தள்ளுபடியும் உள்ளது. ",
            "hi": f"आपकी पसंद के अनुसार मैं {pick} की सलाह दूँगी—यह टॉप-रेटेड है और इस पर प्रोमो छूट भी लागू है। ",
        }[lang]
        return rec_msg + _next_discovery_question(lang, lead)

    if any(w in raw_text.lower() for w in ("discount", "offer", "promo", "coupon", "price", "தள்ளுபடி", "சலுகை", "छूट", "ऑफर")):
        promo = prod_cfg.get("promo_code", "VELORA10") if prod_cfg else "VELORA10"
        pct = prod_cfg.get("discount_pct", 10) if prod_cfg else 10
        offer_msg = {
            "en": f"We have an exclusive {pct}% savings code ({promo}) available on {prod_local or 'your cart'}! ",
            "ta": f"உங்கள் {prod_local or 'கார்ட்'} தேர்வுக்கு {pct}% சிறப்புத் தள்ளுபடி குறியீடு ({promo}) உள்ளது! ",
            "hi": f"आपके {prod_local or 'कार्ट'} के लिए {pct}% की विशेष छूट का प्रोमो कोड ({promo}) उपलब्ध है! ",
        }[lang]
        return offer_msg + _next_discovery_question(lang, lead)

    if lead.get("customer_name") and lead.get("requirement") and lead.get("budget_raw") and lead.get("preferred_callback_time"):
        promo = prod_cfg.get("promo_code", "VELORA10") if prod_cfg else "VELORA10"
        return PROMPTS["qualified_wrap"][lang].format(
            name=lead["customer_name"], product=prod_local, budget=lead["budget_raw"],
            promo=promo, callback=lead["preferred_callback_time"],
        )

    ack: list[str] = []
    if updates.get("customer_name"):
        ack.append({"en": f"Wonderful to assist you, {updates['customer_name']}. ", "ta": f"உங்களுக்கு உதவுவதில் மகிழ்ச்சி, {updates['customer_name']}. ", "hi": f"आपकी सहायता करके बहुत अच्छा लगा, {updates['customer_name']} जी। "}[lang])
    if updates.get("requirement") and not any(s in raw_text.lower() for s in CHANGE_SIGNALS):
        ack.append({"en": f"I have picked out top {prod_local} options for you. ", "ta": f"உங்களுக்காக சிறந்த {prod_local} தேர்வுகளை எடுத்துள்ளேன். ", "hi": f"मैंने आपके लिए बेहतरीन {prod_local} विकल्प चुन लिए हैं। "}[lang])
    if updates.get("budget_raw"):
        ack.append({"en": f"Budget of {updates['budget_raw']} noted with express promo eligibility. ", "ta": f"{updates['budget_raw']} பட்ஜெட்டுடன் சிறப்புச் சலுகையும் சேர்க்கப்பட்டுள்ளது. ", "hi": f"{updates['budget_raw']} का बजट और प्रोमो ऑफर दर्ज कर लिया गया है। "}[lang])

    return "".join(ack) + _next_discovery_question(lang, lead)


def _next_discovery_question(lang: str, lead: dict[str, Any]) -> str:
    if not lead.get("customer_name"):
        return {"en": "May I kindly ask your good name to personalize your cart offers?", "ta": "உங்கள் ஆர்டரைத் தொடங்க உங்கள் பெயரைத் தெரிந்துகொள்ளலாமா?", "hi": "क्या मैं आपका शुभ नाम जान सकती हूँ ताकि आपके ऑफर दिखा सकूँ?"}[lang]
    if not lead.get("requirement"):
        return {"en": "Which category are you shopping for today—Smartphones & Laptops, Appliances, Fashion, Beauty, Furniture, or Warranty Support?", "ta": "இன்று எந்தப் பிரிவில் பொருள் தேடுகிறீர்கள்—மொபைல்/லேப்டாப், வீட்டு உபயோகப் பொருட்கள், ஃபேஷன், அழகு அல்லது பர்னிச்சர்?", "hi": "आज आप किस कैटेगरी में शॉपिंग कर रहे हैं—स्मार्टफोन/लैपटॉप, अप्लायंसेस, फैशन, ब्यूटी या फर्नीचर?"}[lang]
    if not lead.get("budget_raw"):
        return {"en": "Around what budget range would you feel comfortable spending?", "ta": "சுமார் எவ்வளவு பட்ஜெட்டில் வாங்க விரும்புகிறீர்கள்?", "hi": "लगभग कितने बजट में आप खरीदना पसंद करेंगे?"}[lang]
    if not lead.get("preferred_callback_time"):
        return {"en": "When would be the best time for a quick order confirmation call or delivery slot?", "ta": "டெலிவரி அல்லது ஆர்டர் உறுதிப்படுத்தல் அழைப்பிற்கு எந்த நேரம் வசதியாக இருக்கும்?", "hi": "डिलीवरी स्लॉट या ऑर्डर कन्फर्मेशन कॉल के लिए कौन सा समय सुविधाजनक रहेगा?"}[lang]
    return {"en": "Would you like me to lock in your voice-cart promo code and delivery slot?", "ta": "உங்கள் தள்ளுபடி குறியீடு மற்றும் டெலிவரி நேரத்தை உறுதிசெய்யலாமா?", "hi": "क्या मैं आपका प्रोमो कोड और डिलीवरी स्लॉट कन्फर्म कर दूँ?"}[lang]
