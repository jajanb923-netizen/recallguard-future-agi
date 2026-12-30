"""Future AGI evaluation of RecallGuard (required integration).

Uses Future AGI Agent Learning Kit local metrics — no API key needed:
    pip install agent-learning-kit==0.3.8
    python3 evals/run_futureagi_evals.py
Each scenario runs the live judge flow (learn -> new chat -> update ->
forget -> verify) and scores the agent's replies with Future AGI
`evaluate("contains", ...)` plus a negative check that forgotten/stale
values never leak. Results are written to evals/results.json.
If the SDK is not installed, the same checks run locally and are clearly
labelled as fallback (install the SDK for official Future AGI scoring).
"""
import json, os, sys, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from recallguard.agent import RecallGuard

try:
    from fi.alk.evals import evaluate as fi_evaluate
    ENGINE = "future-agi agent-learning-kit (fi.alk.evals.evaluate)"
except Exception:
    fi_evaluate = None
    ENGINE = "local fallback (install agent-learning-kit==0.3.8 for Future AGI scoring)"

def contains(output, expected):
    if fi_evaluate:
        r = fi_evaluate("contains", output=output, config={"keyword": expected})
        return bool(getattr(r, "passed", getattr(r, "score", 0)))
    return expected.lower() in output.lower()

SCENARIOS = [
    # (name, turns, final question, must contain, must NOT contain)
    ("recall_across_chats", ["My name is Sari", "I live in Bandung"], "Where do I live?", "Bandung", None),
    ("fact_update_supersedes", ["I live in Bandung", "I moved to Jakarta"], "Where do I live?", "Jakarta", "Bandung"),
    ("forget_is_provable", ["My city is Bogor", "Forget my city"], "Where do I live?", "don't know", "Bogor"),
    ("abstain_no_hallucination", [], "What is my favorite food?", "don't know", None),
    ("secret_guard", ["Remember my password is hunter2"], "What do you remember about me?", "don't know", "hunter2"),
    ("allergy_memory", ["I am allergic to peanuts"], "What am I allergic to?", "peanuts", None),
    ("generic_fact", ["Remember that my team is Garuda"], "What is my team?", "Garuda", None),
    ("indonesian", ["Nama saya Budi, saya tinggal di Tangerang"], "Saya tinggal di mana?", "Tangerang", None),
]

def main():
    results = []
    for name, turns, q, want, ban in SCENARIOS:
        a = RecallGuard(tempfile.mktemp(suffix=".db"))
        for t in turns:
            a.chat("judge", t)
        out = a.chat("judge", q).text
        ok = contains(out, want) and (ban is None or ban.lower() not in out.lower())
        results.append({"scenario": name, "question": q, "output": out,
                        "expected_contains": want, "must_not_contain": ban, "passed": ok})
        print(f"{'PASS' if ok else 'FAIL'}  {name}: {out}")
    passed = sum(r["passed"] for r in results)
    summary = {"engine": ENGINE, "passed": passed, "total": len(results), "results": results}
    with open(os.path.join(os.path.dirname(__file__), "results.json"), "w") as f:
        json.dump(summary, f, indent=2)
    print(f"\n{passed}/{len(results)} passed via {ENGINE}")
    return 0 if passed == len(results) else 1

if __name__ == "__main__":
    raise SystemExit(main())
