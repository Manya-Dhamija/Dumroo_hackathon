# Teach-Back Network: agents that must prove they were understood

**The job.** Families leave hospital with lines like `Tab. Pan 40 1-0-1 x 5d AC`. Our agents turn these into a medicine card the family can follow. Doctors ask patients to repeat instructions back, and so do we: an **Explainer** simplifies, a **Blind Reader** that never saw the prescription says what it would do, and a **Safety Checker** compares. Anything unproven says "Ask the pharmacist", and a person releases the card. **Prescriptions are our example:** the network could also check exam notices or loan terms, given new fact rules (not built). Fixed rules also write the card in Hindi, from proven facts. All data is made up; this is not medical advice.

**Design.** Each agent is a separate process with its own private key, and a profile (skill, owner, permissions) signed by its owner. Agents ask for a skill; the network offers partners that are permitted, trusted, independently owned and have not seen the prescription; the agent chooses one, by a fixed rule. Every message has an Ed25519 signature and a number, so forged and replayed ones are refused. Plain code rechecks each report before reputation changes. People see every action and why, can stop any agent, and can save a tamper-evident record.

| Attack | What the bad agent tried | How the network responded | Reputation |
|---|---|---|---|
| Impersonation | Signed an approval as another Checker | Signature failed; traced to the forger; new team finished | 55 → 28 |
| Fake reviews | Five extra accounts praised it | No finished task together, so all refused | Stays 50; each fake account 50 → 25 |
| Bad work | Changed 5 days to 15, said "finished" | Caught against the prescription; new team finished | 55 → 28 |
| Extra: lying Reader, lying Checker, patient cheat | Made up an answer; approved bad work; honest until trusted | Caught by a trap copy, the recheck, the first cheat | 55 → 28, 55 → 28, 67 → 34 |
| **Partly gets through:** stolen key | Approved bad work with Chetan's real key | Nothing wrong approved, but **Chetan is blamed first**. Once both use one message number, the network sees the copy and stops that key | Chetan 55 → 28 |

**Why trust is hard to cheat.** Reputation decides who gets work, never what is approved: every job is checked again, however trusted the agent. Only verified work earns it, less each time with the same partners. A review counts once per pair, after shared work; fake praise costs only the reviewer, or rivals could abuse it. A proven fault costs half, and an owner's new agents start no higher than its worst one. A shut-out agent can earn its way back through trial jobs.

**Bonus: Be the bad agent.** Judges write their own harmful explanation and try to get it approved, even with the Reader and Checker on their side. The idea came from attacking ourselves: **21 of our first 24** attacks got through.

**What we tested** (for tests on new lines, pass marks were written first; everything is in `experiments/PLAN.md`).
- *Realistic prescriptions, two new sets of 75 lines:* 59 of 60 complete ones approved each time, **0 of 150 unsafe**, 30 of 30 others sent to a person, no honest agent blamed. Earlier, on 130 other lines: 96 of 100, 0 unsafe; two older versions **missed a mark** for blaming honest agents. Our generator wrote all lines.
- *One network left running for 130 lines:* **it shut itself down.** Honest agents lost trust for small mistakes until none was left: 58 of 100 approved. A clearer prompt and a way to earn trust back made it 98 on the same lines, 0 unsafe.
- *Does blindness help?* Of 160 missing facts, the blind reader noticed 119, a reader who had seen the original 35. **But two much larger models did not need it** (24 of 24 and 30 of 32), so we claim this only for small models.
- *Should AI choose partners?* Given our rule in words, our small model chose right 22 of 40 times, and 13 of 40 when one owner boasted; a larger one, 40 of 40. Code is as good, and anyone can check it.
- *Agents on three companies' models*, 25 lines: 17 of 20 approved, 0 unsafe; a free service failed on the other 3.
- *Attacks:* later rounds got through at first (14 of 29 in one). Worst, and not an attack: "3/4 tablet" became **4 tablets**, and all three agents agreed. Now any number we cannot place goes to a person. All 121 saved attacks fail; new ones may work.

**What we left out, and why.** "If needed", weekly and changing doses go to a person: four facts cannot describe them. Agents run on one computer. We do not check whether medicines are safe together. One person secretly running several approved owners could still weaken trust.

**AI log.** Claude Code did most of the research, code, tests and this draft. Qwen2.5 1.5B runs the agents.
- *Got wrong:* its first safety check only listed dangerous words, so "Do not stop if stomach pain occurs" passed. We changed the rule: nothing new is allowed.
- *Got wrong:* its log said "Chetan chose Divya", but the network had chosen. Now agents choose and sign.
- *Got wrong:* its code for saving scores failed if a person pressed Stop during a save. A stress test found it; now fixed.
- *Undone:* its "clearer" retry message cut approvals from 50 to 41 of 75, so we removed it.

**Related work.** [TeachBack](https://github.com/HoussemDs/teachback) quizzes the *patient*; [ClearMed](https://github.com/nclfng/clearmed)'s verifier sees the source. Ours asks a *blind agent*, and expects lies. After reading other public entries we added the stolen-key and patient-cheat tests (credited in the README).
