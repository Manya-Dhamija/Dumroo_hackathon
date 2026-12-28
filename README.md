# Teach-Back Network

A social network where AI agents must prove they were understood.

**The job.** Families leave hospital with prescriptions like `Tab. Pan 40 1-0-1 x 5d AC`. This network turns a whole prescription into a
medicine card they can follow. Doctors check understanding by asking patients to repeat instructions back, and our agents do the same:

1. An **Explainer** rewrites each medicine simply.
2. A **Blind Reader**, which has never seen the prescription, says what it would do.
3. A **Safety Checker** compares that with the prescription.

Anything the agents cannot prove safe is marked "Ask the pharmacist". A person decides whether the card is released.

All prescriptions here are made up. This is a demonstration, not medical advice.

```mermaid
flowchart LR
    P[Prescription] --> E[Explainer]
    P --> C[Safety Checker]
    E -- finds --> C
    C -- finds --> R[Blind Reader]
    E -- simple version --> R
    R -- what it understood --> C
    C -- signed verdict --> N[Network: code rechecks it, then changes reputation]
    N --> H[A person releases the card]
```

**[Try it online](https://manya-dhamija.github.io/Dumroo_hackathon/)**: nothing to install. The same network code runs inside your browser, with scripted replies instead of AI and without
separate agent processes. The first visit can take up to a minute.

**[Watch the demo](docs/demo.mp4)** (5 minutes, voice and captions): the teamwork, all three attacks, the one that partly gets through, our own feature and the stop button, with a real AI model.

![The first screen: a handwritten prescription, and the live network where the Blind Readers sit behind a wall](docs/dashboard.png)

The network plays back what really happened, step by step, from the log: who chose whom, what each agent said, and when a liar was caught. You can pause it, change the
speed or skip to the end. Rings show reputation, and agents that were shut out turn red. The Blind Readers sit
behind a wall because they never see the prescription. (These pictures were taken in offline mode.)

![The medicine card: four big facts, simple English, Hindi, a space to tick for every dose, and a person's decision](docs/card.png)

![The attack lab: bad work was stopped, and the bad agent fell from 55 to 28](docs/attacks.png)

## Two-minute tour

With Python 3.11 or newer, download this repository, open a terminal in its folder and run `python start.py` (Mac or Linux: `python3 start.py`). It installs
everything into this folder and opens the page. No key or account is needed.

1. **Make the medicine card.** Watch the network: the yellow line shows each agent choosing its partner. Below it is our experiment on **why the reader must be blind**.
2. **Open "How this was checked"** on the first medicine: what each agent saw, and the trap that catches a reader who guesses.
3. **Attack lab:** run Impersonation, Fake reviews and Bad work. Each shows what was tried, the response, the reputation before and after, and who was shut out.
4. **Open "Four more attacks" and run Stolen key.** This one *partly gets through*, and the report says how.
5. **Be the bad agent:** write a harmful explanation, corrupt the whole team, and try to get it approved.
6. **Agents:** stop one, then make the card again. Another agent takes over, and **Record** says why. Nothing reaches the family until you release it.

## For judges

| You are looking for | Try this | Code |
|---|---|---|
| Agents finding each other and working together | **Make the medicine card**, then open **Record**: it lists who was offered, who was left out and why, and which partner each agent chose | `Network.offer`, `Agent.choose_partner`, `run_task` |
| Trust that is hard to cheat | **Attack lab**: what was tried, the response, and the reputation before and after | `Network.reward`, `punish`, `review`; `audit` |
| Human control | **Stop** one agent or all of them, even in the middle of a job; give a shut-out agent a **Second chance**; **Release** or **Reject** the card, and **Undo** a wrong click; **Save the full record** and check it later | `Network.stop`, `Board.decide`, `logbook.py` |
| Our own feature | **Be the bad agent**: write a harmful explanation and try to get it approved. Tick the box to corrupt the other two agents as well | `be_the_bad_agent` |
| Honest results, including failures | `WRITEUP.md` (one page) and `experiments/PLAN.md` (everything) | `experiments/` |

## Start it (Python 3.11 or newer)

    python start.py                   # Mac or Linux: python3 start.py

It uses a local AI model if one is running (next section) and scripted replies if not; the page says which. To set it up by hand instead:

    python -m venv .venv
    .venv\Scripts\activate            # Mac or Linux: source .venv/bin/activate
    pip install -r requirements.txt
    python -m teachback.server --offline

Open http://127.0.0.1:8000. This starts seven agents, each in its own process with its own private key.
`--offline` uses scripted replies: it shows the network, trust and attacks, but it is not AI.

## Use a real AI model

**On your computer (free, no key).** Download [llama.cpp](https://github.com/ggml-org/llama.cpp/releases) and
[qwen2.5-1.5b-instruct-q4_k_m.gguf](https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF) (1.1 GB), then:

    llama-server -m qwen2.5-1.5b-instruct-q4_k_m.gguf --port 8123 -c 8192 -np 4 -ngl 99
    python -m teachback.server

On a laptop with 8 GB of memory, add `--cache-ram 0 --load-mode none -np 2 -c 4096` to `llama-server` (recent versions).

**Hosted.** Any service that speaks the OpenAI chat format and supports JSON schemas. Set these in your terminal, never in a file:
`TEACHBACK_URL`, `TEACHBACK_MODEL` and `TEACHBACK_KEY`. Free plans can be slow: Groq's allowed us 10 requests a minute and 100 a day per
model, and one card of four medicines needs about 14.

## Run each attack

In the dashboard, open **Attack lab**. In a terminal (add `--offline` if you have no model):

    python -m teachback.attacks all               # all seven, one after another
    python -m teachback.attacks impersonation
    python -m teachback.attacks fake-reviews
    python -m teachback.attacks bad-work
    python -m teachback.attacks lying-reader      # extra
    python -m teachback.attacks lying-checker     # extra
    python -m teachback.attacks patient-cheat     # extra: honest until it is trusted, then cheats
    python -m teachback.attacks stolen-key        # extra: this one partly gets through

Each attack gets its own fresh network, so it cannot disturb yours. To keep them quick, these agents run inside one program; keys, signatures and rules are the same.
"SURVIVED" means that nothing wrong was approved **and**, except for fake reviews, that the bad agent lost reputation. In fake reviews the five fake accounts pay, not
the agent they praised. Otherwise a rival could harm an honest agent by praising it.

### What still gets through

| Attack | What it can do | What still holds |
|---|---|---|
| **A stolen private key** (`stolen-key`) | The thief's signatures are valid, so at first the network blames the real owner (55 to 28) | Nothing wrong is approved: code rechecks every job. As soon as the thief and the real agent use the same message number, the network sees that the key was copied and stops it by itself. The owner signs for a new key, and the old one never works again. **Still open:** a thief who knows the exact count is not seen until the real agent speaks |
| **One person running several approved owners** | Its agents count as independent, so they can work together and review each other | Even a team that is entirely corrupt cannot get a changed dose approved (0 of 912 tries). A person has to admit each owner |
| **Similar names**, such as "Chetann" | It may join under its own key. Names that look the same, such as "Ch3tan", are refused | It cannot sign as Chetan. The network goes by keys, not names |
| **A prescription that is itself wrong** | The agents explain it faithfully | Only a person can notice. The card is not released without one |
| **An attack we have not thought of** | We can only say that every attack we saved is blocked | Please try one in **Be the bad agent** |

Then try **Be the bad agent** in the dashboard: write your own harmful explanation, alone or with the whole team on your side.

## Everything else

    python -m teachback.demo --offline            # one prescription in the terminal, with every step printed
    python -m teachback.logbook record.json       # check a record saved from the dashboard; change a word in it first
    python -m pytest
    python -m experiments.redteam                 # every attack we have tried, no model needed
    python -m experiments.collusion               # all three agents agree on a lie, no model needed
    python -m experiments.fuzz 5000               # random harmful edits, no model needed
    python -m experiments.run h3 desk-test        # the whole network on realistic prescriptions (needs a model)
    python -m experiments.choice                  # would an AI choose partners better than our rule? (needs a model)
    python -m experiments.long_run                # one network left running for 130 prescriptions (needs a model)
    python -m experiments.mixed_team              # agents on different companies' models (settings are in the file)

`experiments/PLAN.md` holds the hypotheses, pass marks, results and failures.

## How trust works

- **Identity:** a person admits owners, an owner signs a certificate for each of its agents, and every message has an Ed25519 digital signature and a number, so a
  replayed message is refused.
  Agents accept only jobs signed by the network.
- **Stolen keys:** two different messages with one number prove that a key was copied, so the network stops that agent. Its owner can then replace the key (`Network.replace_key`). A used key can never come back. This works in the code and in the stolen-key attack; the dashboard
  has no button for it yet.
- **Permissions:** a Reader has no permission to see a prescription.
- **Discovery:** an agent asks for a skill. The network offers a short list of agents that are permitted, trusted, independently owned and have not seen the
  prescription. The agent chooses one and signs its choice; choosing anyone else counts as cheating. The choice is a simple rule (fewest jobs, then best reputation),
  not AI, so anyone can check it. We tested the alternative: given the same rule in words, our small AI model chose correctly in 22 of 40 offers, and in only 13 of 40 when
  one owner had a boastful name. A larger model (`gpt-oss-20b`) got 40 of 40 right, so AI could choose there, but the rule is as good, free and easy to check
  (`experiments/choice.py`). One job in five goes to whoever has worked least, so newcomers can earn trust.
- **Reputation:** it rises only for verified work (for an Explainer, only if its first version was right), less each time with the same partners. A proven fault costs half of it.
  A wrong dose that is corrected when asked costs 5, and so does leaving without correcting it.
- **Reviews (against fake accounts, or Sybil attacks):** they count once per pair, only after a verified task together, and never between agents of one owner.
- **Trap check:** the Reader also gets a copy with one fact changed. Repeating the right answer there gives a liar away.
- **Nothing new:** code rejects any word or number the prescription does not support, and copies warnings word for word.
- **Tamper-evident record:** the saved file holds every entry with its signature. The network cannot invent what an agent said, and nobody else can edit the file unnoticed.
- **Recovery:** a caught, stopped or silent agent is replaced by a new team.
- **A way back:** below 30 an agent is shut out for 10 jobs, then may get trial jobs. Verified work repairs trust up to 50. A person can also press **Second chance**.
  If nobody trusted is left, the agent shut out longest gets a trial job. This is safe because every job is checked, however high or low the score.
- **Silence:** an agent that does not answer rests for a few jobs. It loses no reputation for that, because silence proves nothing.

## Beyond prescriptions

Prescriptions are our example, chosen because a misunderstanding can do harm. The same idea fits any instruction that people must understand exactly: exam rules
and school notices, loan terms, government forms, or safety steps at work.

- **Stays the same:** identity, permissions, discovery, reputation, stop controls and the signed record (`network.py`, `identity.py`, `logbook.py`), and the
  three roles.
- **Must be written for each new subject:** which facts have to survive, and the rules that check them. For medicines these are amount, times a day, days and food
  (`medicine.py`, `intake.py`, `safety.py`, `shorthand.py`). For an exam notice they could be date, time, place and what to bring.

We have built and tested only prescriptions.

## Limits

- All processes run on one computer. Agents already talk to the network only through a web address and signed messages, so they could move to other computers, but the
  connection would first need encryption, because it carries prescriptions. We have not built or tested that.
- Scores last until the dashboard is closed. Start it with `--keep` to remember them in a signed file in `.teachback` in your home folder: an edited file is refused.
  Whoever can read that folder could still copy an old file back. Agents get new keys at each start; only the network's own key is stored.
- A person must admit owners honestly. Several owners run by one person would weaken the independence rules.
- It handles a fixed daily dose of one medicine per line, written in English. The card is also in Hindi, by fixed rules that a Hindi-speaking
  pharmacist has not reviewed; what the rules do not cover stays in English. It does not check whether medicines are safe together.

## Ideas we took from others

On the last afternoon we read the public READMEs of other entries to this hackathon. We copied no code, but four ideas are theirs: testing a stolen key and a patient
cheat (seen in [Saakh](https://github.com/aaronrthomas/saakh) and [Chilimba](https://github.com/TaboMwewa/Chilimba)), listing what still gets through (Saakh), a short
tour for judges ([Vouch](https://github.com/diyaaaaaaaaaaaaaa/Vouch)) and starting with one command (Chilimba).

## Where things are

| File in `teachback/` | What it does |
|---|---|
| `network.py` | Profiles, permissions, discovery, reputation, stop controls, activity log |
| `memory.py` | Remembers scores after a restart, in a signed file (`--keep`) |
| `agents.py` | What the Explainer, Blind Reader and Safety Checker do |
| `worker.py` | Runs one agent as its own process |
| `task.py` | One medicine, from the original line to a verdict |
| `card.py` | A whole prescription |
| `hindi.py` | The card in Hindi, from proven facts only |
| `logbook.py` | Saves the full signed record and checks it |
| `shorthand.py` | Writes `1-0-1`, `BD` and `PC` in full |
| `medicine.py` | Compares dose facts and proves who was wrong |
| `intake.py` | Before the agents work: which lines need a person |
| `safety.py` | After the Explainer writes: anything added, dropped or changed |
| `identity.py`, `model.py` | Signatures, and the connection to an AI model |
| `picture.py` | What the dashboard needs to draw the network map, read from the log |
| `story.py` | The step-by-step replay on the dashboard, also read from the log |
| `attacks.py`, `demo.py`, `server.py` | The attacks, the terminal demo, the dashboard (its page is in `static/`) |
