# Teach-Back Network: agents that must prove they were understood

**The job.** Families leave hospital with lines like `Tab. Pan 40 1-0-1 x 5d AC`. Our agents turn a prescription into a medicine card the family
can follow. Doctors ask patients to repeat instructions back, and so do we: an **Explainer** simplifies, a **Blind Reader** that never saw the prescription
says what it would do, and a **Safety Checker** compares. Anything unproven says "Ask the pharmacist", and a person releases the card. **Prescriptions are our example:** the same network could check exam notices or loan terms, given new fact rules (not built). The card is in English and Hindi; fixed rules write the Hindi from proven facts. All data is made up; this is not medical advice.

**Design.** Each agent is a separate process with its own private key, and a profile (skill, owner, permissions) signed by its owner.
Agents ask for a skill; the network offers partners that are permitted, trusted, independently owned and have not seen the prescription; the agent chooses one. Every message is
signed and numbered. Plain code rechecks each report before reputation changes. People see every action and reason, can stop any agent, and can save a signed record.

| Attack | What the bad agent tried | How the network responded | Reputation |
|---|---|---|---|
| Impersonation | Signed an approval as another Checker | Signature failed; traced to the forger; new team finished | 55 → 28 |
| Fake reviews | Five extra accounts praised it | No finished task together, so all refused | Stays 50; each fake account 50 → 25 |
| Bad work | Changed 5 days to 15, said "finished" | Caught against the prescription; new team finished | 55 → 28 |
| Extra: lying Reader, lying Checker | Made up an answer; approved a friend's bad work | Caught by a trap copy and by the recheck | 55 → 28 each |

**Why trust is hard to cheat.** Reputation decides who gets work, never what is approved: every job is checked again, however trusted the agent. Only verified work earns it, less each time with the same partners. A review
counts once per pair, after shared work. A proven fault costs half, and an owner's new agents start no higher than its worst one. One job in five goes to a newcomer or whoever has worked least.

**Bonus: Be the bad agent.** Judges can write their own harmful explanation and try to get it approved, even with the Reader and Checker on their side. The idea came from attacking ourselves: **21 of our first 24** attacks got through.

**What we tested** (pass marks written first, in `experiments/PLAN.md`).
- *Realistic prescriptions, 130 new lines:* 96 of 100 complete ones approved, **0 of 130 unsafe**, 30 of 30 others sent to a person, honest agents blamed on 3 lines
  (limit 3). An earlier version **missed that last mark** with 4. Our own generator wrote the lines, so real ones may be harder.
- *Does blindness help?* On 160 notes with a fact missing, the blind reader noticed 119, a reader who had seen the original 35. **But two much larger models did not need it**
  (24 of 24 and 30 of 32 after seeing the original), so we claim this only for small models.
- *Agents on three companies' models* (Nvidia, OpenAI, Qwen), 25 new lines: 17 of 20 approved, 0 unsafe. The other 3 failed when a free service stopped answering.
- *Attacks:* later rounds got through at first (14 of 29 in one). The worst problem was not an attack: "3/4 tablet" became **4 tablets**, and all three agents agreed.
Now any number or symbol we cannot place sends the line to a person. All 121 saved attacks now fail; new ones may work.

**What we left out, and why.** "If needed", weekly and changing doses go to a person, because four facts cannot describe them. To keep it small, agents run on one computer and scores are lost on
restart. We do not check whether medicines are safe together. One person secretly running several approved owners could still weaken trust.

**AI log.** Claude Code did most of the research, code, tests and this draft. Qwen2.5 1.5B runs the agents on a laptop.
- *Got wrong:* its first safety check only listed dangerous words, so "Do not stop if stomach pain occurs" passed. We changed the rule: nothing new is allowed.
- *Got wrong:* its log said "Chetan chose Divya", but the network had chosen. We changed it so that agents really choose and sign the choice.
- *We rejected:* about ten other ideas, such as invoice checks and flood relief, as too complex or not new.

**Related work.** [TeachBack](https://github.com/HoussemDs/teachback) quizzes the *patient*; [ClearMed](https://github.com/nclfng/clearmed)'s verifier sees the source. Ours asks a *blind agent*, and expects lies.
