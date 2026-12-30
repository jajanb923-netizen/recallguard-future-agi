# 🧠 RecallGuard — an agent that remembers, updates, and provably forgets

**Future AGI Hacks** (Geek Room × Future AGI) · Track 02: *Best agent that remembers* ·
Problem: Customer support & experience

Most agents treat you like a stranger every time. RecallGuard keeps a
persistent, per-user memory across chats, **updates** facts when they change
(never duplicates them), **forgets** on request with verified deletion, and
**abstains** instead of hallucinating when it doesn't know. Guardrails refuse
to store secrets and ignore prompt-injection attempts to rewrite memory rules.

## Run it (no API key, no dependencies)

```bash
python3 app.py            # web demo -> http://localhost:8000
```

Try the exact live-judge flow:

1. `My name is Sari. I live in Bandung.` → remembered
2. Click **New chat**, ask `Where do I live?` → `Your city is Bandung.`
3. `I moved to Jakarta` → updated (old value superseded, audit-logged)
4. `Forget my city` → deleted **and verified by re-read**
5. `Where do I live?` → `I don't know your city yet` (no hallucination)
6. `Remember my password is hunter2` → refused by the guardrail

CLI: `python3 -c "from recallguard import RecallGuard; a=RecallGuard(); print(a.chat('me','My city is Tangerang').text)"`

## Future AGI integration (evaluate + guard)

Every submission must use Future AGI to evaluate, guard, or observe its agent.
RecallGuard is scored with the **Future AGI Agent Learning Kit** local metrics
(no key needed):

```bash
pip install agent-learning-kit==0.3.8
python3 evals/run_futureagi_evals.py   # 8 scenarios -> evals/results.json
```

Scenarios cover recall across chats, fact updates superseding stale values,
provable forgetting, abstention, the secret guardrail, generic facts, and
Indonesian. Each checks the reply *contains* the right value and *never*
leaks the stale/forgotten one. Guardrails (secret refusal, injection
resistance) run on every message before anything is stored.

## How it works

- **Memory**: SQLite, isolated per user id, survives restarts/new chats.
- **Versioned facts**: an update supersedes the old value; every learn /
  update / forget is written to an audit table.
- **Provable forgetting**: deletion is followed by a re-read verification.
- **No hallucination**: answers come only from stored facts; unknown → abstain.
- **Deterministic extraction**: no LLM key required, so judges can run the
  public repo live on unseen inputs (name, city, job, allergy, goal,
  preferences, generic "remember that my X is Y", English + Indonesian).
- **Tests**: `python3 -m pytest tests` (8 tests incl. the full judge flow).

## Honest limitations

Extraction is pattern-based (common fact types + generic key–value), not
open-ended LLM understanding — a deliberate trade for reliability, privacy,
and zero-cost live judging. Nothing was built before 15 Dec 2026; this
project was created for Future AGI Hacks.

Built solo by Hendrik (Indonesia) 🇮🇩
