"""Configurable rule-based e-commerce buyer & cart-recovery qualification engine."""

from __future__ import annotations

from typing import Any

from backend.config import load_rules


def evaluate_lead(lead: dict[str, Any], call_status: str = "active", failure_reason: str | None = None) -> dict[str, Any]:
    """Compute shopper qualification status, score, reasoning, and next action."""
    rules = load_rules()
    weights = rules["scoring"]["weights"]
    thresholds = rules["scoring"]["thresholds"]
    products = rules["products"]

    if call_status == "failed" or failure_reason:
        return {
            "qualification_status": "Incomplete / Failed",
            "qualification_score": 0,
            "next_action": _failure_next_action(failure_reason),
            "reasons": [f"Call ended due to {failure_reason or 'call_failure'}"],
        }

    score = 0
    reasons: list[str] = []

    if lead.get("customer_name"):
        score += weights["has_name"]
        reasons.append("Shopper name captured")

    req = lead.get("requirement")
    product_cfg = products.get(req) if req else None
    if req and product_cfg:
        score += weights["has_requirement"]
        reasons.append(f"Category identified: {product_cfg['label']}")

    budget_inr = lead.get("budget_inr")
    if budget_inr is not None and product_cfg:
        min_b = product_cfg.get("min_budget_inr", 0)
        high_b = product_cfg.get("high_value_inr", 25000)
        if budget_inr >= min_b:
            score += weights["meets_min_budget"]
            reasons.append(f"Meets minimum cart value (₹{min_b:,})")
            if budget_inr >= high_b:
                score += weights["high_value_bonus"]
                reasons.append(f"High-value VIP order (>= ₹{high_b:,})")
        else:
            reasons.append(f"Below minimum threshold for {product_cfg['label']} (₹{min_b:,})")

    if lead.get("preferred_callback_time"):
        score += weights["has_callback_time"]
        reasons.append(f"Delivery / callback slot set: {lead['preferred_callback_time']}")

    interest = lead.get("interest_level")
    if interest == "high":
        score += weights["interest_high"]
        reasons.append("High purchase intent")
    elif interest == "medium":
        score += weights["interest_medium"]
        reasons.append("Comparing / moderate intent")
    elif interest == "low":
        score += weights["interest_low"]
        reasons.append("Browsing / low intent")
    elif interest == "not_interested":
        score += weights["interest_not_interested"]
        reasons.append("Shopper declined / cancelled cart")

    score = max(0, min(100, score))

    if interest == "not_interested":
        status = "Disqualified"
        next_action = "Clear Abandoned Cart Reminder & Respect Opt-Out"
    elif budget_inr is not None and product_cfg and budget_inr < product_cfg.get("min_budget_inr", 0):
        status = "Disqualified"
        next_action = "Recommend Budget Accessories Bundle Instead"
    elif score >= thresholds["hot_qualified"]:
        status = "Qualified (Hot)"
        next_action = f"Send Voice-Cart Checkout Link & Promo ({product_cfg['promo_code'] if product_cfg else 'VELORA10'})"
    elif score >= thresholds["warm_follow_up"]:
        status = "Follow-Up (Warm)"
        next_action = "Send Curated Comparison & Price-Drop Alert"
    elif score >= thresholds["cold_nurture"]:
        status = "Nurture (Cold)"
        next_action = "Add to Seasonal Sale & Wishlist Digest"
    else:
        status = "Pending Discovery"
        next_action = "Collect Category, Budget & Delivery Slot"

    return {
        "qualification_status": status,
        "qualification_score": score,
        "next_action": next_action,
        "reasons": reasons,
    }


def _failure_next_action(failure_reason: str | None) -> str:
    mapping = {
        "silence_timeout": "Send WhatsApp Cart Link & Retry After 3 Hours",
        "asr_comprehension_failure": "Route to Human Multilingual Shopping Specialist",
        "customer_declined": "Close Order Follow-Up Politely",
        "network_drop": "Trigger Instant Callback Reconnect",
    }
    return mapping.get(failure_reason or "", "Review Call Log & Retry")
