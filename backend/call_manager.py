"""Call lifecycle orchestrator for VeloraCart Multilingual E-Commerce Voice Agent."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any

from backend.config import load_rules
from backend.db import Database, utc_now_iso
from backend.language import LANGUAGE_NAMES
from backend.nlu import PROMPTS, analyze_turn, compute_ecommerce_offer
from backend.qualification import evaluate_lead


class CallManager:
    def __init__(self, db: Database | None = None) -> None:
        self.db = db or Database()

    def start_call(
        self,
        direction: str = "inbound",
        customer_phone: str = "+91-9840112233",
        language: str = "en",
        recording_permitted: bool = False,
        customer_name: str | None = None,
    ) -> dict[str, Any]:
        if direction not in ("inbound", "outbound"):
            direction = "inbound"
        if language not in ("en", "ta", "hi"):
            language = "en"

        prior = self.db.get_prior_customer_context(customer_phone)
        resolved_name = customer_name or (prior.get("customer_name") if prior else None)
        call = self.db.create_call(
            direction=direction,
            customer_phone=customer_phone,
            active_language=language,
            recording_permitted=recording_permitted,
            customer_name=resolved_name,
        )

        if prior and prior.get("requirement_label"):
            greeting = PROMPTS["returning_customer"][language].format(
                name=resolved_name or "Valued Shopper",
                product=prior["requirement_label"],
            )
            if prior.get("requirement"):
                self.db.update_lead(
                    call["id"],
                    requirement=prior["requirement"],
                    requirement_label=prior["requirement_label"],
                    budget_raw=prior.get("budget_raw"),
                    budget_inr=prior.get("budget_inr"),
                    interest_level=prior.get("interest_level"),
                )
        else:
            key = "greeting_inbound" if direction == "inbound" else "greeting_outbound"
            greeting = PROMPTS[key][language]

        self.db.add_turn(
            call_id=call["id"],
            speaker="agent",
            language=language,
            text=greeting,
            intent="greeting",
            event_type="returning_customer_memory" if prior else "greeting",
        )
        return self._recompute_and_fetch(call["id"])

    def process_customer_turn(
        self,
        call_id: str,
        text: str,
        interrupted: bool = False,
        duration_sec: int | None = None,
    ) -> dict[str, Any]:
        call = self.db.get_call(call_id)
        if not call:
            raise ValueError(f"Call not found: {call_id}")
        if call["status"] != "active":
            raise ValueError(f"Call {call_id} is already {call['status']}")

        rules = load_rules()
        lead = call.get("lead") or {}
        history = call.get("turns") or []
        pending = call.get("pending_clarification")

        result = analyze_turn(
            text=text,
            current_language=call["active_language"],
            lead=lead,
            history=history,
            pending_clarification=pending,
            interrupted=interrupted,
        )

        active_lang = result["language"]
        langs_used = list(call.get("languages_used", ["en"]))
        if active_lang not in langs_used:
            langs_used.append(active_lang)

        interruption_count = call["interruption_count"] + (1 if interrupted else 0)

        self.db.add_turn(
            call_id=call_id,
            speaker="customer",
            language=active_lang,
            text=text,
            intent=result["intent"],
            event_type=result["event_type"],
            interrupted=interrupted,
            metadata={"updates": result["updates"], "revisions": result["revisions"]},
        )

        if result["intent"] == "unclear_input":
            unclear_retries = call["unclear_retries"] + 1
            max_unclear = rules["asr_retry_policy"]["max_unclear_turns"]
            if unclear_retries >= max_unclear:
                reply = PROMPTS["unclear_fail"][active_lang]
                self.db.add_turn(
                    call_id=call_id,
                    speaker="agent",
                    language=active_lang,
                    text=reply,
                    intent="asr_escalation",
                    event_type="failure_disconnect",
                )
                self.db.update_call(
                    call_id,
                    active_language=active_lang,
                    languages_used_json=json.dumps(langs_used),
                    unclear_retries=unclear_retries,
                    interruption_count=interruption_count,
                )
                return self.end_call(
                    call_id,
                    status="failed",
                    failure_reason="asr_comprehension_failure",
                    duration_sec=duration_sec,
                )
            reply = PROMPTS["unclear_retry"][active_lang]
            self.db.add_turn(
                call_id=call_id,
                speaker="agent",
                language=active_lang,
                text=reply,
                intent="unclear_retry",
                event_type="asr_retry",
            )
            self.db.update_call(
                call_id,
                active_language=active_lang,
                languages_used_json=json.dumps(langs_used),
                unclear_retries=unclear_retries,
                interruption_count=interruption_count,
                silence_retries=0,
            )
            return self._recompute_and_fetch(call_id)

        existing_revisions = list(lead.get("revisions") or [])
        for rev in result["revisions"]:
            rev["timestamp"] = utc_now_iso()
            existing_revisions.append(rev)

        lead_updates = dict(result["updates"])
        if result["revisions"]:
            lead_updates["revisions_json"] = json.dumps(existing_revisions, ensure_ascii=False)
        if lead_updates:
            self.db.update_lead(call_id, **lead_updates)

        reply = result["reply"] or ""
        self.db.add_turn(
            call_id=call_id,
            speaker="agent",
            language=active_lang,
            text=reply,
            intent=result["intent"],
            event_type=result["event_type"],
        )

        self.db.update_call(
            call_id,
            active_language=active_lang,
            languages_used_json=json.dumps(langs_used),
            silence_retries=0,
            unclear_retries=0,
            interruption_count=interruption_count,
            sentiment=result.get("sentiment", "receptive"),
            pending_clarification_json=(
                json.dumps(result["pending_clarification"])
                if result["pending_clarification"]
                else None
            ),
        )

        if result.get("opt_out"):
            return self.end_call(
                call_id,
                status="completed",
                failure_reason=None,
                duration_sec=duration_sec,
            )

        return self._recompute_and_fetch(call_id)

    def handle_silence(self, call_id: str, silence_seconds: int = 8, duration_sec: int | None = None) -> dict[str, Any]:
        call = self.db.get_call(call_id)
        if not call:
            raise ValueError(f"Call not found: {call_id}")
        if call["status"] != "active":
            return call

        rules = load_rules()
        max_retries = rules["silence_policy"]["max_retries"]
        lang = call["active_language"]
        retries = call["silence_retries"] + 1

        self.db.add_turn(
            call_id=call_id,
            speaker="system",
            language=lang,
            text=f"[Silence detected for {silence_seconds}s — retry #{retries}]",
            intent="silence_detected",
            event_type="silence_retry",
        )

        if retries > max_retries:
            farewell = PROMPTS["silence_disconnect"][lang]
            self.db.add_turn(
                call_id=call_id,
                speaker="agent",
                language=lang,
                text=farewell,
                intent="silence_disconnect",
                event_type="failure_disconnect",
            )
            self.db.update_call(call_id, silence_retries=retries)
            return self.end_call(
                call_id,
                status="failed",
                failure_reason="silence_timeout",
                duration_sec=duration_sec,
            )

        prompt_key = "silence_retry_1" if retries == 1 else "silence_retry_2"
        prompt = PROMPTS[prompt_key][lang]
        self.db.add_turn(
            call_id=call_id,
            speaker="agent",
            language=lang,
            text=prompt,
            intent="silence_recovery",
            event_type="silence_retry",
        )
        self.db.update_call(call_id, silence_retries=retries)
        return self._recompute_and_fetch(call_id)

    def end_call(
        self,
        call_id: str,
        status: str = "completed",
        failure_reason: str | None = None,
        duration_sec: int | None = None,
    ) -> dict[str, Any]:
        call = self.db.get_call(call_id)
        if not call:
            raise ValueError(f"Call not found: {call_id}")

        if duration_sec is None:
            try:
                started = datetime.fromisoformat(call["created_at"])
                elapsed = int((datetime.now(timezone.utc) - started).total_seconds())
                duration_sec = max(elapsed, len(call.get("turns", [])) * 6)
            except ValueError:
                duration_sec = len(call.get("turns", [])) * 6

        lead = call.get("lead") or {}
        eval_res = evaluate_lead(lead, call_status=status, failure_reason=failure_reason)
        summary = self._build_summary(call, lead, eval_res, status, failure_reason)

        updated = self.db.update_call(
            call_id,
            status=status,
            duration_sec=duration_sec,
            qualification_status=eval_res["qualification_status"],
            qualification_score=eval_res["qualification_score"],
            next_action=eval_res["next_action"],
            failure_reason=failure_reason,
            summary=summary,
            ended_at=utc_now_iso(),
        )
        if updated:
            updated["ecommerce_offer"] = compute_ecommerce_offer(lead)
        return updated  # type: ignore[return-value]

    def _recompute_and_fetch(self, call_id: str) -> dict[str, Any]:
        call = self.db.get_call(call_id)
        if not call:
            raise ValueError(f"Call not found: {call_id}")
        lead = call.get("lead") or {}
        eval_res = evaluate_lead(lead, call_status=call["status"], failure_reason=call.get("failure_reason"))
        summary = self._build_summary(call, lead, eval_res, call["status"], call.get("failure_reason"))
        updated = self.db.update_call(
            call_id,
            qualification_status=eval_res["qualification_status"],
            qualification_score=eval_res["qualification_score"],
            next_action=eval_res["next_action"],
            summary=summary,
        )
        if updated:
            updated["ecommerce_offer"] = compute_ecommerce_offer(lead)
        return updated  # type: ignore[return-value]

    @staticmethod
    def _build_summary(
        call: dict[str, Any],
        lead: dict[str, Any],
        eval_res: dict[str, Any],
        status: str,
        failure_reason: str | None,
    ) -> str:
        langs = ", ".join(LANGUAGE_NAMES.get(l, l) for l in call.get("languages_used", ["en"]))
        name = lead.get("customer_name") or "Shopper"
        prod = lead.get("requirement_label") or "Unspecified Category"
        budget = lead.get("budget_raw") or "Unspecified Budget"
        cb = lead.get("preferred_callback_time") or "Not scheduled"
        revs = len(lead.get("revisions") or [])
        parts = [
            f"{call['direction'].title()} shopping call with {name} ({langs}).",
            f"Category: {prod}, Budget: {budget}, Delivery/Callback: {cb}.",
            f"Outcome: {eval_res['qualification_status']} (Score {eval_res['qualification_score']}/100) — {eval_res['next_action']}.",
        ]
        if revs:
            parts.append(f"Mid-call revisions handled: {revs}.")
        if call.get("interruption_count"):
            parts.append(f"Interruptions recovered: {call['interruption_count']}.")
        if status == "failed" or failure_reason:
            parts.append(f"Failure reason: {failure_reason or 'call_terminated'}.")
        return " ".join(parts)
