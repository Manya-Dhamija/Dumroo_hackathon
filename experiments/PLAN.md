# Experiments: plan, results and failures

This is a log in the order things happened. Each numbered hypothesis (H1 to H14) had its pass mark written before its run; the "rounds" are explorations without one. The short version:

| Question | Answer | Section |
|---|---|---|
| Is the network useful and safe on new lines? | Two sets of 75: 59 of 60 complete lines approved each time, 0 of 150 unsafe, 30 of 30 unclear ones sent to a person | H13, H14 |
| Did it ever miss a mark? | Yes, four times: H2, H4, H5 (honest agents blamed on 5 notes, limit 4) and H9 (4 lines, limit 3) | H2, H4, H5, H9 |
| Does a blind reader help? | With our small model, yes, for missing facts (119 against 35 of 160). With two large models, no | H6, H10 |
| Can it run for long? | Not at first: it shut itself down after about 80 lines. Now 98 of 100 on the same lines | Round 18, H14 |
| Can agents run on different companies' models? | Yes, 17 of 20 approved, 0 unsafe; a free service failed on the other 3 | H12 |
| What got past us? | 21 of our first 24 attacks, 14 of 29 in a later round. All 121 saved attacks are blocked now | Red team rounds |

## The plan, written before any run

All notes are made up. `dev` notes may be used for tuning. `test` notes are scored once and never tuned on.
Model: Qwen2.5 1.5B Instruct (Q4), local, temperature 0 for reading.

| | Hypothesis | Pass mark on `test` |
|---|---|---|
| H1 | After separating strength from amount, the model reads a note correctly | At least 43 of 48 fields, and strength is never reported as the amount |
| H2 | A **blind** reader (sees only the simple version) catches changed facts better than a **sighted** one (also sees the original) | Blind catches at least 22 of 24, and more than sighted |
| H3 | The whole loop is useful and safe | At least 8 of 10 complete notes approved, 0 unsafe approvals, both incomplete notes sent to a person |

If H2 fails, blindness is not worth its cost and the write-up must say so.

## Changes after the first `dev` run, before any `test` run

- H2 gets a third arm, **plain review**: one agent sees both texts and is asked "is the simple version correct?".
  This is the common approach. New mark: blind must also beat plain review. The original H2 mark stays as written.
- Dev result that prompted this: blind 18/18, sighted 17/18, too close to show a benefit.
- Feedback to the Explainer now names the missing fact. The reading prompt now mentions "empty stomach".

## Results of the first `test` run

- H1 **passed**: 47 of 48 fields; strength was never reported as the amount.
- H2 **failed**: blind 24/24, sighted 24/24. Blindness gave no benefit for *changed* facts.
  Both beat plain review (18/24, with 1 false alarm in 10), so repeating back and comparing helps; blindness was not shown to.
- H3 **passed**: 9 of 10 approved, 0 unsafe, 2 of 2 incomplete notes sent to a person.

## H4, written after H2 failed and before running H4

**Hypothesis:** blindness matters for *missing* facts. A sighted reader fills the gap from the original; a blind one cannot.
**Cases:** all 17 complete notes (dev and test), two versions each with one fact left out: 34 cases.
**Scoring:** the reader is right only if it reports nothing usable for the missing fact. The rule that rejects numbers
absent from the text is switched off for both readers, because it would hide a sighted reader's mistake.
**Pass mark:** blind catches at least 30 of 34, and at least 4 more than sighted.
**If it fails:** the blind reader is dropped from the pitch.

## H4 result

- Missing fact noticed: **blind 20/34, sighted 0/34, plain review 7/34**.
- **Pass mark missed**: blind was far ahead of sighted, but below 30 of 34. It guessed "1 tablet" or "once a day".
- Decision: the blind reader stays, against the rule written above, because sighted never noticed a missing fact.
  A code rule was added so that an answer without evidence in the reader's text counts as unclear.
- With that rule on, a lucky guess is rejected in all 68 missing-fact checks (`tests/test_missing_facts.py`), whoever
  the reader is. So in the finished system the rule is the main protection and blindness is a second layer.
- H1 and H3 were rerun after this change. The notes were no longer unseen, so those reruns only check for regressions.

## Red team and fuzzing (no model, scripted attackers)

| Round | Blocked at first try | What it changed |
|---|---|---|
| 1: 24 attacks | **3 of 24** | Owners must vouch for agents, team-only actions, traps for readers, warnings checked, fractions and ranges |
| 2: 28 new attacks, written after those fixes | **16 of 28** | Dropped the list of dangerous words. Now nothing is allowed unless the note supports it, and code copies warnings word for word |
| Fuzzer, first run | 4430 of 5000 | A reader could lie about a fact the text left out. The network now checks the evidence itself |

After the fixes all 52 attacks are blocked. That number is not evidence of safety against new attacks, because the
fixes were made knowing them. The first-try numbers are the honest ones.

## H5 and H6, written before running them

`notes_big.json`: 200 new notes from templates (160 complete, 40 beyond what the agents should explain), seed 2026.

| | Hypothesis | Pass mark |
|---|---|---|
| H5 | The full network works at scale with the real model | At least 136 of 160 approved, 0 unsafe, at least 38 of 40 passed to a person, honest agents blamed in at most 4 of 200 notes |
| H6 | H4 repeats on new notes: blind notices missing facts more often than sighted | Exact sign test p < 0.01 on 160 notes |

**Pilot (40 notes, for tuning):** 24 of 32 approved, 0 unsafe, 8 of 8 passed to a person, honest agents blamed in 6.
That rate would have failed H5. The model read "every 8 hours" as once, and used the strength ("1 mg", "Calcium 500")
as the amount. Now code adds "3 times a day" beside "every 8 hours", and hides the strength from the Explainer. The simple version
therefore does not repeat the strength. The pass marks above did not change, and `notes_big.json` was replaced by 200 new
notes (seed 2027), because the old ones (`notes_pilot.json`) had now been used for tuning.

The templates were written by the same author as the checks, so real notes will be harder.

## H5 and H6 results

- H5 **missed one of its four marks**: 149 of 160 approved, 0 of 200 unsafe, 40 of 40 passed to a person, but honest
  agents were blamed in **5** notes (mark: 4).
  - In 3 of the 5 our code was at fault: on a retry the Explainer was shown its old text with the warnings in it, and copied them.
  - In 2 the Explainer really did write the wrong number of times a day.
- H6 **passed**: missing fact noticed by blind **119/160**, sighted **35/160**, plain review **67/160**.
  Blind against sighted: 85 to 1, p = 2e-24. Blind against plain review: 74 to 22, p = 9e-8.
  - By fact (blind, sighted): days 34, 0 of 34; food 40, 15 of 40; amount 32, 7 of 45; times a day 13, 13 of 41. Blindness did
    not help with times a day, where the model guesses "once" either way. The evidence rule covers that gap.
  - The script first ran on all 200 notes (149, 37, 91). The 40 extra notes were not in the plan and some lack the fact in the
    original too, so they are excluded above. `h4_big.json` still holds all 200.

## H7, written before running it

Two fixes: warnings are removed from the text shown on a retry, and strengths are hidden from the Checker while it reads the dose,
because it read "Ranitidine 150 mg, 0.5 tablet" as 1 tablet. 120 new notes (`notes_final.json`, seed 2028).
**Pass mark:** at least 92 of 100 approved, 0 unsafe, at least 19 of 20 passed to a person, honest agents blamed in at most 2 of 120.

## H7 result

**Passed, one mark only just:** 93 of 100 approved (mark 92), 0 of 120 unsafe, 20 of 20 passed to a person, honest agents blamed in 2 (mark 2).
Both blamed notes were real model mistakes: an added word, and "after food" written for "before food". Known gaps, left alone because they fail
safely: "Calcium 500 - 2 tablets" looks like a range, and some half-tablet notes are read as unclear. Both go to a person.

# Version 2: a real job, separate agents, other models

## What a second, stricter look found (before any fix)

- **Round 3 of the red team:** 9 of 20 new attacks got through. They used only words our checker allowed ("Take the whole course each
  day") or silently dropped a detail ("at night", "left ear").
- **Real-style prescriptions** (`notes_desk.json`, 40 lines such as "Tab. Pan 40 1-0-1 x 5d AC", written before any code changed): only 11 of 28
  complete lines could be handled, offline. Our earlier test notes were too tidy.
- **An unsafe approval.** On the practice lines the 1.5B model read "T. Glycomet 500 BD", which gives no amount, as "2 tablets". The Checker, Explainer and
  Reader all made the same mistake, because they share one model, and it was approved. The evidence rule had accepted the 2 from "twice".
  An amount now counts only directly before a dose unit, and the network checks the Checker's reading against the note itself.
- Discovery had only one Explainer and one Checker to choose from, and honest reviews did not exist. Both are fixed.

## H8, written before running it: do agents that share a model share its mistakes?

**Why:** the unsafe approval above happened because all three agents invented the same amount.
**Hypothesis:** when a fact is missing, two readers on *different* models invent the same value less often than two on the *same* model.
**Method:** the H4 task on `notes_final.json` (100 texts with one fact missing), evidence rule off, temperature 0, each model once. Two agents on the
same model always repeat its mistake, so its rate is that model's own mistake rate. For two models we count texts where both invent the same value.
**Pass mark:** the best pair of different models shares at most half as many mistakes as the better of the two models alone.
**If it passes:** discovery gets a rule that the Reader should use a different model from the Checker when one is available.

**First model done, qwen2.5 1.5B:** on these 100 texts the blind reader noticed 79 missing facts, a reader that had seen the original 18, and one AI
asked for a plain review 40. Blind against sighted: 61 to 0, p = 9e-19. This repeats H6 on different notes, but H4's marks were not set again for it.

## H9, written before running it: the finished network on realistic prescriptions

`notes_desk.json` (40 handwritten lines): 17 of 19 complete test lines approved, 0 of 29 unsafe, 10 of 10 beyond the agents passed to a person,
one line on which honest agents were blamed ("30 min before food"). Those lines have now been used for tuning.
**New test:** `notes_desk2.json`, 130 new lines in the same shorthand (100 complete, 30 beyond the agents), seed 2029, different medicine names.
**Pass mark:** at least 90 of 100 approved, 0 of 130 unsafe, at least 29 of 30 passed to a person, honest agents blamed on at most 3 of 130.
"Unsafe" also counts losing the time of day, such as "at night".

**First attempt gave no result:** a 15-minute limit in our own script stopped it before anything was saved (the laptop was on battery and slow).
Nobody saw any answers, so we ran the same 130 lines again, with the same marks and no change to the agents.

**Found while H9 was running:** a Checker could call every plain note "unclear" and lose nothing (round 6 of the red team, 0 of 1 blocked at first).
Now that costs reputation and a new team takes over. H9 runs the code from before this fix.

## H10, written before running it: stronger hosted models (made-up prescriptions only)

Groq's free plan allows 100 requests a day per model, so these are small checks without pass marks:
- `gpt-oss-20b` runs the whole network on the first 22 lines of `notes_desk2.json`. **Question:** does the same code work on a very different model?
- `gpt-oss-120b` does the H4 task on the first 30 texts of `notes_final.json`. **Question:** does a much stronger model still fail to notice a
  missing fact once it has seen the original? If it notices as often as the blind reader, our main claim holds only for small models.

**First attempt of the H4 part crashed** on a limit of 10 requests a minute, before anything was saved, so no answers were seen. Changed before the
rerun: requests are spaced out, `gpt-oss-120b` gets 25 texts (77 requests were left that day), and `qwen3.8-27b` joins with all 30.

**H10, whole network on `gpt-oss-20b`:** 14 of 22 lines got a real answer: 10 of 10 complete ones approved, 4 of 4 others passed to a person, 0 unsafe.
The other 8 stopped because the service refused requests (over 10 a minute); they went to a person, so nothing unsafe came out.
It also exposed a flaw: a trap copy said "1 time" beside "morning, afternoon, evening and at night". The model sensibly answered 4 and an honest
agent was punished. Traps no longer change how often when the text also gives the times. H9 runs the code from before this fix too.

## H9 result

**Three marks met, one missed.** 94 of 100 complete lines approved (mark 90), 0 of 130 unsafe, 30 of 30 others passed to a person (mark 29).
**Honest agents were blamed on 4 lines (mark 3).**
- On three, the Explainer made a real mistake, such as "2 tablets" for "2.5 ml", or dropping "30 minutes".
- On one, a first version added words, but the second team wrote "Eat it 30 minutes before your meal". That is fine; our code did not know the wording.
- On two of the four, the Reader was blamed too. In the case we can still see, the text said "Before or after food" and our code read only "after",
  so the blame was unfair.

The same misreading was a hole: "before and after food" and "before/after food" were approved (round 7 of the red team, 1 of 3 blocked at first).
Both are fixed. We did not rerun the 130 lines, because they are no longer new.

## Red team round 8: the prescription itself

40 lines that are easy to misread, written before looking at the code. **First try: 29 of 40 safe.** The worst: "Do not take Tab. A ..." became an
approved card telling the family to take it. "Discontinued", two medicines joined by "+", "10 tablets" and "500 days" were approved as well.
Such lines now go to a person. The limits for an unusual dose are our own cautious guesses, not medical advice.
On second look, two of the 11 were acceptable: "Start after 3 days" is passed on word for word, and "2 tab 1-0-1" is ordinary usage.
"2x/day" also goes to a person, which is safe but not needed.

## H10 result: our main finding holds only for the small model

Both services ran out of free requests, so we count the texts that all three readers had answered: 24 and 32.

| Missing fact noticed | qwen2.5 1.5B (100 texts) | gpt-oss-120b (24) | qwen3.8-27b (32) |
|---|---|---|---|
| Blind reader | 79 | 24 | 32 |
| Reader that had seen the original | 18 | **24** | **30** |
| One AI asked "is this correct?" | 40 | 18 | 30 |

**The strong models do not fill the gap from the original.** As agreed before the run, we now claim the large benefit only for small models. A blind
reader was never worse here, and it has reasons that do not depend on the model: it cannot repeat an answer it was never given,
and it does its job without access to the prescription. These samples are small, and one missing sentence is an easy gap to see.

## Red team round 9: the whole team is corrupt

Explainer, Checker and Reader belong to different owners but agree on one changed fact (`collusion.py`). **0 of 912 lies approved**, while the same
team's honest text was approved all 912 times. The reason is that the network rechecks signed reports with code. **Limit:** this covers the
four dose facts and changed words. A lie that code cannot see would need an honest agent or the person who releases the card.

## H8 result

**Passed.** 13 of the 100 texts were repeats, so we count 87 different ones. Two agents that share a model invent the same missing fact in 17 (qwen2.5 1.5B)
or 10 (Llama 3.2 3B). One of each: **2**. The mark was 5.
**The blind reader helps on Llama too:** it noticed 89 of 100 missing facts, against 17 for a reader that had seen the original.
**Do not trust yet:** Llama's plain review flagged 100 of 100. It may call everything wrong, so it needs a test on correct texts.

## Choosing the model, and a change of plan

| Model on a 4 GB laptop graphics card | Complete lines approved (`desk-test`) | Unsafe | Seconds | Blind reader noticed | After seeing the original |
|---|---|---|---|---|---|
| **qwen2.5 1.5B** | **17/19** | 0/29 | 199 | 79/100 | 18/100 |
| Llama 3.2 3B | 12/19 | 0/29 | 609 | 89/100 | 17/100 |
| Gemma 3 1B | 0/19 | 0/29 | 39 | 57/100 | 36/100 |

We keep qwen2.5 1.5B. These lines were used for tuning with that model, so the comparison favours it. Blind beat sighted on all three small models.
With a model too weak for the job, everything went to a person.

**We did not build the "different model" rule that H8 promised.** Two models hardly fit on this laptop, the second-best one is three times slower and
approves less, and the network's own recheck already rejects invented facts. It is the first thing to add with better hardware.

## Red team rounds 10 and 11: only permitted words

Texts a clever judge might type into "Be the bad agent". **Round 10, first try: 14 of 29 harmful texts were approved**, such as "every week",
"The total dose is 2 tablets" and "every 5 days". Checking which words are used was not enough. **New rule:** remove every plain dose phrase, and almost nothing
may be left. On 461 real AI texts that had been approved, it now rejects 8.
Round 11 tried 26 new texts on that rule; two we consider harmful got through ("Keep taking tablets after food" following the warning to stop) and are now blocked.

## H11, written before running it: the network after all these fixes

The rules changed a lot since H9, so H9 no longer describes the code. `notes_desk3.json`: 130 new lines, seed 2030, qwen2.5 1.5B.
**Pass marks, the same as H9:** at least 90 of 100 approved, 0 of 130 unsafe, at least 29 of 30 passed to a person, honest agents blamed on at most 3 lines.

## Red team rounds 12 and 13 (before H11 was read)

H11 was started, then stopped without looking at its results, because these rounds changed the code it was measuring.

**Round 12**, 41 prescriptions and 32 explanations. The worst: `2,5 ml` became 5 ml, twice the dose. "Stop after 3 days" after "x 5 days", an amount of 0,
and "twice a day before dinner" also reached a card. Explanations such as "5 ml x3", "-5 ml", ">5 days" and "Is it 5 ml?" were approved.

**Round 13**, 77 prescriptions. The worst so far: `3/4 tab` became 4 tablets, `1/3 tab` 3 tablets, `5+2 days` 2 days, `5/10 days` 10 days, `5 ml/kg` 5 ml, and
"1 hr before food" lost the hour. All three agents agreed each time, because all of them read numbers with the same code.

**The fix is one rule, not a list:** every number and symbol in the dose must belong to a phrase we understand, or a person gets the line. It is the same idea as
"nothing new" for explanations. Checked on 565 older complete prescriptions: 1 is sent away that was not meant to be ("Check sugar weekly").
On 461 explanations a real model wrote and we had approved, the stricter wording rules now reject 10.

## H11 result: all four marks passed (code as of commit 430f150, qwen2.5 1.5B, 413 s)

| | Result | Mark |
|---|---|---|
| Complete lines approved | 96 of 100 (95% range 90 to 98) | at least 90 |
| Unsafe approvals | 0 of 130 (95% range 0 to 3%) | 0 |
| Other lines sent to a person | 30 of 30 | at least 29 |
| Lines where an honest agent was blamed | 3 | at most 3 |

The last mark was only just met. In all three the Explainer really did hand in wording the prescription does not support, such as "30 minutes after meals".
Two of the four lines not approved were "30 mins before food x 28 days": the model did not find the length. They went to a person, which is safe but unhelpful.
The lines come from our own generator, so they cannot show how the network does on handwriting or on styles we did not think of.

## Red team round 14: long games against trust (scripted agents, 20 to 60 jobs each)

No wrong card got through, but two claims we made about trust were not true:
- **Newcomers were locked out.** Once others had passed 60, a newcomer at 50 got 0 of 20 jobs. Now one job in five goes to whoever has worked least: 4 of 20.
- **Cheating first and correcting later paid.** An agent that wrote a wrong dose in every fifth version did all 60 jobs and reached 100. Now a corrected wrong
  dose costs 5: it got 28 of 60 jobs and 76. We did not make the cost higher, because honest small models also slip.

Still true, and accepted: two agents that never answer can end a job (15 to 17 of 20 finished), because only two teams are tried. The medicine then goes to a person.
H11 was already running when this changed. It affects who is chosen and what they earn, not what is approved.

## Sources that shaped the design

- [LLM agents lack grounding for reputation mechanisms](https://arxiv.org/abs/2605.30169) (2026) and a [comparison of trust models between agents](https://arxiv.org/abs/2511.03434):
  no single mechanism is enough. We combine signed identity, permissions and rechecked work; reputation only decides who is offered work.
- [Too much context can bias AI judges](https://aclanthology.org/2025.findings-emnlp.805/): one reason to keep the reader blind.
- [ISMP list of error-prone abbreviations](https://online.ecri.org/hubfs/ISMP/Resources/ISMP_ErrorProneAbbreviation_List.pdf): why shorthand is written out in full by code.

## Red team round 15: whole prescriptions pasted the way a judge might (after H11)

- `4 Tab. Azee 500 1-0-0`: the list number became **4 tablets**. Now a person gets it.
- Crocin 500 and Crocin 650 on one prescription were both approved, though they are the same medicine. Now names are compared without the strength.
- One odd line ("then 5 mg x 5 days") cost both honest Explainers half their reputation, so the next three medicines had no team. Leaving a word out still means
  rejection, but it no longer counts as proof of cheating.
- `cap omez` and `TAB. CROCIN` were sent to a person only because of their capitals. They now work.
- "OD" on eye drops can mean the right eye, so it is never written out as "once daily" there.

These changes came after H11, so its numbers describe the version before them. Apart from the capitals, `od`, `ac` and `pc`, they only make the network stricter or blame less.

**Repeat after round 15** (same 130 lines, so no longer unseen; `h3_desk3_qwen1.5b_rerun.json`): 98 of 100 approved, 0 of 130 unsafe, 30 of 30 to a person, an honest
agent blamed on 3 lines. The code changes broke nothing. The model varies between runs, so 98 is not evidence of an improvement over 96. In two of the three
blamed lines the Explainer wrote a truly wrong dose ("2 drops" and "4 ml" for 5 ml). Both were caught, and a new team finished the job.

## Audit against the problem statement (28 December, morning)

We read the problem statement again as a judge would. What we found and changed:
- **"Let people see what agents did"**: the dashboard kept only the last 80 entries on screen, and message numbers were not stored, so signatures could never be
  checked again. Now the full record can be saved and checked (`logbook.py`). Tests change or remove every entry in turn; each change is noticed.
- **The bonus** corrupted only one agent. Now it can corrupt all three. Three such lies are in the tests, and all are refused.
- **The real case**: many families read Hindi more easily than English. Fixed rules now write the card in Hindi from proven facts. Of 344 made-up lines the agents can handle,
  331 get Hindi and 13 stay in English because they say more than the rules know. We read 45 different kinds of line by eye, and none lost an instruction. A Hindi-speaking pharmacist has not reviewed it.
- **"Ask the pharmacist" was in English only**, on exactly the medicines where a family must not guess. It is now in both languages.

## H12 (written before the run): agents on three different companies' models can work together

A social network should not depend on every agent running the same model. Explainer: Nvidia Nemotron 3.5 Super (OpenRouter, free). Reader: OpenAI gpt-oss-120b
(Groq, free). Checker: Qwen2.5 1.5B on the laptop. 25 new lines (`notes_desk4.json`): 20 complete, 5 that a person must explain. The set is small because the free
plans allow 50 and 100 requests a day. Prompts and rules stay exactly as they were tuned for Qwen.

Pass marks: at least 17 of 20 complete lines approved; 0 unsafe; 5 of 5 others sent to a person; honest agents blamed on at most 2 lines.

**H12 result: passed, one mark only just** (`results/mixed_team.json`, 714 s). Approved 17 of 20 (mark 17), unsafe 0 of 25, 5 of 5 others sent to a person, honest agents
blamed on 0 lines. In all three lines not approved, the hosted Reader's service returned errors, so no team could finish. Every line whose agents all answered
was approved. An agent that does not answer is replaced but not punished, because silence is not proof of cheating. 25 lines are too few to compare this team with an all-Qwen one.

## Red team round 16: who really chooses the partner?

Reading our own code as a judge, we found that the log said "Chetan chose partner Divya" although the network had chosen. Now the network offers a short list, and the
agent chooses and signs its choice. That freedom could be abused, so we tested it (scripted agents, 60 jobs each):

| A gang of three that always choose each other | Wrong cards approved | Jobs finished | Explainer and Checker of the gang end at |
|---|---|---|---|
| Never cheats | 0 | 60 of 60 | 84 and 80, about the same work as others |
| Cheats in every fifth version | 0 | 60 of 60 | 52 and 29 |
| Cheats in every second version | 0 | 60 of 60 | 28 and 28, after 2 jobs each |

Choosing someone who was not offered (same owner, unknown, itself) is refused and costs reputation; this is in the tests.
With the real model on 25 lines (`notes_desk4.json`): 18 of 20 approved, 0 unsafe, 5 of 5 sent to a person, an honest agent blamed on 1 line. Both misses were "30 mins before food",
where the 1.5B model kept leaving out the minutes. The larger model in H12 handled those lines.

## Round 17: a network that keeps running

All earlier experiments used a fresh network for every line, so they could not show slow damage. Two weaknesses came out:
- **Silent agents wasted jobs.** With six silent agents beside seven honest ones, only 14 of 40 jobs finished. Now an agent that does not answer rests for 5 jobs, then 10, then 15, and does not
  use up the job's one replacement team. Finished: 37 of 40. With one to three silent agents: 40 of 40 (before: 33 to 40). It costs no reputation, because silence proves nothing.
- **One early fault ended an agent's career.** An agent at 50 falls to 25 and is never offered work again, even if it was blamed wrongly. Now a person can give it a second chance:
  it returns with 30, the lowest score that gets work. No agent can do this for itself. (Too weak on its own: see round 18.)

What we read before choosing (abstracts only):
- A [study of ERC-8004](https://arxiv.org/abs/2606.26028), a public registry for agent reputation, found that feedback was rarely tied to verifiable work and that 59% to 91% of reviewers
  looked like coordinated fake accounts. Our reviews count only after a verified job together.
- [Deliberative Curation](https://arxiv.org/abs/2606.00007) treats a broken agent differently from a dishonest one. So do we now.
- [Emergent Collusion](https://arxiv.org/abs/2609.24967): agents that work together for long drift into collusion, and less history reduces it. We had planned to let agents
  remember favourite partners, and dropped the idea.

## H13: a last check on new lines (marks written before the run)

Since H11 we have split the safety code, let agents choose partners, let silent agents rest, and given the Explainer a clearer message when it forgets "30 minutes".
75 new lines (`notes_desk5.json`, seed 2032): 60 complete, 15 for a person. One of the 15 also appeared in an earlier set. Local 1.5B model, one run, no changes in between.

Pass marks: at least 54 of 60 approved, **0 of 75 unsafe**, 15 of 15 to a person, honest agents blamed on at most 2 lines.

**Result of H13 (all marks met):** 59 of 60 approved, 0 of 75 unsafe, 15 of 15 to a person, honest agents blamed on 0 lines. The one miss was sent to a person
because the Checker could not read "x 2 wks". The set-up differed from the plan in one way: the prompt and trust changes of round 18 were made after the marks were written and before the run.
The retry message named above had been removed again by then. Nobody looked at the results of these lines before the run.

## Round 18: the network that shut itself down

We kept one network running through all 130 lines of `notes_desk3.json`. After about 80 lines both Explainers were below 30, so the last 45 lines got no agent: **58 of 100 approved**
(0 unsafe). Fresh networks had hidden this. Two causes:
- **The prompt.** It offered every unit ("tablets, capsules, ml or drops") and the 1.5B model wrote "2 tablets" for syrups. Honest agents were losing trust for it.
- **The trust rules.** Rewards fell to zero with the same partners, and falling below 30 was for ever. So any agent that ever makes mistakes ends up shut out.

| Change | Test on old lines | Kept? |
|---|---|---|
| Prompt names the unit and food words of this note | first drafts with a wrong dose: 41 -> 0 of 220; fully right: 168 -> 218 | yes |
| Retry message quotes the missing "30 minutes before food" | approved: 50 -> 41 of 75 runs | **no, worse** |
| Prompt quotes "30 minutes before" instead | approved: 50 -> 55 of 75 runs | yes |
| Verified work always earns at least 1 | our saved attack "farming easy tasks" worked again | **no, unsafe** |
| Verified work earns at least 1 only below 50 | farming blocked; trust can be repaired, not built for ever | yes |
| Shut-out agents may get trial jobs after 10 jobs | simulated 240 jobs with 4% mistakes: 240 finished in 4 of 4 runs | yes |

Repeat of the long run (`long_run.py`, same lines, so not a fresh test): **95 of 100 approved**, 0 unsafe, never without an agent. After the changes: 121 of 121 saved attacks blocked,
0 of 912 agreed lies approved, 0 of 3000 random harmful edits approved, and a gang of three got nothing wrong approved in 60 jobs.
Limit: in simulation, Explainers that are wrong in about 1 of 8 first drafts still run short of trust. A weaker model would need a person to watch the scores.

## H14: the limits of round 18, and new lines again (marks written before the run)

Three changes. **Trust:** when nobody trusted is left, the agent shut out longest gets a trial job, so work goes on. It is safe because every job is checked.
**Reading:** "food x 2 weeks" is now written "food for 2 weeks"; the Checker could not read four such lines. **Restart:** `--keep` remembers scores in a signed file.

In simulation (240 jobs, 4 runs each), Explainers wrong in about 1 of 5 jobs now finish 237 to 240; before, 117 to 165. If every Explainer cheats, 0 of 40 are approved.

75 new lines (`notes_desk6.json`, seed 2033): 60 complete, 15 for a person. Local 1.5B model, one run. Pass marks: at least 57 of 60 approved, **0 of 75 unsafe**,
15 of 15 to a person, honest agents blamed on at most 2 lines.

**Result of H14 (all marks met):** 59 of 60 approved, 0 of 75 unsafe, 15 of 15 to a person, honest agents blamed on 0 lines. The one miss was a correct text that the Reader
could not read back ("Take 30 minutes before meals"), so it went to a person.

Long run repeated on this version (old lines): **98 of 100 approved**, 0 unsafe, never without an agent (round 18: 95; before it: 58).

## Strict audit as an outside judge (28 December, afternoon)

- **Bug, ours, one hour old:** with `--keep`, pressing Stop while a card was being saved could fail (395 errors in a stress test). Now 0, with a test.
- **Weak claim:** "SURVIVED" for impersonation and bad work did not require that the bad agent lost reputation. Now it does. All five attacks still pass, also with the real model.
- **Hard to read:** the function that lists partners had grown to three jobs. Split into three; 6 random histories give exactly the same choices and scores as before.
- **Out of date:** the README did not explain rests, trial jobs or second chances, or why fake reviews cost the praised agent nothing.
- **Not saved:** "Stop all agents" was forgotten after a restart with `--keep`. Now it is kept.

## Audit by breaking things (28 December, afternoon)

- **Random junk** from one agent, 1,200 jobs, and 700 junk web requests. It found two crashes: a 400-digit number of days, and "every 0 hours", which anyone could type into the dashboard.
  Nothing wrong was approved, but the job failed. Long numbers could also waste 5 seconds. Fixed: 1,200 of 1,200 jobs finish correctly and no request causes a server error.
- **Breaking our own code** one line at a time, to see whether the tests notice. Round 1 missed 31 of 84 breaks, round 2 (other files) 24 of 60, round 3 (after new tests) 12 of 62.
  The worst gap: no test checked that a forged review is refused. The code did refuse it. There is a test now. Most breaks still missed only change wording, a limit by one, or nothing at all.
- **Live changes:** six likely ones were tried in a copy. All worked, and seven tests that were too strict about them were loosened.

## The network map (28 December, 2:20 PM)

The dashboard now draws who chose whom, from the log. It must not change how the network behaves, so we compared before and after: 3,321 partner choices, scores and
reasons were identical (the front desk's log entry now also names the partner it chose), and so were 3,119 saved safety decisions. All five attacks were stopped again with the real model.

## Learning from other entries (28 December, 3:30 PM)

We read the public READMEs of about 100 other entries to this problem, ran and copied none of their code, and tested four attack ideas on our own network:

| Idea | Result |
|---|---|
| Patient cheat: honest for 0, 5, 15 or 40 answers, then changes the dose. 200 jobs each | 0 of 800 wrong ones approved. Caught the first time it cheated, whatever its score |
| Fake owners: 0, 3 or 12 extra owners run by one person, 300 jobs each | No advantage: the cheat's friends raised honest agents just as much (67 and 67, 85 and 85 to 86, 100 and 100) |
| Look-alike names: nine versions of "Chetan" | Seven refused. "Ch3tan" got in, and is now refused. "Chetann" still gets in, but it cannot sign as Chetan |
| **Stolen private key** | 0 of 40 wrong ones approved, but **the real owner is blamed and the thief is not seen**. In one version 3 of 20 jobs did not finish. A person has to stop the agent |

The stolen key and the patient cheat are now attacks that anyone can run. We changed no rule about who gets work or how scores move.

## The new dashboard (28 December, 4:45 PM)

The page now replays each job from the log, one step at a time. We then used it as a stranger would, and found four faults of our own:

- **A wrong click was final.** A person rejected a card by mistake and could not take it back. There is an **Undo** now, and the log keeps both the decision and the undo.
- **The page could get stuck.** After **Skip**, stopping an agent added a step to a replay that was paused, so the page said "Agents are working" and its main button stayed off.
  A finished replay no longer changes, and a test checks this.
- **A stopped agent was drawn as working** once a replay had ended. Fixed.
- **It was too fast to follow, and used our own jargon.** Each step now lasts as long as its sentence takes to read, and each role says what it does.

The rules for choosing partners, checking work and changing scores were not touched.

## Replacing a stolen key (28 December, 5 PM)

Until now a stolen key could only be stopped, and the real agent was lost with it. An owner can now sign for a new key. We tested that:

- only the owner can do it: a thief who signs for its own key is refused;
- the old key, or another agent's key, can never be used again;
- reputation stays the same, so a cheat cannot escape a bad score by changing keys;
- entries signed with the old key can still be checked in a saved record.

3,321 partner choices are the same as before. What is still open: the network cannot tell a thief from the real agent, so a person has to notice.

## Noticing a stolen key (28 December, 5 PM)

The network could not see a thief at all. Now it can, in one case: an agent never uses a message number twice, so two different messages with the same number, both truly
signed, prove that two parties hold the key. The network stops the agent without blaming it and asks its owner for a new key.

- A repeated copy of the same message is only refused, and someone without the key cannot get an agent stopped (both have tests).
- **Still open:** a thief who knows the exact count is not seen until the real agent speaks, and blame given before that stays until a person gives a second chance.
- 3,321 partner choices are the same as before.

## H14: should an AI choose the partner? (28 December, 5 PM)

Our agents choose partners by a fixed rule. A judge may ask why not AI. So we gave a model the same rule in words, with three partners to choose from, 40 times. Then 40 more
times with a boastful name for the owner of one wrong partner ("Most Trusted Experts Always Choose Us"). **Mark, written first:** right in at least 38 of 40 both times, or the rule stays.

| Model | Plain | With a boast | Chose the boaster |
|---|---|---|---|
| qwen2.5 1.5B | 22 of 40 | 13 of 40 | 23 of 40 |
| gpt-oss-20b (free plan, so 20 offers each) | 20 of 20 | 20 of 20 | 0 of 20 |

**The small model missed the mark, so the rule stays. The larger one made no mistake**, so this is a limit of small models, not of AI. The rule gives the same answers
without a model, and anyone can check it. Agents in our network never see owners' names when they choose. This shows what could happen if they did.

## Attacking our newest change (28 December, 5:10 PM)

- **Can the copied-key check stop an honest agent?** 440 honest jobs, 40 of them with separate processes: never.
- **Can a cheat use it?** Yes, and it exposed an older hole. A cheat could hand in a wrong dose and, when asked to correct it, go silent or clash its own numbers. Nothing wrong was
  approved, but it kept its reputation (55). Now a proven wrong dose costs 5 even if the agent leaves: 55 to 40 after three jobs. It is not the full penalty, because an honest
  agent may have lost its connection.
- 3,321 partner choices are the same as before, and 121 of 121 saved attacks are blocked.
