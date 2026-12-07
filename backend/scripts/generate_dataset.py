# Owner: M3 (ML)
"""Entry point (from backend/):  python -m scripts.generate_dataset --seed 42
Writes data/complaints_labelled.jsonl (default 250 synthetic complaints, 50 per category) from templates with slot
values and noise (typos, lower-case, dropped punctuation). Schema: docs/01-design/DATASET_AND_EVALUATION.md section 1.

HONEST LIMITATION: templates reuse phrasings, so a random train/test split is optimistic (near-duplicate sentences land
on both sides). The hand-written hard test set (Step 5) is the number to quote to the panel, not this split."""
from __future__ import annotations

import argparse
import json
import random
from datetime import datetime, timedelta, timezone
from pathlib import Path

IST = timezone(timedelta(hours=5, minutes=30))
AREAS = ["Sardarpura, Jodhpur", "Shastri Nagar, Jodhpur", "Malviya Nagar, Jaipur", "Vaishali Nagar, Jaipur",
         "Andheri, Mumbai", "Koramangala, Bengaluru", "Salt Lake, Kolkata", "Adyar, Chennai"]
AMOUNTS = ["149", "199", "239", "299", "399", "599", "719"]
TIMES = ["8 AM", "10:15 AM", "1 PM", "6:30 PM", "9 PM"]
SIGNALS = ["", "", "", " this is urgent", " I work from home", " third time I am complaining"]

# category -> (service, intent, label_urgency, templates). {amt} {time} are slot values.
SPEC: dict[str, list[tuple[str, str, list[str]]]] = {
    "Network": [
        ("mobile_data", "no_service", [
            "no internet since {time}, mobile data not working", "mobile data stopped working, no signal at home",
            "internet is down in my area since {time}", "no network coverage at all, calls also not connecting",
            "4G not working since morning, data is down", "tower seems down, no signal and no internet"]),
        ("mobile_data", "slow_speed", [
            "internet speed is very slow since yesterday", "4G speed is so slow that pages do not load",
            "data is extremely slow in the evening", "speed has dropped badly, video keeps buffering"]),
        ("voice", "network_issue", [
            "calls keep dropping in my area", "voice quality is poor and calls cut off every minute",
            "network coverage is very weak inside my house"]),
    ],
    "Recharge": [
        ("prepaid", "recharge_not_credited", [
            "recharged {amt} via UPI at {time} but plan is not active, money debited",
            "I paid {amt} for recharge, amount deducted but no data pack added",
            "recharge of {amt} failed but money was cut from my bank", "top up of {amt} done, balance not updated",
            "paid {amt} through PhonePe, plan not credited yet", "recharge successful message but talktime not added"]),
    ],
    "Billing": [
        ("postpaid", "billing_dispute", [
            "charged twice on my postpaid bill, wrong invoice amount", "my bill shows {amt} extra charges I never used",
            "bill amount is much higher than my plan of {amt}", "I was billed for a service I did not activate",
            "invoice has a wrong late fee even though I paid on time", "roaming charges on my bill but I never travelled"]),
    ],
    "Activation": [
        ("prepaid", "activation_pending", [
            "new SIM card not activated after KYC", "port in request pending for many days, number not active",
            "SIM activation still not done even after submitting documents", "my new connection is not yet activated",
            "I requested international roaming activation but it is not switched on",
            "eSIM activation stuck, QR code not working"]),
    ],
    "Other": [
        ("other", "general_query", [
            "how do I change my registered address", "where is your nearest store", "what are your customer care timings",
            "I want to update my email on my account", "how can I get a duplicate invoice copy",
            "please tell me the process to change my name on the connection"]),
    ],
}
_TYPO = {"internet": "interent", "recharge": "recharg", "network": "netwrok", "activated": "activted", "charged": "chaged"}


def _noise(text: str, rng: random.Random) -> str:
    roll = rng.random()
    if roll < 0.25:
        text = text.lower()
    if roll > 0.80:
        for word, typo in _TYPO.items():
            if word in text and rng.random() < 0.7:
                text = text.replace(word, typo, 1)
                break
    if rng.random() < 0.3:
        text = text.rstrip(".!") + rng.choice(["", "!!", " pls help", " please check"])
    return text


def generate(per_category: int = 50, seed: int = 42) -> list[dict]:
    rng = random.Random(seed)  # fixed seed: same file every run (reproducibility)
    base = datetime(2026, 12, 1, 9, 0, tzinfo=IST)
    rows: list[dict] = []
    for category, groups in SPEC.items():
        for n in range(per_category):
            service, intent, templates = groups[n % len(groups)]
            text = rng.choice(templates).format(amt=rng.choice(AMOUNTS), time=rng.choice(TIMES))
            signal = rng.choice(SIGNALS)
            text = _noise(text, rng) + signal
            rows.append({
                "id": f"L-{len(rows) + 1:04d}", "text": text, "channel": rng.choice(["app", "web", "email", "chat"]),
                "service": service, "location": rng.choice(AREAS),
                "reported_at": (base + timedelta(minutes=rng.randint(0, 60 * 24 * 4))).isoformat(),
                "customer_ref": f"CUST-{rng.randint(10000, 99999)}", "label_category": category, "label_intent": intent,
                "is_ambiguous": False})
    rng.shuffle(rows)
    return rows


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--per-category", type=int, default=50)
    parser.add_argument("--out", default="data/complaints_labelled.jsonl")
    args = parser.parse_args()
    rows = generate(args.per_category, args.seed)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n", encoding="utf-8")
    print(f"wrote {len(rows)} complaints to {out}")


if __name__ == "__main__":
    main()
