# A.R.I.A. — Autonomous Reasoning & Intelligence Assistant

A.R.I.A. turns middle-of-the-night ideas into executed projects with as little
human effort as possible. She is a pipeline over plain markdown folders
(Obsidian-compatible): an idea is captured, classified, researched and
planned; **you approve the plan**; then she works the project — on her own,
batch after batch — until you tell her to stop, and hands you a report of
every change she made and why.

She runs two ways over the same folders: as a **local app** on your own
hardware and models (chat, voice, a task board, autopilot), and inside
**Claude Code** (slash commands, subagents, a project-manager scaffold).

> *"I have way more project ideas than I have time to do those projects."*
> A.R.I.A. exists so the only thing you do by hand is (1) capture the idea and
> (2) review + approve the plan. Everything else is automated.

---

## The pipeline

```
  capture                triage                 develop
 ┌──────────┐  project  ┌───────────────┐      ┌────────────────────────┐
 │ 00-inbox │ ────────▶ │ 01-processing │ ───▶ │ 02-potential-projects/ │
 └──────────┘           └───────────────┘      │   <slug>/              │
      │                                        │     idea.md            │
      │ not a project                          │     research.md        │
      ▼                                        │     proposed-plan.md   │
 knowledge/                                    │     business-plan.md   │
   notes/          random ideas & reference    │     action-list.md     │
   lists/          grocery items, todos        └────────────────────────┘
   content-ideas/  "funny TikTok" material                │
   someday/        not now, maybe later          ★ HUMAN IN THE LOOP ★
                                                   you read the plan
                                                          │ approve
                                                          ▼
                                               requirements.md (approved)
                                                          │ promote
                                                          ▼
                                              active-projects/<slug>/
                                                docs/        ← idea, research, plan, business plan,
                                                               who does what, requirements
                                                autopilot/   ← her plan, memory, changes, report
                                                STATUS.md, CLAUDE.md, your project's files
```

**The only human touchpoint** is the approval. Nothing gets promoted or
executed without an approved `requirements.md` — and after it, nothing
needs you until you choose to stop her.

Beside the plan she writes the **business groundwork**: a business plan
(every figure sourced, or marked as an estimate with its arithmetic
shown), the list of what a complete proposal still needs, and the
remaining work split in two — **her part**, which joins the requirements
when you approve, and **your part**: what only a person can do, like
talking to customers, choosing a name, registering, paying, signing. She
prepares for those and reminds you of them; she never ticks one. The
questions she asks, and where they come from:
**[docs/PROJECT-GROUNDWORK.md](docs/PROJECT-GROUNDWORK.md)**.

## Quickstart

```bash
git clone https://github.com/coneill823/ARIA && cd ARIA
./install.sh      # desktop app + always-on service + skills, in one shot
```

Then open the app (your application menu, or <http://127.0.0.1:8700>) and
talk to her:

| Say or type | What happens |
|---|---|
| `capture <a rambling idea>` | Saved verbatim; triaged and — if it is a project — researched and planned. |
| `approve <project>` | **Your gate.** The plan becomes the requirements; the project gets its own workspace. |
| `work on <project>` | Autopilot: she takes stock, plans, and works task after task. |
| `status of <project>` · `what are you working on` | Where things stand, in a sentence. |
| `how far along is <project>` · `what's left on <project>` | The road to the goal: milestones reached, what is in hand, what is still ahead. Answered from her records, so it comes back at once even while every model is busy. |
| `what needs me` | Plans awaiting your approval, tasks awaiting your decision, runs that paused themselves, what is on your own list. |
| `business plan for <project>` | Writes (or rewrites) its business plan, what a complete proposal still needs, and who does what. |
| `what's on my list` · `done y2 in <project>` | The work only you can do, across your projects — and ticking an item off when you have done it. |
| `tell <project> to <guidance>` | Redirects her without stopping. |
| `approve task t5 in <project>: <your decision>` · `skip task t5 in <project>` | Answers a task she marked as yours to decide. |
| `refine <project>` | She reads the whole codebase, writes up what is worth changing, and refines it without changing what it does. |
| `where is <project>` · `open the folder for <project>` · `open <project> in my editor` | Where the code lives — and one step to it. |
| `run <project>` | Opens its Run tab: the command is there, and starts when you press Run. |
| `stop working on <project>` | She finishes the step in flight and writes the final report. |
| `what changed in <project>` | The latest verified changes. |
| `search for <topic>` · `read <url>` | The live web, answered with sources. |
| `note to brain: <text>` | A note in your Obsidian vault. |
| `ask the <agent> to <task>` · `mission <agent> to <task>` | One agent, now or in the background. |
| `open <projects \| board \| agents \| settings>` | Takes you there. |

Project names are matched the way you say them — "the meal planner" finds
`receipt-based-meal-planner`. If nothing fits, or two projects fit equally,
she does not guess: she tells you and lists your projects.

In **Claude Code** (`claude` from the repo root) the same pipeline is
driven by slash commands:

| Command | What it does |
|---|---|
| `/capture <rambling idea>` | Drops the idea verbatim into `pipeline/00-inbox/` with frontmatter. |
| `/triage` | Classifies every inbox item (project / task / note / content / someday) and files it. Projects move to `01-processing/`. |
| `/develop [slug]` | Reads "the ramblings of a madman", researches existing tools & prior art on the web, and produces a **proposed plan** in `02-potential-projects/<slug>/`. |
| `/review <slug>` | Interactive review session: you say what you like and don't like; the plan is revised. |
| `/approve <slug>` | Converts the accepted plan into a full **requirements document** and marks it approved. |
| `/promote-project <slug>` | Moves the project out of the pipeline to the active-projects directory, scaffolds a **PM** (`CLAUDE.md`) and its project-specific **subagents**, and hands over execution. |
| `/status` | Dashboard: what's in each stage, what's stalled, full ledger. |

### The command line

Everything the app does is also a command, so it works from cron, SSH or
any automation:

```bash
bin/aria capture "app that turns my grocery receipts into a meal planner"
bin/aria auto                        # triage + plan everything new
bin/aria projects                    # every project, where it lives, what she is doing
bin/aria business <slug>             # its business plan, what a proposal still needs, who does what
bin/aria mylist [slug]               # your part: the work only you can do   (done <slug> y2 ticks one)
bin/aria approve <slug>              # the human gate
bin/aria autopilot <slug> start      # ...stop | status | steer "…" | run | refine
bin/aria autopilot <slug> approve-task t5 "decision"   # ...or skip-task
bin/aria autopilot <slug> team       # who works on it, what each wrote   (assign t5 agent=scribe size=small)
bin/aria output                      # how much the models wrote, by kind of call   (output 7 <slug>)
bin/aria open <slug> editor          # ...folder | terminal — on your desktop
bin/aria run <slug>                  # how it is started (add a number to start it here)
bin/aria check <slug>                # run its tests the way she does: sandboxed
bin/aria models scan                 # your giant models: one per role, loaded on demand
bin/aria models test general         # prove a giant loads and answers, end to end
bin/aria models start                # the model server up, the quick model loaded (she does this herself)
bin/aria adopt <repo|folder> "goal"  # put an existing codebase under autopilot
bin/aria search "query"              # web search      (fetch <url> reads a page)
bin/aria brain "text"                # a note in your Obsidian vault
bin/aria graph                       # that vault as a map   (path A B | explain X | about TOPIC | export json|canvas)
bin/aria github publish <slug>       # ...init | push | status
bin/aria agent critic "..."          # run one agent   (mission = in the background)
bin/aria skills list                 # the skills pack (convert / prompt too)
bin/aria app                         # the app in a window of her own   (ui = just the server)
bin/aria voice install               # her own voice and ears, on this machine
bin/aria alexa                       # talk to her from an Echo: where the setup stands
bin/aria install-service             # always-on: server at login + hourly pipeline
bin/aria install-skills              # skills and specialist agents (ECC, Anthropic…)
bin/aria settings                    # your own settings   (set <key> <value> | unset | import)
bin/aria update                      # newest version in, your settings kept, server restarted
bin/aria test --mock                 # self-test in seconds, no GPU needed
bin/aria doctor                      # sanity-check the setup
```

`capture` writes the inbox note instantly (no model call).

### Self-test — prove the whole system works

```bash
bin/aria test --mock   # the machinery, against a stand-in model: seconds
bin/aria test          # the same checks against YOUR models: minutes
bin/aria test --keep   # leave the sandbox on disk to inspect
```

It builds a throwaway copy (your real pipeline, projects and vault are
never touched) and runs everything: capture, spoken commands, triage,
develop with and without web research, the Obsidian brain, the human
gate, promotion, a full autopilot run with its roadmap — plus rejected
work, a model-server outage, stop and resume, a task that waits on you,
budgets, the review pass — the test sandbox (with a deliberately hostile
test in it), the giant-model garage against stand-in servers (including
a hard task going to a giant and a stubborn one being moved to it), the
kept outputs and file versions behind the Live and Files tabs, a chat
that has to answer while the model is busy, her voice against a stand-in
engine, a commit per task, a stubbed GitHub push, adopting a repository,
the agent library, the voice gateway with simulated Alexa requests, and
every page and endpoint of the app.
`--mock` proves the plumbing on any machine; without it you prove your
models too. The self-test never touches the internet, never loads one of
your real models, never fires one of your webhooks and never puts
anything on your screen. Where `aria voice install` has been run, one
extra check has her say a sentence with the real voice and understand it
again. Run it after every `aria update`.

On real models the autopilot check stops after the first task or two, so
a small model may get nothing verified in that time — the check says so
(`0 verified in 3 attempt(s)`) and still passes: having work sent back is
the loop doing its job. What it tells you is that the **smart** tier
deserves a stronger model.

A run on your own models is a check, not a night's work: one autopilot
step is given 30 minutes (`ARIA_TEST_STEP_MINUTES`), and a step that
fails or runs out of time is reported with its reason — the model's own
error, how fast it was answering, how much of it is on the graphics
card. If your running A.R.I.A. has a giant loaded, the test says so at
the top: free it first for a fair run (`bin/aria models unload`).

If the only failure is **backends reachable**, the model server is not
running: `bin/aria models start`. (Her app starts it by itself — see
[Models](#models--fast-smart-and-deep-tiers); the self-test deliberately
starts nothing on your machine.)

### Always-on mode

`./install.sh` (or `bin/aria install-service`) installs two systemd user
units: **aria.service** keeps the server — and with it autopilot and
background missions — running from login, and **aria-auto.timer** runs
the pipeline every hour, so ideas dropped into the inbox (from your phone
via Obsidian sync, or any file drop) become proposed plans while you're
away. Pause with `systemctl --user stop aria-auto.timer`.

### Updating — and where your settings live

```bash
bin/aria update            # the newest version of the branch you are on
bin/aria update main       # …or move to another branch
```

It fast-forwards this copy, lists what changed and restarts the server
(under systemd or started by the app, either way) — unless autopilot is
in the middle of a step, in which case it leaves her running and tells
you how to restart when it suits you (`--restart` to do it anyway). An
open window reloads itself onto the new version. It never merges and
never discards a change of yours: if a file you edited is also changed
upstream it stops and says which.

**Which version am I running?** The bottom of the sidebar says
(`version 31edfc2 · 2026-11-17`; hover for the branch and the last
change), and so does `aria doctor`. New code reaches the server only
when it restarts, so if the code on disk is newer than what is running —
after a plain `git pull`, say — that line turns into
**⟳ update ready — restart**. Opening `aria app` restarts an idle server
onto the new code by itself.

Your settings are not part of what gets updated. `system/config.yml`
holds the defaults and the explanation of every key; your own values
live in **`system/config.local.yml`**, which git ignores and which wins
wherever it sets a key. The Settings page writes there, and so does the
command line:

```bash
bin/aria settings                          # what you have changed
bin/aria settings set smart ollama/qwen3:30b
bin/aria settings unset smart              # back to the default
```

If you edited `system/config.yml` by hand — the thing `git pull` trips
over with *"your local changes would be overwritten"* — `aria update`
moves those edits into your own file first and keeps a copy of the file
as you had it (`system/config.backup-….yml`). Coming from a version
without `aria update`:

```bash
cp system/config.yml ~/aria-config-backup.yml   # your edited settings
git checkout -- system/config.yml               # let the new one in
git pull                                        # or: git checkout <branch>
bin/aria settings import ~/aria-config-backup.yml
```

## The app

```bash
bin/aria app
```

A.R.I.A. in a window of her own — her icon in the taskbar, no browser, no
tabs. `./install.sh` puts her in your application menu. The window is only
a face: the work is done by the always-on server, so closing it stops
nothing. A real window needs one toolkit:

```bash
sudo pacman -S python-pyqt6-webengine
```

(GNOME: `python-gobject webkit2gtk-4.1` · Debian/Ubuntu:
`python3-pyqt6.qtwebengine` · anywhere: `pip install PyQt6-WebEngine`.)
Without one she opens as a chromeless browser window, or a tab —
`bin/aria doctor` says which. `bin/aria ui` runs just the server, on
<http://127.0.0.1:8700>.

![A.R.I.A. — chat](docs/ui-shell.png)

One window. The sidebar stays where it is — Chat, Projects, Pipeline,
Brain, Settings — and switching is instant: nothing reloads, so a
conversation or a run in flight carries on while you look elsewhere. Under
the navigation it shows what she is **working on** right now, and at the
bottom whether the model server is up and which of her reaches (web,
brain, GitHub) are switched on. On every view except Chat there is a line
at the bottom to ask or tell her something without leaving.

### Chat — and her voice

The orb sits behind the conversation and shows what she is doing: idle,
listening, thinking, speaking — it moves with her voice and with yours.

- **She answers straight away.** A model that reasons at length before
  it answers (qwen3 and its kind) is asked for the answer alone in chat,
  so a reply starts in a second or two rather than after a minute of
  thought (`thinking`, Settings → Models).
- **She answers while she works.** Autopilot and the chat share the same
  model server, and a server answers one thing at a time. Questions about
  progress — *how far along is…*, *what needs me*, *status of…* — are
  answered from her records without a model, so they come back at once.
  For anything else she waits a bounded time for the model (about 25
  seconds while autopilot is mid-step, 90 otherwise); if it has not begun
  to answer by then she says so, and where the work stands, instead of
  leaving you looking at three dots. The send button becomes **stop**
  while she is replying.
- **Her voice and her ears run on this machine.** One command sets up
  both — a natural voice ([Piper](https://github.com/OHF-Voice/piper1-gpl))
  and local speech recognition
  ([faster-whisper](https://github.com/SYSTRAN/faster-whisper)):

  ```bash
  bin/aria voice install
  ```

  It builds a private Python environment under `vendor/voice/` (about
  700 MB with the voice and the recognition model; nothing is installed
  system-wide) and ends by having her say a sentence and understand it
  again. After that: 🎙 to talk — she stops listening by herself when you
  stop speaking — and 🔊 to have replies read aloud. Nothing you say
  leaves the machine. `bin/aria voice` shows what is in place,
  `bin/aria voice voices` lists other voices, `bin/aria voice use <name>`
  switches (Settings → Voice does the same), and `bin/aria voice test`
  runs the round trip again.

  Without it she falls back to what the window itself offers: Chrome and
  Edge bring their own recognition and voices, the desktop window
  (`aria app`) brings neither — which is why voice needs the install
  there. `sudo pacman -S espeak-ng` alone gives her a plain, robotic
  voice with no download.
- **From an Echo** — `bin/aria alexa`, and
  [docs/ALEXA.md](docs/ALEXA.md).

### Projects — the board, the Gantt chart, and her at work

![Projects — the task board](docs/ui-projects.png)

Pick a project, approve its plan, press Start. The bar at the top always
says where the project lives on your disk.

- **Board** — To Do · Planning · In Progress · Reviewing · Done. Every
  card shows the agent, model and skills the plan gave it, and how long
  it took. Older finished work folds away; "Show earlier" brings it back.
- **Team** — who works on this project. Every agent with tasks here: what
  it is for, how its work arrives, how many of its tasks are done, and
  what it wrote — tokens, tokens per finished task, time. A task that has
  not started is yours to give to someone else: another agent, another
  model, another size, other skills. What you set, she leaves as you set
  it. The same from chat ("give t5 in larder to the scribe", "who is
  working on larder"). Below: where all of the project's writing went, by
  kind of answer, and who else could be given work.

  ![Projects — team](docs/ui-team.png)

- **Gantt** — the newest work at the top, in measured time: a finished
  bar is as long as the task took, and work not done yet is predicted
  from what this machine has measured — not from the planner's guess. The
  line above the chart gives the estimate, what it becomes if things go
  slowly, and what it rests on. Dependencies are arrows;
  older batches fold into one line each. Above the tasks is **the road
  ahead**: the milestones between here and the goal that she has not
  reached yet, each with an arrow from the ones it waits for — click one
  for what "reached" means, what it unlocks and the tasks that belong to
  it. **Current run only** hides everything from earlier runs; **Road
  ahead** hides the milestones. The line of dots on the right counts the
  milestones reached.

  ![Projects — Gantt chart](docs/ui-gantt.png)

- **Live** — what she is doing this minute, streamed as she thinks, beside
  the activity log. The arrows beside **Right now** page back through her
  earlier outputs in full — the plan she wrote, the task before this one,
  the critic's verdict — and forward again, a dozen steps back.

  ![Projects — live](docs/ui-live.png)

- **Files** — the project's folder: every file, viewable, with the task
  that last changed it. **Changes** beside the file shows every verified
  change to it, newest first, and for each one the previous version next
  to the modified version — removed lines red, added lines green, side by
  side or unified, the way GitHub shows a commit. Copy path, **Open
  folder**, **Open in editor**, **Terminal here**. Wherever she names a
  file — in a report, a change, a chat reply — it is a link to it.

  ![Projects — files](docs/ui-files.png)

- **Run** — try the software yourself. How to start it is worked out from
  what is in the folder; the command is shown and starts when *you* press
  Run. Output streams back, a local address becomes an Open button, and
  with bubblewrap installed it can change files only inside its own
  folder. "Run the tests" does what she does after every change.

  ![Projects — run](docs/ui-run.png)

- **Brief** — the assessment she wrote before planning (what needs doing,
  what she can do with what she has, the gaps), her working memory, her
  code review, and your guidance.
- **Business** — the business plan, beside who does what: **your part**
  (tick an item when you have done it — only you can), **A.R.I.A.'s
  part** (it joins the requirements when you approve, and autopilot does
  it), and what a complete proposal needs, each item marked *there*,
  *assumed* or *missing*. **Write it again** redrafts all three, keeping
  your ticks.

  ![Projects — business](docs/ui-business.png)

- **Changes** — every completed task: files touched, why, how it was
  verified, what the tests said, references — and **see the change**
  beside each file, which opens that before-and-after.

  ![Projects — changes](docs/ui-changes.png)

- **Report** — the final report of every run, newest first.

**Steer** gives her guidance without stopping; **Stop** lets her finish
the step in flight and write the report. A task that is yours to decide —
spending money, a choice that cannot be undone — is marked **needs you**
and waits for your answer while the rest carries on. The full story:
**[docs/AUTOPILOT.md](docs/AUTOPILOT.md)**.

### Pipeline — watch an idea become a plan

![Pipeline board](docs/ui.png)

The five stages of an idea's journey, with anything that needs you glowing
amber. Capture from the bar at the top; with `auto_pipeline` on (the
default) a new idea is triaged, researched and planned straight away. The
**Mind** panel opens while she works and shows the exact prompt, the
model's output token by token, each decision with its confidence, and
every file move — including runs you started from chat or by voice.

Every card under Potential has **Review & approve** (opens the plan in
Projects), **Refine**, and **→ Obsidian**. With *Business plans* on (the
default, Settings → Pipeline) every plan arrives with its business plan
and who-does-what; set **Where you are based** there too, so that what
she writes about registration, tax, licences and personal data names the
rules of your country instead of a list of things to check.

![Refine a proposed project](docs/ui-refine.png)

*Refine* sends an idea back through the pipeline with your feedback
attached verbatim ("drop the SMS part", "must run fully offline"): the
current plan and research are kept as numbered versions, and the next plan
treats your words as binding.

### Brain — the map of your notes

![Brain — the vault as a map](docs/ui-brain.png)

With an Obsidian vault set (`obsidian_vault`), the notes she keeps there
are read back as a map: every note a point, every `[[link]]` a line, a
tag joining the notes that carry it. Connections nobody wrote down — a
note named without a link, two notes about the same thing — are drawn
dashed and always called what they are: worked out. Building it takes no
model call, and nothing is written into the vault.

- **The panel** has the numbers, the most connected notes, the groups of
  notes that hang together, what ties one group to another, and the notes
  with no link to or from them. The three largest groups have a colour of
  their own; shape says what a thing is — a ring for a project's hub, a
  diamond for a tag, a dashed outline for a note that is linked to but
  not written yet.
- **Click a note** for its text and what it is connected to, by the kind
  of connection; shift-click a second for the way between the two. Find
  by name, hide tags / unwritten notes / worked-out connections, and
  choose between her own notes and your whole vault (she reads your
  notes then; she never changes one).

  ![Brain — a note and its connections](docs/ui-brain-note.png)

- **She answers from it.** "What's in my brain", "what is connected to
  the garden sensors", "how is batch cooking connected to grocery
  prices", "what do my notes say about deep sleep" — in chat, by voice
  and with `aria graph` — and the open page follows.
- **She draws on it** (`brain_recall`, on). When a question bears on
  notes, the passages that do are put in front of the model with it, and
  the reply names the notes it went by. An idea being developed gets the
  same, and its research links to them — so a new project lands on the
  map already connected.
- **Export** writes the map into the vault as `ARIA/brain-graph.json` —
  the node-link form [graphify](https://github.com/Graphify-Labs/graphify)
  writes — or as an Obsidian canvas. A graph graphify itself made of the
  vault can be shown and asked about instead (`brain_source: graphify`);
  see [docs/INTEGRATIONS.md](docs/INTEGRATIONS.md#the-map-and-graphify).

### Settings

Models — with a **Test** button beside each giant that loads it and
asks it a question, whether she starts the model server and keeps the
everyday models loaded, and how much she writes — her voice, the
internet, the Obsidian brain (what the Brain page maps, and whether she
draws on the notes), Git & GitHub, autopilot's behaviour, and the
pipeline's business plans, without touching YAML. What you save goes into
`system/config.local.yml` — your own file, which updates never touch;
`system/config.yml` keeps the defaults and explains every key.

## What she can reach

Each is one switch, and each has a boundary that holds whatever a model
says. Details and reasoning: **[docs/INTEGRATIONS.md](docs/INTEGRATIONS.md)**.

| Reach | Switch | What it gives her | What she cannot do |
|---|---|---|---|
| **The internet** | `web_access` (on) | Search and page reading in chat and by voice; sourced research for new ideas and for autopilot tasks | Touch your local network; anything but read |
| **Git** | `autopilot_git` (on) | A commit per verified task, on `aria/autopilot`, when a project is its own repository | Commit to your base branch; stage files she did not write |
| **GitHub** | `github_access` (off) | A private repo per project, the branch pushed, a pull request kept open | Push to the base branch; force anything; merge |
| **Obsidian** | `obsidian_vault` (unset) | Project hubs, dictated notes, saved research, a daily journal — and all of it read back as a map she answers from | Write outside `<vault>/ARIA/`; read notes of your own unless you switch that on (`brain_scope: vault`) |
| **Running code** | `autopilot_checks` (sandbox) | The project's own tests after every change, in a sandbox; a change that breaks them is rolled back | Use the network, read your home folder or write outside a scratch copy while testing; start a program — only you do that, in the Run tab |
| **Your desktop** | — | Open a project's folder, editor or a terminal on your click; a notification when she needs you or a run ends | Open anything but a project's own folder; hand a file to "whatever opens this type" |
| **Giant models** | `giant_general` … (unset) | Your largest models, one role each, loaded when a task needs them and swapped so only one is in memory | Unload one mid-answer; use one that is still downloading |
| **Alexa** | `aria alexa` | Progress, what needs you, and everything above, by voice, from any Echo | Approve a plan, answer a task that waits on you, or push to GitHub by voice |
| **Webhooks** | `webhooks:` (none) | n8n flows, Home Assistant, deploy hooks — "trigger deploy-site" | Reach any URL you did not name |

With `web_access` on, search queries leave your machine; everything else
stays local. Turn it off and she says plainly that she cannot browse.

## Agents, skills and specialists

Agents are markdown files in `system/agents/`: a **role**, the **skills**
it loads, the **model** it runs on (a tier, or a specific model), whether
it gets live web research, and how its work arrives — `delivers:` and
`words:`, which the planner reads when it decides who does a task. Six
ship by default — `planner`, `coder`, `researcher`, `critic`, `scribe`,
`strategist` — and adding one is dropping another file in the folder.

There is no page of agents: who works on a project is that project's
**Team** tab, and that is where a task is given to someone else. Outside
a plan, ask one directly — "ask the critic to review the plan" in chat,
`bin/aria agent critic "…"` — or queue it as a background **mission**,
which keeps running with every tab closed and is listed on the Pipeline
page.

```bash
bin/aria install-skills    # clone every source in system/skill-sources.txt
bin/aria skills convert    # build the universal pack in skills/
bin/aria skills prompt docx | wl-copy   # paste a skill into any other AI
```

Sources are git repos listed in `system/skill-sources.txt`: Anthropic's
official skills, prompt-master, the Karpathy coding guidelines, 53
marketing skills, **[ECC](https://github.com/affaan-m/ecc)** — about
330 engineering skills and 70 specialist agents —
**[agent-skills](https://github.com/addyosmani/agent-skills)** — 26
engineering workflows and five specialist agents — and
**[ponytail](https://github.com/DietrichGebert/ponytail)**, the skills
for writing less. The last three are marked `engine-only`: A.R.I.A.'s own
agents and autopilot use them, while Claude Code sessions in this repo
are not handed hundreds of extra skills (for Claude Code, install them as
plugins instead).

Nothing is loaded wholesale. For each project the planner is offered the
skills and specialists that fit its goal, and a task loads at most a few.
Skills that shape *how* a piece of work is written rather than what it is
about (`output_skills`: ponytail, ponytail-review, code-simplification)
are offered whatever the goal is, once installed; a task's skills are
yours to change on its Team tab.
The converter also makes every skill usable outside A.R.I.A.: each becomes
`skills/<name>/PROMPT.md` plus a manifest, for any model that takes a
system prompt. Skills that rely on bundled scripts (docx, pdf, pptx…)
are marked `requires-code-execution` — her agents can follow their
guidance but cannot run the scripts.

### Models — fast, smart, and deep tiers

Every stage picks a tier from your settings (⚙ Settings, or
`aria settings set smart …`):
**fast** (triage, chat), **smart** (plans, agents), **deep** (optional
heavy thinker; agents opt in with `model: deep`). Each tier is
`backend/model`, where a backend is Ollama or any OpenAI-compatible server.
On a 16GB-VRAM / 64GB-RAM box, the private-and-local upgrade path:

```bash
ollama pull qwen3:30b        # MoE ~30B: near-70B quality, fast   -> smart
ollama pull gpt-oss:120b     # ~117B MoE, slow but deep           -> deep
bin/aria llama install       # optional: llama.cpp Vulkan (fastest on AMD)
```

MoE models keep attention on the GPU and park expert weights in system
RAM (`--n-cpu-moe` — presets in `bin/aria-llama serve smart|deep`), which
is what makes 30B fast and ~120B possible on this hardware.

**You do not start Ollama; she does.** When her app starts — and whenever
a call finds the model server away — she starts it the way it is run on
your machine: its own service if it has one, `ollama serve` otherwise (in
a unit of its own, `aria-ollama`, so it outlives her restarts). Then she
loads the quick-tier model, so the first reply does not wait for it to be
read from disk, and asks Ollama to keep the fast and smart models in
memory for half an hour after each use instead of five minutes
(Settings → Models: *Start the model server*, *Load the quick model at
start*, *Keep models loaded for*). The sidebar shows it happening, and if
the model server is ever offline, that line is the button that starts it.

One case she cannot do for you: Ollama installed as a **system service**
that is not enabled — starting it takes an administrator, and she never
asks for a password. She says so, and `bin/aria doctor` gives the one
command that settles it for good:

```bash
sudo systemctl enable --now ollama
```

(If you have always run `ollama serve` yourself, your models are in your
own `~/.ollama` and she simply runs it for you — no command needed. A
model server started in a way of its own, a container say, gets its
command in Settings → Models → *Start command*.)

**Giants — one role each.** Larger-than-RAM models (671B and 1T-class,
streamed from NVMe at about a word a second) get a role: `general`,
`research`, `coder`.

```bash
bin/aria models scan
```

finds the GGUF files you have downloaded and prints the command that
gives each its role (or: Settings → Giant models). From then on she
starts the right one when a task needs it and unloads the others first —
only one is in memory at a time — runs what the loaded one can do before
swapping, and leaves out a model that is still downloading until every
part is there. Whether a task gets a giant is hers to judge
(`giants_use: auto`): she is told what they cost, and keeps planning and
reviewing on your everyday tiers. The whole setup:
**[docs/MODEL-GARAGE.md](docs/MODEL-GARAGE.md)**; how such models run at
all: **[docs/BIG-MODELS.md](docs/BIG-MODELS.md)**.

### Writing less

On a big model that does not fit on the graphics card, a page of text is
minutes. So every call says what kind of answer it wants — a verdict, a
plan, a summary, a task — and the kind brings a two-line rule, a length
in words where the answer is prose, and a hard stop in tokens behind it.
Answers that are short, or are themselves a document, are asked for
without reasoning first. The principle is
[ponytail](https://github.com/DietrichGebert/ponytail)'s — the smallest
answer that fully does the job — kept to two lines here, because a long
instruction costs a local model time on every single call.

- **`brevity`** — `off`, `lite`, `full` (the default) or `ultra`:
  Settings → Models → *How much she writes*.
- **Edits, not whole files** (`autopilot_edits`, on) — a task changes a
  file that exists by sending only the lines that change. An edit that
  does not apply is a rejected attempt, with the reason and the nearest
  line.
- **A size for every task** — the planner marks each task small, medium
  or large, and reads how each agent's work arrives, so it can give a
  task to the agent that writes less. Agent, model and size are yours to
  change on the project's Team tab.
- **Measured, not assumed** — what every call wrote is kept in
  `system/output.jsonl`, which never leaves your machine. `bin/aria
  output` shows it by kind of call: run a week at one level and a week at
  another before believing either.

### Engines: local models vs Claude

`bin/aria triage`, `develop` and `auto` run on the `engine` setting
(`aria settings set engine claude`):

| | `ollama` (default) | `claude` |
|---|---|---|
| Runs on | your local model server | headless Claude Code (`claude -p`) |
| Cost / privacy | free; only web searches leave your machine, and only if `web_access` is on | API usage |
| Triage | ✅ works well on small models | ✅ |
| Develop | ✅ researched on the live web with sources — or, with web access off, a draft from recall, labelled unverified | ✅ web research with sources |
| Approve → execute | ✅ approve in the app, then autopilot | ✅ `/approve`, `/promote-project`, then the project's PM |

The engines are interchangeable per run: `ARIA_ENGINE=claude bin/aria develop`
re-does a stage. Slash commands inside a Claude Code session always use
Claude. `bin/aria doctor` checks that your model server is reachable and
which reaches are switched on.

## Life after approval

An approved project is **a directory that is its own workspace** — and,
when it lives outside this repo, its own git repository. Two things can
work it, and they share the same files:

- **Autopilot**, on your local models: `work on <project>`. It keeps
  `STATUS.md` current, commits each verified task, and leaves its plan,
  memory, changes and reports in `autopilot/`.
- **A Claude Code project manager**: the project's `CLAUDE.md` knows the
  requirements and delegates to project-specific subagents.

  ```bash
  cd active-projects/<slug>
  claude
  > begin execution          # PM works the milestone plan
  > status report            # progress, blockers, next steps
  ```

By default projects are promoted to `active-projects/` inside this repo.
Point the `promotion_target` setting at e.g. `~/Projects` to give
each one its own repository — that is what switches on a commit per task
and lets `aria github publish` put it on GitHub.

To put a codebase she did not create under autopilot:
`bin/aria adopt <git-url | owner/repo | folder> "what you want done"`.

## Layout

```
aria/
├── CLAUDE.md                  # A.R.I.A.'s operating manual (read by Claude Code)
├── .claude/                   # slash commands, the pipeline subagents, settings
├── system/
│   ├── config.yml             # every setting, explained — the defaults
│   ├── config.local.yml       # your own values (ignored by git; they win)
│   ├── agents/                # her standing team (markdown)
│   ├── skill-sources.txt      # where skills and library agents come from
│   └── templates/             # idea note, plan, requirements, PM, subagent, status
├── pipeline/
│   ├── 00-inbox/              # raw captures land here
│   ├── 01-processing/         # classified as "project", awaiting a plan
│   ├── 02-potential-projects/ # proposed plans awaiting YOUR approval
│   ├── knowledge/             # everything that wasn't a project
│   ├── archive/               # processed inbox originals
│   └── LEDGER.md              # every idea's journey through the stages
├── active-projects/           # default promotion target (configurable)
├── bin/
│   ├── aria                   # the command line
│   ├── aria_engine.py         # config, model client, pipeline, chat, agents
│   ├── aria_autopilot.py      # the autonomous loop
│   ├── aria_web.py  aria_brain.py  aria_git.py   # her reaches
│   ├── aria_graph.py          # the vault read back as a map
│   ├── aria_garage.py         # the giants: one llama-server per role, on demand
│   ├── aria_voice.py  aria-voice-worker          # her voice and her ears, local
│   ├── aria-ui                # the app's server
│   ├── aria-voice-gateway     # the door for Alexa
│   └── aria-test  aria-mock-llm                  # the self-test and its stand-in model
├── ui/                        # the app: one shell, five views
├── integrations/alexa/        # the skill's model and logic
└── docs/                      # autopilot, integrations, Alexa, models, roadmap
```

Everything is the Python standard library and plain JavaScript — nothing
to `pip install` or build. The one optional exception is her voice:
`bin/aria voice install` puts two speech packages into an environment of
their own under `vendor/voice/`, and she runs without them.

## More

- **[docs/AUTOPILOT.md](docs/AUTOPILOT.md)** — the loop, the report, what
  happens when things go wrong, and its honest limits.
- **[docs/INTEGRATIONS.md](docs/INTEGRATIONS.md)** — every reach and its
  boundary; the wider ecosystem (n8n, Uptime Kuma, OpenHands, ECC…).
- **[docs/ALEXA.md](docs/ALEXA.md)** — ask an Echo how a project is
  getting on: the setup, step by step, and what protects it.
- **[docs/ROADMAP.md](docs/ROADMAP.md)** — what helps an agent that runs
  on its own for days: what is in place, and what would help most next.
- **[docs/BIG-MODELS.md](docs/BIG-MODELS.md)**,
  **[docs/MODEL-GARAGE.md](docs/MODEL-GARAGE.md)**,
  **[docs/UPGRADE-CHECKLIST.md](docs/UPGRADE-CHECKLIST.md)** — models.

## Design notes & prior art

- **[open-jarvis/OpenJarvis](https://github.com/open-jarvis/OpenJarvis)** —
  borrowed its execution-mode taxonomy: *on-demand* agents (the slash
  commands), *scheduled* agents (`bin/aria` + cron), and *continuous* agents
  (the PM that lives with a project). Its orchestrator→specialist pattern is
  mirrored in `/promote-project`'s PM + subagent scaffold.
- **[garrytan/gbrain](https://github.com/garrytan/gbrain)** — borrowed its
  signal pipeline shape (capture → classify → enrich → background
  maintenance) and its "schema packs" idea: every note here carries typed
  YAML frontmatter so automation can route it without guessing. Its overnight
  "dream cycle" is the model for the cron examples above. If A.R.I.A.
  outgrows folders-as-database, GBrain is the natural memory backend
  (it speaks MCP, so Claude Code can plug straight into it).
- **[eugeniughelbur/obsidian-second-brain](https://github.com/eugeniughelbur/obsidian-second-brain)** —
  the closest existing implementation of this workflow (inbox triage, idea
  "graduation" into specs, scheduled vault maintenance). Worth mining for
  extra commands; A.R.I.A.'s vault stays Obsidian-compatible on purpose.
- **[VoltAgent/awesome-claude-code-subagents](https://github.com/VoltAgent/awesome-claude-code-subagents)**
  and **[wshobson/commands](https://github.com/wshobson/commands)** — pattern
  libraries the PM can raid when it designs a project's subagent team.
- **[DietrichGebert/ponytail](https://github.com/DietrichGebert/ponytail)** —
  the principle behind `brevity`: the smallest answer that fully does the
  job, and the ladder the coder goes down before writing any code. Its
  own measurements on a small local model — no stable saving, and slower
  for the longer prompt — are why her rule is two lines, and why the
  lengths are enforced by the engine rather than left to an instruction.
- **[addyosmani/agent-skills](https://github.com/addyosmani/agent-skills)** —
  engineering workflows as skills, and the model for an agent that says
  what it delivers.
- **[Graphify-Labs/graphify](https://github.com/Graphify-Labs/graphify)** —
  the vocabulary and the file format of the brain map: nodes and links,
  each connection marked as written down or worked out, communities, hubs
  and the shortest way between two notes. Her map is her own reading of
  the notes, in that form, so the two can be exchanged.

## Guardrails

1. **Nothing is ever deleted** — inbox originals are archived, old plans
   are kept as versions, every run's report is kept.
2. **Nothing is executed without your approval** — `requirements.md` with
   `approved: true` is written only by an explicit act of yours (the
   Approve button, saying or typing "approve …", `aria approve`, or
   `/approve` in Claude Code). Autopilot refuses anything else, and a
   voice assistant cannot approve. Inside a run, a task marked as yours
   to decide waits for your answer in the same way.
3. **Triage never guesses** — items it can't classify are marked
   `type: unclear` with clarifying questions, and wait for you.
4. **Only verified work stays** — a rejected attempt is rolled back; the
   approved requirements and her own records cannot be overwritten by an
   agent. A change that breaks the project's own tests is a rejected
   attempt.
5. **She says what she cannot do** — no web access means "I can't browse",
   not an invented answer; a report opens by saying whether its changes
   were tested by running them or not.
6. **Code she wrote is never trusted with your machine** — her tests of it
   run in a sandbox with no network and nothing writable but a scratch
   copy; a program is only ever started by you.
7. **Only this machine talks to her** — the server answers 127.0.0.1 and
   refuses requests a web page elsewhere could send it.
