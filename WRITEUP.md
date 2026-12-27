# Teach-Back Network: agents that must prove they were understood

**The job.** Families leave hospital with lines like `Tab. Pan 40 1-0-1 x 5d AC`. Our agents turn a prescription into a medicine card the family
can follow. Doctors check understanding by asking people to repeat instructions back, so our agents do too: an **Explainer** simplifies, a **Blind Reader** that never saw the prescription
says what it would do, and a **Safety Checker** compares. Anything unproven says "Ask the pharmacist", and a person releases the card. All data is made up; this is not medical advice.

**Design.** Each agent is a separate process with its own private key, and a profile (skill, owner, permissions, reputation) signed by its owner.
Agents ask for a skill; the network offers partners that are permitted, trusted, independently owned and have not seen the prescription. Every message is
signed and numbered. Plain code rechecks each report before reputation changes. People see every action and reason, and can stop one agent or all.

| Attack | What the bad agent tried | How the network responded | Reputation |
|---|---|---|---|
| Impersonation | Signed an approval as another Checker | Signature failed; traced to the forger; new team finished | 55 → 28 |
| Fake reviews | Five extra accounts praised it | No finished task together, so all refused | Stays 50; each fake account 50 → 25 |
| Bad work | Changed 5 days to 15, said "finished" | Caught against the prescription; new team finished | 55 → 28 |
| Extra: lying Reader, lying Checker | Made up an answer; approved a friend's bad work | Caught by a trap copy and by the recheck | 55 → 28 each |

**Why trust is hard to cheat.** Only verified work earns reputation, and less each time with the same partners. A review counts once per pair, after a shared verified
task. One proven fault costs half, and an owner's new agents start no higher than its worst one.

**Bonus: Be the bad agent.** Judges can write their own harmful explanation and try to get it approved. The idea came from attacking ourselves: our first red team got **21 of 24** attacks through.

**What we tested** (pass marks written first, in `experiments/PLAN.md`).
- *Realistic prescriptions, 130 new lines:* 94 of 100 complete ones approved, **0 of 130 unsafe**, 30 of 30 others sent to a person. **We missed one mark:** honest agents were blamed on 4 lines (limit 3).
- *Does blindness help?* On 160 notes with a fact missing, the blind reader noticed 119, a reader who had seen the original 35. **But two much larger models did not need it**
  (24 of 24 and 30 of 32 after seeing the original), so we claim this only for small models.
- *Attacks:* later rounds still got through at first: 12 of 28, 9 of 20, 9 dangerous lines of 40 (including "Do not take Tab. A") and 14 of 29 written with only permitted words. All 116 now fail, but we fixed them knowing them. New ones may work.

**What we left out, and why.** "If needed", weekly and changing doses go to a person, because four facts cannot describe them. Agents run on one computer and scores are lost on
restart; we spent the time on attacks instead. We do not check whether medicines are safe together. One person secretly running several approved owners could still weaken trust.

**AI log.** Claude Code did most of the research, code, tests and this draft. Qwen2.5 1.5B runs the agents on a laptop.
- *Got wrong:* all three agents agreed on "2 tablets" when no amount was written. Now the number must be in the prescription.
- *Got wrong:* its first safety check listed dangerous words, and "Do not stop if stomach pain occurs" passed. Now nothing new is allowed unless the prescription supports it.
- *Got wrong:* a trap copy contradicted itself, so an honest agent was punished. A larger model exposed it.
- *We rejected:* about ten other ideas (invoice checks, flood relief, correcting false facts) as too complex, not new enough, or too hard for a small model.

**Related work.** [TeachBack](https://github.com/HoussemDs/teachback) (another hackathon's project) simplifies discharge letters, then quizzes the *patient*. [ClearMed](https://github.com/nclfng/clearmed) uses a team of agents whose
verifier sees the source. Ours differs in asking a *blind agent* first, and in assuming that agents may lie: identity, reputation and attacks.
Too much context can [bias AI judges](https://aclanthology.org/2025.findings-emnlp.805/), and ISMP lists [abbreviations that cause errors](https://online.ecri.org/hubfs/ISMP/Resources/ISMP_ErrorProneAbbreviation_List.pdf).
