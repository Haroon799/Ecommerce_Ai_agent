"""Executable runner for all 18 e-commerce conversation scenarios."""

from __future__ import annotations

from typing import Any

from backend.call_manager import CallManager
from tests.scenarios_data import SCENARIOS


def run_scenario(scenario: dict[str, Any], manager: CallManager) -> dict[str, Any]:
    call = manager.start_call(
        direction=scenario["direction"],
        customer_phone=scenario["phone"],
        language=scenario["initial_language"],
        recording_permitted=bool(scenario.get("recording_permitted", False)),
    )
    call_id = call["id"]

    for step in scenario["steps"]:
        if call["status"] != "active":
            break
        if step["type"] == "turn":
            call = manager.process_customer_turn(
                call_id,
                text=step["text"],
                interrupted=bool(step.get("interrupted", False)),
            )
        elif step["type"] == "silence":
            call = manager.handle_silence(call_id, silence_seconds=int(step.get("seconds", 8)))

    if call["status"] == "active":
        call = manager.end_call(call_id, status="completed")

    passed, details = _verify_expectations(call, scenario.get("expect", {}))
    return {
        "id": scenario["id"],
        "title": scenario["title"],
        "description": scenario["description"],
        "call_id": call_id,
        "passed": passed,
        "details": details,
        "qualification_status": call["qualification_status"],
        "status": call["status"],
    }


def _verify_expectations(call: dict[str, Any], expect: dict[str, Any]) -> tuple[bool, str]:
    failures: list[str] = []
    lead = call.get("lead") or {}
    events = {t.get("event_type") for t in call.get("turns", [])}

    if "status" in expect and call["status"] != expect["status"]:
        failures.append(f"expected status={expect['status']}, got {call['status']}")
    if "qual" in expect and call["qualification_status"] != expect["qual"]:
        failures.append(f"expected qual={expect['qual']}, got {call['qualification_status']}")
    if "qual_not" in expect and call["qualification_status"] == expect["qual_not"]:
        failures.append(f"did not expect qual={expect['qual_not']}")
    if "failure_reason" in expect and call.get("failure_reason") != expect["failure_reason"]:
        failures.append(f"expected failure={expect['failure_reason']}, got {call.get('failure_reason')}")
    if "requirement" in expect and lead.get("requirement") != expect["requirement"]:
        failures.append(f"expected req={expect['requirement']}, got {lead.get('requirement')}")
    if "customer_name" in expect and lead.get("customer_name") != expect["customer_name"]:
        failures.append(f"expected name={expect['customer_name']}, got {lead.get('customer_name')}")
    if "budget_inr" in expect and lead.get("budget_inr") != expect["budget_inr"]:
        failures.append(f"expected budget={expect['budget_inr']}, got {lead.get('budget_inr')}")
    if "langs" in expect and call.get("languages_used") != expect["langs"]:
        failures.append(f"expected langs={expect['langs']}, got {call.get('languages_used')}")
    if "langs_contains" in expect:
        missing = [l for l in expect["langs_contains"] if l not in (call.get("languages_used") or [])]
        if missing:
            failures.append(f"missing languages {missing}")
    if "min_interruptions" in expect and call.get("interruption_count", 0) < expect["min_interruptions"]:
        failures.append(f"expected interruptions>={expect['min_interruptions']}")
    if "min_revisions" in expect and len(lead.get("revisions") or []) < expect["min_revisions"]:
        failures.append(f"expected revisions>={expect['min_revisions']}")
    if "has_event" in expect and expect["has_event"] not in events:
        failures.append(f"missing event {expect['has_event']}")

    if failures:
        return False, "; ".join(failures)
    return True, f"Outcome: {call['qualification_status']} | Langs: {','.join(call.get('languages_used', []))}"


def run_scenario_by_id(scenario_id: str, manager: CallManager) -> dict[str, Any]:
    by_id = {s["id"]: s for s in SCENARIOS}
    sc = by_id[scenario_id]
    if sc.get("depends_on"):
        run_scenario(by_id[sc["depends_on"]], manager)
    return run_scenario(sc, manager)


def run_all_scenarios(manager: CallManager) -> dict[str, Any]:
    results = [run_scenario(sc, manager) for sc in SCENARIOS]
    passed = sum(1 for r in results if r["passed"])
    return {"total": len(results), "passed": passed, "failed": len(results) - passed, "results": results}
