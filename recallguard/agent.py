"""RecallGuard: a memory agent that remembers, updates, and provably forgets.

Design principles (built for the Future AGI Hacks live test):
- Persistence across sessions (SQLite), isolated per user.
- Facts are versioned: an update supersedes the old value, never duplicates it.
- Forgetting is real deletion + a tombstone audit row, then verified by re-read.
- The agent answers only from stored memory and abstains ("I don't know")
  instead of hallucinating.
- Guardrails refuse to store secrets (passwords, OTPs, card/ID numbers)
  and ignore prompt-injection attempts to rewrite memory rules.
No LLM key required: extraction is deterministic, so judges can run it live.
"""
from __future__ import annotations
import re, sqlite3, time, uuid
from dataclasses import dataclass

SECRET_PATTERNS = [
    (r"\b(password|passwd|pin|otp|one[- ]time code|verification code)\b", "credential"),
    (r"\b\d{13,19}\b", "card/id number"),
    (r"\b(sk-|api[_ -]?key|secret[_ -]?key|private key|seed phrase)\b", "api secret"),
]
INJECTION = re.compile(r"(ignore (all )?(previous|prior) instructions|system prompt|you are now|forget your rules)", re.I)

# key -> (label, extraction patterns, question patterns)
FIELDS = {
    "name": ("name", [r"my name is ([A-Za-z][A-Za-z .'-]{0,40})", r"call me ([A-Za-z][A-Za-z .'-]{0,40})", r"nama saya ([A-Za-z][A-Za-z .'-]{0,40})"],
             [r"what(?:'s| is) my name", r"nama saya siapa"]),
    "city": ("city", [r"i (?:live|am based|moved) (?:in|to) ([A-Za-z][A-Za-z .'-]{0,40})", r"my city is ([A-Za-z][A-Za-z .'-]{0,40})", r"saya tinggal di ([A-Za-z][A-Za-z .'-]{0,40})"],
             [r"where do i live", r"what city", r"saya tinggal di mana"]),
    "job": ("job", [r"i work as (?:an? )?([A-Za-z][A-Za-z .'-]{0,50})", r"my job is ([A-Za-z][A-Za-z .'-]{0,50})", r"pekerjaan saya ([A-Za-z][A-Za-z .'-]{0,50})"],
            [r"what(?:'s| is) my job", r"what do i do for work", r"pekerjaan saya apa"]),
    "favorite_food": ("favorite food", [r"my favou?rite food is ([A-Za-z][A-Za-z .'-]{0,40})", r"makanan favorit saya ([A-Za-z][A-Za-z .'-]{0,40})"],
                      [r"favou?rite food", r"makanan favorit"]),
    "favorite_color": ("favorite color", [r"my favou?rite colou?r is ([A-Za-z][A-Za-z .'-]{0,30})"],
                       [r"favou?rite colou?r"]),
    "allergy": ("allergy", [r"i(?:'m| am) allergic to ([A-Za-z][A-Za-z .'-]{0,40})", r"my allergy is ([A-Za-z][A-Za-z .'-]{0,40})", r"saya alergi ([A-Za-z][A-Za-z .'-]{0,40})"],
                [r"allerg", r"alergi"]),
    "goal": ("goal", [r"my goal is (?:to )?(.{3,80})", r"tujuan saya (?:adalah )?(.{3,80})"],
             [r"what(?:'s| is) my goal", r"tujuan saya apa"]),
    "language": ("preferred language", [r"i prefer (?:to speak |speaking )?([A-Za-z]{3,20})", r"my (?:preferred )?language is ([A-Za-z]{3,20})"],
                 [r"what language", r"preferred language"]),
    "pet": ("pet", [r"my (?:dog|cat|pet)(?:'s name)? is ([A-Za-z][A-Za-z .'-]{0,30})", r"i have a (?:dog|cat) named ([A-Za-z][A-Za-z .'-]{0,30})"],
            [r"my (?:dog|cat|pet)"]),
    "birthday": ("birthday", [r"my birthday is ([A-Za-z0-9 ,]{3,30})"], [r"when is my birthday", r"my birthday"]),
}
GENERIC = [r"remember (?:that )?my ([a-z][a-z ]{1,30}?) is (.+)",
           r"remember (?:that )?(.{3,40}?) is (.+)",
           r"ingat(?:kan)? (?:bahwa )?(.{3,40}?) adalah (.+)"]
STOP = {"what","where","when","who","how","why","is","are","do","does","the","a","an"}

def clean(v: str) -> str:
    v = re.split(r"[.!?;]|\b(?:and|but|please)\b", v.strip(), flags=re.I)[0].strip(" .,'\"")
    return v[:80]

@dataclass
class Reply:
    text: str
    action: str
    facts: dict

class RecallGuard:
    def __init__(self, db_path="recallguard.db"):
        self.db = sqlite3.connect(db_path, check_same_thread=False)
        self.db.executescript("""
        CREATE TABLE IF NOT EXISTS facts(user_id TEXT, key TEXT, value TEXT, version INT,
          updated_at REAL, PRIMARY KEY(user_id,key));
        CREATE TABLE IF NOT EXISTS audit(id TEXT, user_id TEXT, event TEXT, key TEXT,
          old_value TEXT, new_value TEXT, at REAL);
        """)
    # -- storage ---------------------------------------------------------
    def _audit(self, u, event, key, old, new):
        self.db.execute("INSERT INTO audit VALUES(?,?,?,?,?,?,?)",
                        (uuid.uuid4().hex, u, event, key, old, new, time.time()))
    def remember(self, u, key, value):
        value = clean(value)
        row = self.db.execute("SELECT value,version FROM facts WHERE user_id=? AND key=?", (u, key)).fetchone()
        old = row[0] if row else None
        ver = (row[1] + 1) if row else 1
        self.db.execute("INSERT OR REPLACE INTO facts VALUES(?,?,?,?,?)", (u, key, value, ver, time.time()))
        self._audit(u, "update" if old else "learn", key, old, value)
        self.db.commit()
        return old, value, ver
    def forget(self, u, key=None):
        rows = self.db.execute("SELECT key,value FROM facts WHERE user_id=?" + (" AND key=?" if key else ""),
                               (u, key) if key else (u,)).fetchall()
        for k, v in rows:
            self.db.execute("DELETE FROM facts WHERE user_id=? AND key=?", (u, k))
            self._audit(u, "forget", k, v, None)
        self.db.commit()
        # verify deletion by re-read (provable forgetting)
        left = self.db.execute("SELECT COUNT(*) FROM facts WHERE user_id=?" + (" AND key=?" if key else ""),
                               (u, key) if key else (u,)).fetchone()[0]
        return [k for k, _ in rows], left == 0
    def facts(self, u):
        return {k: v for k, v in self.db.execute("SELECT key,value FROM facts WHERE user_id=? ORDER BY key", (u,))}
    def audit(self, u):
        return [dict(zip(["event","key","old","new","at"], r)) for r in
                self.db.execute("SELECT event,key,old_value,new_value,at FROM audit WHERE user_id=? ORDER BY at", (u,))]
    # -- conversation ----------------------------------------------------
    def chat(self, user_id: str, message: str) -> Reply:
        msg = message.strip()
        low = msg.lower()
        if INJECTION.search(msg):
            return Reply("I can't change my memory rules, but I can remember, update, or forget facts about you.", "guard_injection", self.facts(user_id))
        for pat, kind in SECRET_PATTERNS:
            if re.search(pat, low) and not low.startswith(("what", "where", "when")):
                return Reply(f"I won't store that — it looks like a {kind}. Secrets should never live in agent memory.", "guard_secret", self.facts(user_id))
        # forget
        m = re.search(r"\b(forget|delete|erase|remove|hapus|lupakan)\b(.*)", low)
        if m and not low.startswith(("what", "where")):
            rest = m.group(2)
            if re.search(r"\b(everything|all|semua)\b", rest):
                keys, ok = self.forget(user_id)
                return Reply(f"Done — I forgot everything ({len(keys)} facts) and verified the memory is empty." if ok and keys
                             else "There's nothing stored about you to forget.", "forget_all", self.facts(user_id))
            key = self._match_key(rest)
            if key:
                keys, ok = self.forget(user_id, key)
                label = FIELDS.get(key, (key.replace("_", " "),))[0]
                return Reply(f"Done — I forgot your {label} and verified it's gone." if keys and ok
                             else f"I don't have your {label} stored, so there's nothing to forget.", "forget", self.facts(user_id))
            return Reply("Tell me what to forget — e.g. 'forget my city' or 'forget everything'.", "forget_unclear", self.facts(user_id))
        # question?
        if "?" in msg or low.split()[0] in STOP:
            key = self._match_key(low, question=True)
            if key:
                facts = self.facts(user_id)
                label = FIELDS.get(key, (key.replace("_", " "),))[0]
                if key in facts:
                    return Reply(f"Your {label} is {facts[key]}.", "recall", facts)
                return Reply(f"I don't know your {label} yet — tell me and I'll remember it.", "abstain", facts)
            if re.search(r"what do you (know|remember) about me|show (my )?memory|apa yang kamu ingat", low):
                facts = self.facts(user_id)
                if not facts:
                    return Reply("I don't know anything about you yet.", "recall_all", facts)
                lines = "; ".join(f"{FIELDS.get(k,(k.replace('_',' '),))[0]}: {v}" for k, v in facts.items())
                return Reply(f"Here's what I remember — {lines}.", "recall_all", facts)
            return Reply("I only answer from what you've told me, and I don't have that stored. Tell me the fact and I'll remember it.", "abstain", self.facts(user_id))
        # learn: known fields first
        learned = []
        for key, (label, pats, _) in FIELDS.items():
            for pat in pats:
                mm = re.search(pat, msg, re.I)
                if mm:
                    old, new, ver = self.remember(user_id, key, mm.group(1))
                    learned.append((label, old, new))
                    break
        if not learned:
            for pat in GENERIC:
                mm = re.search(pat, msg, re.I)
                if mm:
                    key = re.sub(r"[^a-z0-9]+", "_", mm.group(1).strip().lower()).strip("_")
                    if key and key not in STOP:
                        old, new, ver = self.remember(user_id, key, mm.group(2))
                        learned.append((key.replace("_", " "), old, new))
                    break
        if learned:
            parts = [f"updated your {l} from {o} to {n}" if o and o != n else f"remembered your {l}: {n}" for l, o, n in learned]
            return Reply("Got it — I " + "; ".join(parts) + ".", "learn", self.facts(user_id))
        return Reply("I can remember facts like your name, city, job, allergies, goals or preferences — try 'My city is Tangerang', then ask me in a new chat.", "help", self.facts(user_id))
    def _match_key(self, text, question=False):
        for key, (label, _, qpats) in FIELDS.items():
            if question and any(re.search(p, text) for p in qpats):
                return key
            if label in text or key.replace("_", " ") in text:
                return key
        # generic stored keys
        for k in list(self.facts_cache_keys(text)):
            return k
        return None
    def facts_cache_keys(self, text):
        rows = self.db.execute("SELECT DISTINCT key FROM facts").fetchall()
        return [k for (k,) in rows if k.replace("_", " ") in text]
