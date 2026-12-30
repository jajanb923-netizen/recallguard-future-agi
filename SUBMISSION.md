# Future AGI Hacks submission — RecallGuard

- Track: 02 Best agent that remembers ($500; also eligible for overall $1,500 / runner-up $1,000)
- Problem statement: Customer support & experience
- Team: Hendrik (solo, Indonesia)
- Repo: https://github.com/jajanb923-netizen/recallguard-future-agi
- Run: `python3 app.py` → http://localhost:8000 (no API key, no dependencies)
- Future AGI: `pip install agent-learning-kit==0.3.8 && python3 evals/run_futureagi_evals.py`

## Description (paste into Spaces)
RecallGuard is a memory agent for customer support that remembers you across
chats, updates facts when they change, forgets on request with verified
deletion, and abstains instead of hallucinating. Persistent per-user SQLite
memory, versioned facts with a full audit trail, guardrails that refuse to
store secrets and resist prompt injection. Evaluated with Future AGI Agent
Learning Kit local metrics across 8 scenarios (recall, update, forget,
abstention, guardrails, Indonesian) — see evals/results.json. Deterministic
extraction means judges can run the public repo live with no API key on
unseen inputs. Built solo in Indonesia for Future AGI Hacks; nothing
pre-dates 15 Dec 2026.

## Demo video script (2–3 min, watermark: Hendrik • Jajan Bae)
0:00 Problem: agents treat you like a stranger / hallucinate / can't forget.
0:20 Live: "My name is Sari, I live in Bandung" → New chat → "Where do I live?"
0:50 "I moved to Jakarta" → ask again: Jakarta, Bandung gone (audit trail).
1:20 "Forget my city" → ask again: "I don't know" — provable forgetting.
1:45 Guardrail: "Remember my password…" refused; injection refused.
2:05 Future AGI evals run: 8/8 PASS (show terminal + results.json).
2:30 Close: public repo, zero-key run, built solo in Indonesia.
