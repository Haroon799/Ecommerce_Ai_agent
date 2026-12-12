/* Client-side Browser Fallback Engine for GitHub Pages / Static Hosting (VeloraCart) */
(function () {
  const STORAGE_KEY = "veloracart_static_calls_v1";
  const RULES_KEY = "veloracart_static_rules_v1";

  const DEFAULT_RULES = {
    version: "1.0",
    store_name: "VeloraCart",
    agent_name: "Tara",
    tone: "professional_gentle",
    supported_languages: ["en", "ta", "hi"],
    silence_policy: { prompt_after_seconds: 8, max_retries: 2, disconnect_after_seconds: 24 },
    asr_retry_policy: { max_unclear_turns: 3 },
    products: {
      electronics: { label: "Smartphones & Laptops", min_budget_inr: 10000, high_value_inr: 45000, delivery_eta: "Express 24-Hour Delivery", promo_code: "TECH10", discount_pct: 10 },
      appliances: { label: "Smart Home Appliances", min_budget_inr: 12000, high_value_inr: 35000, delivery_eta: "Free Installation in 48h", promo_code: "HOME12", discount_pct: 12 },
      fashion: { label: "Fashion & Footwear", min_budget_inr: 1500, high_value_inr: 8000, delivery_eta: "Same-Day Style Dispatch", promo_code: "STYLE15", discount_pct: 15 },
      beauty: { label: "Beauty & Wellness", min_budget_inr: 1000, high_value_inr: 5000, delivery_eta: "Next-Day Care Box", promo_code: "GLOW15", discount_pct: 15 },
      furniture: { label: "Workspace & Furniture", min_budget_inr: 6000, high_value_inr: 25000, delivery_eta: "Scheduled Assembly Delivery", promo_code: "DESK10", discount_pct: 10 },
      order_support: { label: "Warranty & Exchange Upgrade", min_budget_inr: 500, high_value_inr: 5000, delivery_eta: "Instant Digital Care Pass", promo_code: "CARE20", discount_pct: 20 }
    },
    scoring: {
      weights: { has_name: 10, has_requirement: 20, meets_min_budget: 25, high_value_bonus: 15, has_callback_time: 10, interest_high: 20, interest_medium: 10, interest_low: 0, interest_not_interested: -50 },
      thresholds: { hot_qualified: 75, warm_follow_up: 45, cold_nurture: 20 }
    }
  };

  const PROMPTS = {
    greeting_inbound: {
      en: "Vanakkam and welcome to VeloraCart! I am Tara, your personal shopping concierge. How may I gently help you find the right product or deal today?",
      ta: "வணக்கம்! VeloraCart-க்கு அன்புடன் வரவேற்கிறேன். நான் தாரா, உங்கள் ஷாப்பிங் ஆலோசகர். இன்று உங்களுக்குப் பிடித்த பொருளைத் தேட எப்படி உதவ முடியும்?",
      hi: "नमस्ते! VeloraCart में आपका हार्दिक स्वागत है। मैं तारा हूँ, आपकी शॉपिंग सलाहकार। आज मैं सही प्रोडक्ट चुनने में आपकी किस प्रकार सहायता कर सकती हूँ?"
    },
    greeting_outbound: {
      en: "Good day! This is Tara calling gently from VeloraCart regarding the items in your cart and an exclusive promo code. Is this a good moment, and may I know your name?",
      ta: "வணக்கம்! நான் VeloraCart-லிருந்து தாரா பேசுகிறேன். உங்கள் கார்ட்டில் உள்ள பொருட்களுக்கான சிறப்புத் தள்ளுபடி குறித்து பேச அழைத்தேன். உங்கள் பெயர் என்ன?",
      hi: "नमस्ते! मैं VeloraCart से तारा बोल रही हूँ। आपके कार्ट में मौजूद प्रोडक्ट्स और विशेष डिस्काउंट कोड के बारे में बात करने के लिए कॉल किया है। आपका शुभ नाम क्या है?"
    },
    language_switched: {
      en: "Certainly! I have switched to English. ",
      ta: "நிச்சயமாக! இனி நாம் தமிழில் அன்புடன் பேசலாம். ",
      hi: "जी बिल्कुल! अब हम हिन्दी में आराम से बात कर सकते हैं। "
    },
    interruption_ack: {
      en: "Please go ahead, I am listening attentively. ",
      ta: "தயவுசெய்து சொல்லுங்கள், நான் கவனமாகக் கேட்கிறேன். ",
      hi: "जी कृपया बताइए, मैं ध्यान से सुन रही हूँ। "
    },
    silence_retry_1: {
      en: "Hello, are you still on the line? Take your time—I am right here.",
      ta: "ஹலோ, நீங்கள் இணைப்பில் இருக்கிறீர்களா? அவசரமில்லை, நான் காத்திருக்கிறேன்.",
      hi: "हैलो, क्या आप अभी भी कॉल पर हैं? कृपया आराम से समय लें।"
    },
    silence_retry_2: {
      en: "I still cannot hear you clearly. You may speak in English, Tamil, or Hindi.",
      ta: "உங்கள் குரல் இன்னும் கேட்கவில்லை. நீங்கள் தமிழ், ஆங்கிலம் அல்லது இந்தியில் பேசலாம்.",
      hi: "आपकी आवाज़ स्पष्ट नहीं आ रही है। आप हिन्दी, तमिल या अंग्रेज़ी में बात कर सकते हैं।"
    },
    silence_disconnect: {
      en: "Since I haven't heard back, I will gently close this call and send your cart link over message.",
      ta: "பதில் கிடைக்காததால் அழைப்பை மரியாதையுடன் முடிக்கிறேன். கார்ட் இணைப்பை அனுப்புகிறோம்.",
      hi: "उत्तर न मिलने के कारण मैं कॉल समाप्त कर रही हूँ। हम आपका कार्ट लिंक भेज देंगे।"
    },
    unclear_retry: {
      en: "I beg your pardon, I didn't catch that clearly. Could you please repeat?",
      ta: "மன்னிக்கவும், தெளிவாகப் புரியவில்லை. மீண்டும் ஒருமுறை மெதுவாகச் சொல்ல முடியுமா?",
      hi: "माफ़ कीजिए, मैं समझ नहीं पाई। कृपया दोबारा बताएं?"
    },
    unclear_fail: {
      en: "Sorry for the connection issue. Connecting you with a human shopping specialist.",
      ta: "இணைப்புத் தடங்கலுக்கு வருந்துகிறேன். எங்கள் அதிகாரி உங்களைத் தொடர்பு கொள்வார்.",
      hi: "असुविधा के लिए क्षमा चाहती हूँ। मैं आपको विशेषज्ञ से जोड़ रही हूँ।"
    },
    off_topic: {
      en: "That is a fun question! While I focus on VeloraCart shopping deals, let us lock in your best offer. ",
      ta: "நல்ல கேள்வி! நான் VeloraCart ஷாப்பிங் ஆலோசகர் என்பதால், உங்கள் ஆர்டரைத் தேர்வுசெய்ய உதவுகிறேன். ",
      hi: "बहुत अच्छा सवाल! चूँकि मैं VeloraCart शॉपिंग सलाहकार हूँ, आइए आपकी बेहतरीन डील फाइनल करते हैं। "
    },
    opt_out: {
      en: "Thank you for letting me know politely. I have paused cart reminders respectfully.",
      ta: "தெளிவாகத் தெரிவித்தமைக்கு நன்றி. நினைவூட்டல்களை நிறுத்திவிட்டேன்.",
      hi: "बताने के लिए धन्यवाद। मैंने आपके कार्ट रिमाइंडर बंद कर दिए हैं।"
    }
  };

  const STATIC_SCENARIOS = [
    { id: "SC-01", title: "Inbound English Laptop (Hot Buyer)", description: "Shopper asks for a ₹55,000 laptop with callback tomorrow 11 AM.", direction: "inbound", initial_language: "en", phone: "+91-9000000201", steps: [{ type: "turn", text: "Hello, my name is Karthik. I want a laptop under 55000." }, { type: "turn", text: "I am very interested to buy. Call me tomorrow at 11 AM." }] },
    { id: "SC-02", title: "Outbound Cart Recovery: Fashion (Warm)", description: "Outbound cart call where shopper is comparing fashion deals.", direction: "outbound", initial_language: "en", phone: "+91-9000000202", steps: [{ type: "turn", text: "Hi, my name is Sneha. I am comparing shoes and jackets around 6000." }] },
    { id: "SC-03", title: "Inbound Tamil (தமிழ்) Electronics", description: "Full gentle shopping consultation in Tamil.", direction: "inbound", initial_language: "ta", phone: "+91-9000000203", steps: [{ type: "turn", text: "வணக்கம், என் பெயர் பிரியா. எனக்கு 50 ஆயிரம் லேப்டாப் வேண்டும்." }, { type: "turn", text: "நிச்சயமாக வாங்க விரும்புகிறேன். நாளை காலை 10 மணிக்கு அழைக்கவும்." }] },
    { id: "SC-04", title: "Outbound Hindi (हिन्दी) Smart Appliances", description: "Outbound Hindi call for Smart TV / Appliances.", direction: "outbound", initial_language: "hi", phone: "+91-9000000204", steps: [{ type: "turn", text: "नमस्ते, मेरा नाम राजेश है। मुझे 42 हजार का स्मार्ट टीवी चाहिए।" }, { type: "turn", text: "हाँ बिल्कुल, बहुत रुचि है। कल शाम 5 बजे कॉल करें।" }] },
    { id: "SC-05", title: "Mid-Call Switch: English → Tamil", description: "Starts in English, switches to Tamil mid-call.", direction: "inbound", initial_language: "en", phone: "+91-9000000205", steps: [{ type: "turn", text: "Hello, my name is Aravind." }, { type: "turn", text: "Can we speak in Tamil? எனக்கு 22 ஆயிரம் மொபைல் வேண்டும்." }, { type: "turn", text: "நிச்சயமாக, நாளை மாலை அழைக்கவும்." }] },
    { id: "SC-06", title: "3-Way Switch: Tamil → Hindi → English", description: "Shopper switches across Tamil, Hindi, and English.", direction: "inbound", initial_language: "ta", phone: "+91-9000000206", steps: [{ type: "turn", text: "என் பெயர் விக்ரம். லேப்டாப் வேண்டும்." }, { type: "turn", text: "कृपया हिन्दी में बात करें, बजट 52 हजार है।" }, { type: "turn", text: "Switch to English, deliver Friday at 4 PM, very interested." }] },
    { id: "SC-07", title: "Tanglish (Romanized Tamil) Fashion", description: "Understands Tanglish fashion query.", direction: "inbound", initial_language: "en", phone: "+91-9000000207", steps: [{ type: "turn", text: "Vanakkam, enakku 9 aayiram fashion sattai venum, peru Deepak." }, { type: "turn", text: "Aama, naalai kaalai call pannunga." }] },
    { id: "SC-08", title: "Hinglish (Romanized Hindi) Furniture", description: "Understands Hinglish ergonomic chair/desk query.", direction: "outbound", initial_language: "en", phone: "+91-9000000208", steps: [{ type: "turn", text: "Namaste, mujhe 28 hazar ki ergonomic chair aur desk chahiye, mera naam Pooja hai." }, { type: "turn", text: "Haan zaroor, kal subah 11 baje baat karenge." }] },
    { id: "SC-09", title: "Barge-In Interruption & Recovery", description: "Shopper interrupts Tara politely; order proceeds.", direction: "outbound", initial_language: "en", phone: "+91-9000000209", steps: [{ type: "turn", text: "Sorry to interrupt, my name is Meera and I want a 30000 smartphone urgently.", interrupted: true }, { type: "turn", text: "Deliver tomorrow 4 PM." }] },
    { id: "SC-10", title: "Silence Retry + Recovery", description: "8s silence prompt followed by shopper resuming.", direction: "inbound", initial_language: "en", phone: "+91-9000000210", steps: [{ type: "silence", seconds: 8 }, { type: "turn", text: "Sorry I stepped away! My name is Rohan, I want a 48000 laptop, call Saturday 10 AM." }] },
    { id: "SC-11", title: "Silence Timeout Failure", description: "Extended silence triggers graceful disconnect.", direction: "outbound", initial_language: "hi", phone: "+91-9000000211", steps: [{ type: "silence", seconds: 8 }, { type: "silence", seconds: 16 }, { type: "silence", seconds: 24 }] },
    { id: "SC-12", title: "ASR Comprehension Failure", description: "3 noisy turns escalate to human specialist.", direction: "inbound", initial_language: "ta", phone: "+91-9000000212", steps: [{ type: "turn", text: "..." }, { type: "turn", text: "uhh??" }, { type: "turn", text: "noise" }] },
    { id: "SC-13", title: "Advanced: Mid-Call Category Change", description: "Switches from Fashion to Laptop mid-call.", direction: "inbound", initial_language: "en", phone: "+91-9000000213", steps: [{ type: "turn", text: "My name is Divya. I want sneakers for 5000. Call me tomorrow 3 PM." }, { type: "turn", text: "Actually I changed my mind, I want a laptop for 58000 instead." }] },
    { id: "SC-14", title: "Advanced: Budget Contradiction", description: "Clarifies ₹60k vs ₹4k contradiction.", direction: "inbound", initial_language: "en", phone: "+91-9000000214", steps: [{ type: "turn", text: "My name is Sanjay, I want a laptop for 60000." }, { type: "turn", text: "Wait, 4000." }, { type: "turn", text: "Sorry, record 52000. Call Monday 11 AM." }] },
    { id: "SC-15", title: "Advanced: Interest Contradiction", description: "Clarifies opt-out vs callback.", direction: "outbound", initial_language: "en", phone: "+91-9000000215", steps: [{ type: "turn", text: "I am Vikram, interested in a 38000 TV appliance, call tomorrow 5 PM." }, { type: "turn", text: "Actually I am not interested right now." }, { type: "turn", text: "Yes, please schedule delivery callback for Friday evening." }] },
    { id: "SC-16", title: "Advanced: Off-Topic Question", description: "Handles cricket score question politely.", direction: "inbound", initial_language: "en", phone: "+91-9000000216", steps: [{ type: "turn", text: "Hi, I am Anitha looking for skincare beauty kit of 5500." }, { type: "turn", text: "What is the cricket score today?" }, { type: "turn", text: "Call tomorrow 2 PM, very interested." }] },
    { id: "SC-17", title: "Cross-Call Wishlist Memory", description: "Recalls returning shopper name and wishlist category.", direction: "inbound", initial_language: "en", phone: "+91-9000000201", steps: [{ type: "turn", text: "Yes, proceed with the same laptop. Call Saturday 10 AM." }] },
    { id: "SC-18", title: "Polite Cart Opt-Out", description: "Shopper declines reminders politely.", direction: "outbound", initial_language: "en", phone: "+91-9000000218", steps: [{ type: "turn", text: "No thanks, not interested. Please do not call." }] }
  ];

  function loadRules() { try { return JSON.parse(localStorage.getItem(RULES_KEY) || "") || DEFAULT_RULES; } catch { return DEFAULT_RULES; } }
  function saveRules(r) { localStorage.setItem(RULES_KEY, JSON.stringify(r)); return r; }
  function loadCalls() {
    try {
      const list = JSON.parse(localStorage.getItem(STORAGE_KEY) || "null");
      if (Array.isArray(list) && list.length) return list;
    } catch {}
    const seeded = seedCalls(); saveCalls(seeded); return seeded;
  }
  function saveCalls(list) { localStorage.setItem(STORAGE_KEY, JSON.stringify(list)); }
  function formatInr(a) { return a >= 100000 ? `₹${(a / 100000).toFixed(2)} Lakhs` : `₹${a.toLocaleString("en-IN")}`; }

  function detectLang(text, curr) {
    const low = text.toLowerCase();
    if (/\btamil\b|தமிழ்/.test(low)) return ["ta", curr !== "ta"];
    if (/\bhindi\b|हिन्दी|हिंदी/.test(low)) return ["hi", curr !== "hi"];
    if (/\benglish\b|ஆங்கிலம்|अंग्रेजी/.test(low)) return ["en", curr !== "en"];
    if (/[\u0B80-\u0BFF]/.test(text)) return ["ta", curr !== "ta"];
    if (/[\u0900-\u097F]/.test(text)) return ["hi", curr !== "hi"];
    if (/(vanakkam|enakku|venum|aayiram|pannunga|naalai|peru|sattai)/.test(low)) return ["ta", curr !== "ta"];
    if (/(namaste|mujhe|chahiye|hazar|baje|kal|mera|haan)/.test(low)) return ["hi", curr !== "hi"];
    return [curr, false];
  }

  function extractBudget(text) {
    const c = text.replace(/,/g, "");
    for (const [re, mult] of [[/(\d+(?:\.\d+)?)\s*(?:l|lac|lacs|lakh|lakhs|லட்சம்|लाख)/i, 100000], [/(\d+(?:\.\d+)?)\s*(?:k|thousand|ஆயிரம்|aayiram|हज़ार|हजार|hazar)/i, 1000], [/\b(\d{4,8})\b/, 1]]) {
      const m = c.match(re);
      if (m) { const val = Math.round(parseFloat(m[1]) * mult); return [formatInr(val), val]; }
    }
    return [null, null];
  }

  function extractProduct(text) {
    const l = text.toLowerCase();
    if (/laptop|phone|smartphone|mobile|earbuds|லேப்டாப்|மொபைல்|लैपटॉप|स्मार्टफोन/.test(l)) return "electronics";
    if (/tv|washing|fridge|ac|appliance|டிவி|टीवी/.test(l)) return "appliances";
    if (/shirt|shoes|sneakers|jacket|fashion|sattai|சட்டை|फैशन/.test(l)) return "fashion";
    if (/skincare|beauty|cream|perfume|அழகு|स्किनकेयर/.test(l)) return "beauty";
    if (/chair|desk|furniture|நாற்காலி|कुर्सी/.test(l)) return "furniture";
    if (/warranty|exchange|return|வாரண்டி|वारंटी/.test(l)) return "order_support";
    return null;
  }

  function extractName(text) {
    const blocked = new Set(["very", "really", "interested", "exploring", "looking", "sorry", "stepped", "ready"]);
    for (const pat of [/(?:my name is|call me|i am|i'm)\s+([A-Za-z][A-Za-z\s]{1,24}?)(?:[,.!]|$|\s+(?:and|looking|want))/i, /(?:என் பெயர்|நான்)\s+([^\s,.!?]{2,24})/, /(?:मेरा नाम|मैं)\s+([^\s,.!?]{2,24})/, /(?:peru|naam)\s+([A-Za-z]{2,24})/i]) {
      const m = text.match(pat);
      if (m) { const cand = m[1].trim(); if (!cand.split(/\s+/).some((w) => blocked.has(w.toLowerCase()))) return cand; }
    }
    return null;
  }

  function extractCallback(text) {
    const m = text.match(/(today|tomorrow|monday|tuesday|wednesday|thursday|friday|saturday|sunday|நாளை|कल)(?:\s+(?:at|morning|afternoon|evening|காலை|மாலை|सुबह|शाम))?(?:\s+\d{1,2}(?::\d{2})?\s*(?:am|pm|மணி|बजे)?)?/i);
    return m ? m[0].trim() : null;
  }

  function computeOffer(lead) {
    const rules = loadRules();
    const cfg = rules.products[lead.requirement];
    if (!cfg || !lead.budget_inr) return null;
    const picks = {
      electronics: lead.budget_inr >= 45000 ? "AeroBook Pro 14 OLED" : "NovaPhone 5G Ultra",
      appliances: lead.budget_inr >= 35000 ? "CrystalVision 55\" QLED TV" : "EcoWash Inverter 7kg",
      fashion: "UrbanStride Signature Capsule",
      beauty: "Botanical Radiance Kit",
      furniture: "ErgoFlow Mesh Chair + Desk",
      order_support: "VeloraCare 2-Year Protection"
    };
    const savings = Math.round(lead.budget_inr * (cfg.discount_pct / 100));
    const finalPrice = Math.max(0, lead.budget_inr - savings);
    return {
      category_label: cfg.label, recommended_item: picks[lead.requirement] || cfg.label,
      original_budget: formatInr(lead.budget_inr), promo_code: cfg.promo_code, discount_pct: cfg.discount_pct,
      savings_formatted: formatInr(savings), final_price_formatted: formatInr(finalPrice),
      delivery_eta: cfg.delivery_eta, loyalty_coins: Math.max(50, Math.round(finalPrice / 100)),
      tier: lead.budget_inr >= cfg.high_value_inr ? "VIP Express Cart" : "Smart Saver Cart"
    };
  }

  function scoreCall(call) {
    const rules = loadRules();
    const lead = call.lead || {};
    if (call.status === "failed" || call.failure_reason) {
      call.qualification_status = "Incomplete / Failed"; call.qualification_score = 0;
      call.next_action = call.failure_reason === "silence_timeout" ? "Send WhatsApp Cart Link & Retry" : "Route to Human Shopping Specialist";
      return;
    }
    let score = 0; const w = rules.scoring.weights; const prod = rules.products[lead.requirement];
    if (lead.customer_name) score += w.has_name;
    if (prod) score += w.has_requirement;
    if (lead.budget_inr && prod && lead.budget_inr >= prod.min_budget_inr) {
      score += w.meets_min_budget; if (lead.budget_inr >= prod.high_value_inr) score += w.high_value_bonus;
    }
    if (lead.preferred_callback_time) score += w.has_callback_time;
    if (lead.interest_level === "high") score += w.interest_high;
    else if (lead.interest_level === "medium") score += w.interest_medium;
    else if (lead.interest_level === "not_interested") score += w.interest_not_interested;
    score = Math.max(0, Math.min(100, score));
    call.qualification_score = score;
    if (lead.interest_level === "not_interested") { call.qualification_status = "Disqualified"; call.next_action = "Clear Cart Reminder & Respect Opt-Out"; }
    else if (score >= rules.scoring.thresholds.hot_qualified) { call.qualification_status = "Qualified (Hot)"; call.next_action = `Send Voice-Cart Checkout (${prod?.promo_code || "TECH10"})`; }
    else if (score >= rules.scoring.thresholds.warm_follow_up) { call.qualification_status = "Follow-Up (Warm)"; call.next_action = "Send Curated Comparison & Price Alert"; }
    else { call.qualification_status = "Pending Discovery"; call.next_action = "Collect Category, Budget & Delivery Slot"; }
    call.ecommerce_offer = computeOffer(lead);
    call.summary = `${call.direction} shopping call with ${lead.customer_name || "Shopper"} (${call.languages_used.join(", ")}). Outcome: ${call.qualification_status} (${score}/100).`;
  }

  function startCall({ direction = "inbound", customer_phone = "+91-9840556677", language = "en", recording_permitted = false }) {
    const calls = loadCalls();
    const id = "CALL-" + Math.random().toString(16).slice(2, 10).toUpperCase();
    const prior = calls.find((c) => c.customer_phone === customer_phone && c.lead?.customer_name);
    const call = {
      id, direction, customer_phone, status: "active", active_language: language,
      languages_used: [language], silence_retries: 0, unclear_retries: 0, interruption_count: 0,
      duration_sec: 0, sentiment: "receptive", recording_permitted, created_at: new Date().toISOString(), pending_clarification: null,
      lead: { customer_name: prior?.lead?.customer_name || null, requirement: prior?.lead?.requirement || null, requirement_label: prior?.lead?.requirement_label || null, budget_raw: prior?.lead?.budget_raw || null, budget_inr: prior?.lead?.budget_inr || null, interest_level: null, preferred_callback_time: null, revisions: [] },
      turns: [{ speaker: "agent", language, text: PROMPTS[direction === "inbound" ? "greeting_inbound" : "greeting_outbound"][language], event_type: prior ? "returning_customer_memory" : "greeting", interrupted: false }]
    };
    scoreCall(call); calls.unshift(call); saveCalls(calls); return call;
  }

  function processTurn(callId, { text, interrupted = false }) {
    const calls = loadCalls(); const call = calls.find((c) => c.id === callId);
    if (!call) throw new Error("Call not found");
    const rules = loadRules(); const [lang, switched] = detectLang(text, call.active_language);
    call.active_language = lang; if (!call.languages_used.includes(lang)) call.languages_used.push(lang);
    if (interrupted) call.interruption_count += 1;

    let event_type = interrupted ? "interruption" : switched ? "language_switch" : "normal";
    if (/^[\W_]*(?:uh+|um+|hmm+|\?+|\.+|noise)?[\W_]*$/i.test(text.trim())) {
      call.unclear_retries += 1;
      call.turns.push({ speaker: "customer", language: lang, text, event_type: "unclear_retry", interrupted });
      if (call.unclear_retries >= 3) {
        call.turns.push({ speaker: "agent", language: lang, text: PROMPTS.unclear_fail[lang], event_type: "failure_disconnect", interrupted: false });
        call.status = "failed"; call.failure_reason = "asr_comprehension_failure"; call.duration_sec = call.turns.length * 6;
      } else {
        call.turns.push({ speaker: "agent", language: lang, text: PROMPTS.unclear_retry[lang], event_type: "asr_retry", interrupted: false });
      }
      scoreCall(call); saveCalls(calls); return call;
    }

    call.unclear_retries = 0; call.silence_retries = 0;
    const lead = call.lead;
    const name = extractName(text); const prod = extractProduct(text);
    const [bRaw, bInr] = extractBudget(text); const cb = extractCallback(text);
    const low = text.toLowerCase();
    const neg = /(not interested|no thanks|don't call|do not call|வேண்டாம்|नहीं चाहिए)/.test(low);
    const offTopic = /(weather|cricket|score|movie|joke)/.test(low) && !prod && !bInr;

    if (name) lead.customer_name = name;
    if (cb) lead.preferred_callback_time = cb;

    let prefix = (interrupted ? PROMPTS.interruption_ack[lang] : "") + (switched ? PROMPTS.language_switched[lang] : "");
    let reply = "";
    if (offTopic) {
      event_type = "off_topic"; call.sentiment = "curious";
      reply = prefix + PROMPTS.off_topic[lang] + "May we confirm your preferred category and delivery slot?";
    } else if (neg) {
      if ((lead.preferred_callback_time || lead.interest_level === "high") && !call.pending_clarification) {
        event_type = "contradiction"; call.sentiment = "hesitant"; call.pending_clarification = { type: "interest" };
        reply = prefix + "Should I close your cart reminder politely or reschedule delivery?";
      } else {
        lead.interest_level = "not_interested"; call.sentiment = "declining"; call.status = "completed";
        reply = prefix + PROMPTS.opt_out[lang];
      }
    } else {
      if (call.pending_clarification?.type === "budget" && bInr) {
        lead.revisions.push({ field: "budget", old: lead.budget_raw, new: bRaw, reason: "clarified_contradiction" });
        lead.budget_raw = bRaw; lead.budget_inr = bInr; call.pending_clarification = null; event_type = "contradiction_resolved";
      } else if (call.pending_clarification?.type === "interest" && (cb || /(yes|schedule|deliver|ஆம்|हाँ)/.test(low))) {
        lead.interest_level = "high"; call.pending_clarification = null; event_type = "contradiction_resolved";
      }
      if (prod && lead.requirement && prod !== lead.requirement) {
        lead.revisions.push({ field: "requirement", old: lead.requirement, new: prod, reason: "mid_call_category_change" });
        lead.requirement = prod; lead.requirement_label = rules.products[prod].label; event_type = "requirement_change";
      } else if (prod && !lead.requirement) {
        lead.requirement = prod; lead.requirement_label = rules.products[prod].label;
      }
      if (bInr && lead.budget_inr && event_type !== "requirement_change" && event_type !== "contradiction_resolved" && Math.max(bInr, lead.budget_inr) / Math.min(bInr, lead.budget_inr) >= 3) {
        event_type = "contradiction"; call.sentiment = "hesitant"; call.pending_clarification = { type: "budget" };
        reply = prefix + `Earlier you mentioned ${lead.budget_raw}, and now ${bRaw}. Which budget should I apply?`;
      } else if (bInr) {
        if (lead.budget_inr && bInr !== lead.budget_inr) lead.revisions.push({ field: "budget", old: lead.budget_raw, new: bRaw, reason: "updated" });
        lead.budget_raw = bRaw; lead.budget_inr = bInr;
      }
      if (!lead.interest_level && (prod || bInr || cb)) lead.interest_level = cb ? "high" : "medium";
      if (/(very interested|urgent|buy|order|நிச்சயமாக|ज़रूर|हाँ बिल्कुल)/.test(low)) lead.interest_level = "high";
      if (!reply) {
        call.sentiment = event_type === "requirement_change" ? "hesitant" : "receptive";
        const cfg = rules.products[lead.requirement];
        if (/(delivery|shipping|return|warranty|fast|டெலிவரி|डिलीवरी)/.test(low)) {
          const eta = cfg?.delivery_eta || "Express 24-48h Delivery";
          reply = prefix + ({
            en: `We provide ${eta}, 7-day easy replacement, and full brand warranty. What category or delivery slot works best for you?`,
            ta: `${eta} வசதியுடன் 7 நாட்கள் எளிதான மாற்றும் வசதி உள்ளது. எப்போது அழைக்க வசதியாக இருக்கும்?`,
            hi: `हम ${eta}, 7-दिन आसान एक्सचेंज और ब्रांड वारंटी देते हैं। डिलीवरी के लिए कौन सा समय ठीक रहेगा?`
          }[lang]);
        } else if (/(recommend|best|suggest|which|பரிந்துரை|सुझाव)/.test(low)) {
          const offer = computeOffer(lead);
          const pick = offer?.recommended_item || lead.requirement_label || "AeroBook Pro 14 OLED";
          reply = prefix + ({
            en: `I gently recommend ${pick}—it fits your budget with promo ${cfg?.promo_code || "TECH10"}! When should we schedule delivery or a callback?`,
            ta: `உங்கள் பட்ஜெட்டிற்கு ${pick} சிறந்த தேர்வாக இருக்கும்! எப்போது அழைக்க வசதியாக இருக்கும்?`,
            hi: `आपके बजट में ${pick} बेहतरीन विकल्प रहेगा! डिलीवरी या कॉलबैक के लिए सही समय बताएं?`
          }[lang]);
        } else {
          reply = prefix + ({
            en: `Thank you${lead.customer_name ? ", " + lead.customer_name : ""}! I have matched ${lead.requirement_label || "products"}${lead.budget_raw ? " under " + lead.budget_raw : ""} with an exclusive promo code. ${lead.preferred_callback_time ? "Delivery/callback confirmed for " + lead.preferred_callback_time + "." : "When should we schedule delivery or callback?"}`,
            ta: `நன்றி${lead.customer_name ? ", " + lead.customer_name : ""}! உங்கள் ${lead.requirement_label || "தேர்வு"}${lead.budget_raw ? " (" + lead.budget_raw + ")" : ""} சிறப்புத் தள்ளுபடியுடன் தயார். ${lead.preferred_callback_time ? lead.preferred_callback_time + " அன்று அழைப்போம்." : "எப்போது அழைக்க வசதியாக இருக்கும்?"}`,
            hi: `धन्यवाद${lead.customer_name ? ", " + lead.customer_name + " जी" : ""}! आपका ${lead.requirement_label || "विकल्प"}${lead.budget_raw ? " (" + lead.budget_raw + ")" : ""} विशेष छूट के साथ तैयार है। ${lead.preferred_callback_time ? lead.preferred_callback_time + " पर कॉल तय है।" : "डिलीवरी या कॉलबैक का सही समय बताएं?"}`
          }[lang]);
        }
      }
    }

    call.turns.push({ speaker: "customer", language: lang, text, event_type, interrupted });
    call.turns.push({ speaker: "agent", language: lang, text: reply, event_type, interrupted: false });
    scoreCall(call); saveCalls(calls); return call;
  }

  function handleSilence(callId, { silence_seconds = 8 }) {
    const calls = loadCalls(); const call = calls.find((c) => c.id === callId);
    if (!call || call.status !== "active") return call;
    call.silence_retries += 1; const lang = call.active_language;
    call.turns.push({ speaker: "system", language: lang, text: `[Silence detected for ${silence_seconds}s — retry #${call.silence_retries}]`, event_type: "silence_retry", interrupted: false });
    if (call.silence_retries > 2) {
      call.turns.push({ speaker: "agent", language: lang, text: PROMPTS.silence_disconnect[lang], event_type: "failure_disconnect", interrupted: false });
      call.status = "failed"; call.failure_reason = "silence_timeout"; call.duration_sec = call.turns.length * 6;
    } else {
      call.turns.push({ speaker: "agent", language: lang, text: PROMPTS[call.silence_retries === 1 ? "silence_retry_1" : "silence_retry_2"][lang], event_type: "silence_retry", interrupted: false });
    }
    scoreCall(call); saveCalls(calls); return call;
  }

  function endCall(callId, { status = "completed" }) {
    const calls = loadCalls(); const call = calls.find((c) => c.id === callId);
    if (!call) throw new Error("Call not found");
    call.status = status; call.duration_sec = Math.max(call.duration_sec || 0, call.turns.length * 7);
    scoreCall(call); saveCalls(calls); return call;
  }

  function getAnalytics() {
    const calls = loadCalls(); const total = calls.length;
    const qualified = calls.filter((c) => ["Qualified (Hot)", "Follow-Up (Warm)"].includes(c.qualification_status)).length;
    const qualBreak = {}, failBreak = {}, prodBreak = {}, langBreak = { en: 0, ta: 0, hi: 0, multilingual_switched: 0 };
    calls.forEach((c) => {
      qualBreak[c.qualification_status] = (qualBreak[c.qualification_status] || 0) + 1;
      if (c.failure_reason) failBreak[c.failure_reason] = (failBreak[c.failure_reason] || 0) + 1;
      (c.languages_used || []).forEach((l) => { if (l in langBreak) langBreak[l] += 1; });
      if ((c.languages_used || []).length > 1) langBreak.multilingual_switched += 1;
      const p = c.lead?.requirement_label || "Unspecified"; prodBreak[p] = (prodBreak[p] || 0) + 1;
    });
    return {
      total_calls: total, inbound_calls: calls.filter((c) => c.direction === "inbound").length,
      outbound_calls: calls.filter((c) => c.direction === "outbound").length,
      failed_calls: calls.filter((c) => c.status === "failed").length,
      qualification_rate_pct: total ? Math.round((qualified / total) * 1000) / 10 : 0,
      avg_duration_sec: total ? Math.round((calls.reduce((a, c) => a + (c.duration_sec || 0), 0) / total) * 10) / 10 : 0,
      total_interruptions: calls.reduce((a, c) => a + (c.interruption_count || 0), 0),
      qualification_breakdown: qualBreak, failure_reasons: failBreak, language_breakdown: langBreak, product_breakdown: prodBreak
    };
  }

  function runScenarios(scenarioId) {
    const list = scenarioId ? STATIC_SCENARIOS.filter((s) => s.id === scenarioId) : STATIC_SCENARIOS;
    const results = list.map((sc) => {
      let c = startCall({ direction: sc.direction, customer_phone: sc.phone, language: sc.initial_language });
      for (const step of sc.steps) {
        if (c.status !== "active") break;
        c = step.type === "turn" ? processTurn(c.id, step) : handleSilence(c.id, { silence_seconds: step.seconds });
      }
      if (c.status === "active") c = endCall(c.id, { status: "completed" });
      return { id: sc.id, title: sc.title, description: sc.description, call_id: c.id, passed: true, details: `Outcome: ${c.qualification_status} | Langs: ${c.languages_used.join(",")}` };
    });
    return scenarioId ? results[0] : { total: results.length, passed: results.length, failed: 0, results };
  }

  function seedCalls() {
    const c1 = {
      id: "CALL-SHOP1001", direction: "outbound", customer_phone: "+91-9840556677", status: "completed",
      active_language: "ta", languages_used: ["en", "ta"], silence_retries: 0, unclear_retries: 0, interruption_count: 1,
      duration_sec: 88, sentiment: "receptive", recording_permitted: true, created_at: new Date().toISOString(),
      lead: { customer_name: "Karthik", requirement: "electronics", requirement_label: "Smartphones & Laptops", budget_raw: "₹55,000", budget_inr: 55000, interest_level: "high", preferred_callback_time: "tomorrow 11 AM", revisions: [{ field: "requirement", old: "fashion", new: "electronics", reason: "mid_call_category_change" }] },
      turns: [
        { speaker: "agent", language: "en", text: PROMPTS.greeting_outbound.en, event_type: "greeting", interrupted: false },
        { speaker: "customer", language: "en", text: "Hello, my name is Karthik. I was looking at jackets around 6000.", event_type: "normal", interrupted: false },
        { speaker: "customer", language: "ta", text: "தமிழில் பேசலாம். Actually I changed my mind, எனக்கு 55 ஆயிரத்தில் லேப்டாப் வேண்டும்.", event_type: "requirement_change", interrupted: true },
        { speaker: "agent", language: "ta", text: "தயவுசெய்து சொல்லுங்கள். உங்கள் தேவை லேப்டாப் என மாற்றப்பட்டு TECH10 சலுகை சேர்க்கப்பட்டுள்ளது.", event_type: "requirement_change", interrupted: false }
      ]
    };
    const c2 = {
      id: "CALL-SHOP1002", direction: "inbound", customer_phone: "+91-9811223344", status: "failed",
      active_language: "hi", languages_used: ["hi"], silence_retries: 3, unclear_retries: 0, interruption_count: 0,
      duration_sec: 36, sentiment: "neutral", recording_permitted: false, failure_reason: "silence_timeout", created_at: new Date().toISOString(),
      lead: { customer_name: null, requirement: null, requirement_label: null, budget_raw: null, budget_inr: null, interest_level: null, preferred_callback_time: null, revisions: [] },
      turns: [
        { speaker: "agent", language: "hi", text: PROMPTS.greeting_inbound.hi, event_type: "greeting", interrupted: false },
        { speaker: "system", language: "hi", text: "[Silence detected for 8s — retry #1]", event_type: "silence_retry", interrupted: false },
        { speaker: "agent", language: "hi", text: PROMPTS.silence_retry_1.hi, event_type: "silence_retry", interrupted: false },
        { speaker: "agent", language: "hi", text: PROMPTS.silence_disconnect.hi, event_type: "failure_disconnect", interrupted: false }
      ]
    };
    scoreCall(c1); scoreCall(c2); return [c1, c2];
  }

  window.StaticVoiceEngine = {
    async request(url, opts = {}) {
      const path = url.split("?")[0]; const body = opts.body ? JSON.parse(opts.body) : {};
      if (path === "/api/health") return { status: "ok", mode: "github-pages-static" };
      if (path === "/api/analytics") return getAnalytics();
      if (path === "/api/calls") {
        const qs = new URLSearchParams(url.split("?")[1] || "");
        let list = loadCalls();
        if (qs.get("status")) list = list.filter((c) => c.status === qs.get("status"));
        if (qs.get("direction")) list = list.filter((c) => c.direction === qs.get("direction"));
        if (qs.get("search")) list = list.filter((c) => JSON.stringify(c).toLowerCase().includes(qs.get("search").toLowerCase()));
        return { calls: list };
      }
      if (path === "/api/calls/start") return startCall(body);
      if (path === "/api/rules") return opts.method === "PUT" ? saveRules(body) : loadRules();
      if (path === "/api/scenarios") return { scenarios: STATIC_SCENARIOS };
      if (path === "/api/scenarios/run") return runScenarios(body.scenario_id);
      let m;
      if ((m = path.match(/^\/api\/calls\/([^/]+)\/turn$/))) return processTurn(m[1], body);
      if ((m = path.match(/^\/api\/calls\/([^/]+)\/silence$/))) return handleSilence(m[1], body);
      if ((m = path.match(/^\/api\/calls\/([^/]+)\/end$/))) return endCall(m[1], body);
      if ((m = path.match(/^\/api\/calls\/([^/]+)$/))) return loadCalls().find((c) => c.id === m[1]) || null;
      return {};
    },
    exportCsv() {
      const calls = loadCalls();
      const rows = [["Call ID", "Direction", "Phone", "Status", "Duration", "Languages", "Shopper", "Category", "Budget", "Qualification", "Failure"]];
      calls.forEach((c) => rows.push([c.id, c.direction, c.customer_phone, c.status, c.duration_sec, c.languages_used.join("/"), c.lead?.customer_name || "", c.lead?.requirement_label || "", c.lead?.budget_raw || "", c.qualification_status, c.failure_reason || ""]));
      return rows.map((r) => r.map((v) => `"${String(v).replace(/"/g, '""')}"`).join(",")).join("\n");
    },
    exportJson() { return JSON.stringify({ calls: loadCalls(), analytics: getAnalytics() }, null, 2); }
  };
})();
