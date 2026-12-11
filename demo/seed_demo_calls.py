"""Seed realistic VeloraCart e-commerce calls (successful multilingual + failed handling) into SQLite."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.call_manager import CallManager
from backend.db import Database


def seed() -> None:
    db = Database()
    if db.list_calls(limit=1):
        print("Database already contains calls; skipping seed.")
        return

    mgr = CallManager(db)

    c1 = mgr.start_call(direction="outbound", customer_phone="+91-9840556677", language="en", recording_permitted=True)
    mgr.process_customer_turn(c1["id"], "Hello, my name is Karthik. I was looking at jackets around 6000.")
    mgr.process_customer_turn(c1["id"], "தமிழில் பேசலாம். Actually I changed my mind, எனக்கு 55 ஆயிரம் லேப்டாப் வேண்டும்.", interrupted=True)
    mgr.process_customer_turn(c1["id"], "நிச்சயமாக வாங்க விரும்புகிறேன். நாளை காலை 11 மணிக்கு அழைக்கவும்.")
    mgr.end_call(c1["id"], status="completed", duration_sec=88)

    c2 = mgr.start_call(direction="inbound", customer_phone="+91-9820445566", language="hi")
    mgr.process_customer_turn(c2["id"], "जी नमस्ते, मेरा नाम प्रिया है। मुझे 42 हजार का स्मार्ट टीवी चाहिए।", interrupted=True)
    mgr.process_customer_turn(c2["id"], "हाँ बिल्कुल, कल शाम 4 बजे कॉल करें।")
    mgr.end_call(c2["id"], status="completed", duration_sec=64)

    c3 = mgr.start_call(direction="outbound", customer_phone="+91-9811223344", language="ta")
    mgr.handle_silence(c3["id"], silence_seconds=8)
    mgr.handle_silence(c3["id"], silence_seconds=16)
    mgr.handle_silence(c3["id"], silence_seconds=24)

    c4 = mgr.start_call(direction="inbound", customer_phone="+91-9899776655", language="en")
    mgr.process_customer_turn(c4["id"], "...")
    mgr.process_customer_turn(c4["id"], "uhh??")
    mgr.process_customer_turn(c4["id"], "noise")

    print("Seeded 4 VeloraCart sample calls (2 successful, 2 failed).")


if __name__ == "__main__":
    seed()
