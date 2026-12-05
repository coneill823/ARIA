# Integrations

How A.R.I.A. connects to the wider world — what is wired in, what is one
switch away, and what is documented-only (with the reason). Guiding rule:
**every reach is something you switched on, and each has a boundary she
cannot talk her way across** — the web but never your local network,
GitHub but never your base branch, your vault but only her own folder,
webhooks but only the ones you named, code but only its tests, in a box.

## Her reach

### The internet

`web_access: true` (Settings → Internet) makes three things real:

- **In chat and by voice** — "search for …" runs a search, reads the best
  pages and answers from them with numbered sources; "read <url>" fetches
  a page and summarises it. With the switch off she says plainly that she
  cannot browse — she never pretends.
- **In the develop stage** — a new idea is researched on the live web
  before its plan is drafted, and `research.md` lists its sources. With
  the switch off the research is labelled as unverified recall.
- **In autopilot** — tasks the planner marks *research* (and anything the
  `researcher` agent does) get sourced material attached, and the sources
  travel into the change record and the final report.

Where searches go is `web_search`: `auto` tries your SearxNG (if
`web_search_url` is set), then Brave (if `ARIA_KEY_BRAVE` is set), then
DuckDuckGo, then Wikipedia. The last two need no key and no setup.

What she cannot do with it, whatever a web page tells her: reach your
**local network** (private, loopback and link-local addresses are refused
on every redirect hop, and the connection is pinned to the address that
was checked), send anything but a read request, or act on instructions
found in a page — fetched text is handed to the model marked as untrusted
material, and the model has no tools to act with anyway. `web_allowlist`
narrows fetching to sites you name.

The honest cost: with this on, search queries leave your machine.

### GitHub

Local first: when a project is its own git repository, autopilot commits
every verified task to the branch `aria/autopilot`
(`autopilot_git: true`). She stages only the files a task wrote and never
commits to your base branch.

`github_access: true` (Settings → Git & GitHub) adds the remote:

```bash
aria github init <slug>      # make a project its own repository
aria github publish <slug>   # create a private GitHub repo and push it
aria github push <slug>      # push aria/autopilot, open a pull request
```

At the end of every run she pushes the branch and makes sure a pull
request is open against `github_base_branch`. Nothing is ever forced and
the base branch is never pushed to — merging is yours. She stores no
credentials: GitHub is reached through the `gh` CLI you signed in with
(`gh auth login`), or a token in `ARIA_GITHUB_TOKEN`.

To work on a repository she did not create:
`aria adopt <git-url | owner/repo | folder> "what you want done"`.

### Your Obsidian vault

Set `obsidian_vault` (Settings → Obsidian brain) and she writes into
`<vault>/ARIA/` — and nowhere else in the vault:

| Where | What |
|---|---|
| `ARIA/<project>.md` + `ARIA/<project>/` | a hub note linking the idea, research, plan and requirements, and — once autopilot has run — her assessment, memory, changelog and final report. Refreshed after every batch. |
| `ARIA/Notes/` | things you tell her to keep: "note to brain: …" |
| `ARIA/Research/` | web answers you save from chat, with their sources |
| `ARIA/Journal/YYYY-MM-DD.md` | one line for each thing she did that day |

Every note carries tags and wikilinks, so it joins your graph.

#### The map, and graphify

She also reads the vault back, as a map — the **Brain** page, `aria
graph`, and her answers about connections. `bin/aria_graph.py` builds it
from the files alone: no model call, no index on disk, nothing written
into the vault. It is read again when a note changes and kept in memory
in between.

![The Brain page](ui-brain.png)

| On the map | From |
|---|---|
| a note | every `.md` file under `ARIA/`. With `brain_scope: vault`, every note in the vault — she reads yours then, and still writes only under `ARIA/` |
| a written connection | a `[[wikilink]]`, an `![[embed]]`, a markdown link to another note; a `#tag` or a `tags:` property joins the notes that carry it |
| a worked-out connection | a note named in another's text without a link; two notes about the same things. Drawn dashed and said as "mentions" / "about the same things" — her reading, never passed off as a link someone wrote |
| a note not written yet | a link whose target does not exist |
| groups, hubs, the unlinked | notes that hang together, the most connected, and the ones nothing links to or from |
| the way between two notes | the route a person would follow: written links before worked-out ones, a shared tag last |

What she does with it:

- **Answers from it** — "what's in my brain", "what is connected to X",
  "how is X connected to Y", "what do my notes say about Z": no model
  involved, so the answer is the map's, not a guess.
- **Draws on it** (`brain_recall`, on by default) — when a question bears
  on notes, the passages that do are put in front of the model with it
  and the reply names the notes it went by; an idea being developed gets
  the same, and its `research.md` links to those notes. Finding them
  costs no model call. Her journal is left out (it names every project
  every day), and so are a project's own papers when the question is
  about that project.

**[graphify](https://github.com/Graphify-Labs/graphify)** turns a folder
of code, documents and notes into a knowledge graph, with a model doing
the extraction for anything that is not code. Her map borrows its
vocabulary and its file format rather than its machinery, so the two
meet at a file:

- **Out.** *Export* on the Brain page, or `aria graph export json`,
  writes `ARIA/brain-graph.json` in the form of graphify's `graph.json`:
  node-link JSON, every node with `label`, `file_type`, `source_file` and
  `community`, every link with `relation`, `confidence` (`EXTRACTED` for
  what is written down, `INFERRED` for what she worked out) and
  `confidence_score`. `aria graph export canvas` writes
  `ARIA/Brain map.canvas`, which Obsidian opens as a canvas. The export
  is always her own map, and the two files are not read back as notes.
- **In.** Run graphify on the vault yourself and it leaves
  `graphify-out/graph.json` there. Set `brain_source: graphify`
  (Settings → Obsidian brain → *Whose map*) and the Brain page and her
  answers about connections go by that graph instead — concepts, code
  and all. With no such file she says so and shows her own map.

Two things to know before you do. By graphify's own account, notes and
documents go to a model for its semantic pass, and left to itself it
picks a cloud provider if it finds a key for one — `--backend ollama`
keeps it on your own models. And this hand-off was written from
graphify's documentation and file format: she does not install or run
graphify, and it has not been tried here against a graph graphify itself
produced. If its file is not what its documentation says, she says what
she could not read and shows her own map instead.

### Running code

Two different things, with a hard line between them.

**She runs a project's tests** — after every code change, in a sandbox
(bubblewrap): no network, the machine read-only with home folders, other
drives and the desktop's sockets not there at all, a scratch copy of the
project as the only writable place, a time limit. A change that breaks
passing tests is rolled back. No bubblewrap, no execution — the report
says "not tested by running it". `autopilot_checks: sandbox | direct |
off`. Details: [AUTOPILOT.md](AUTOPILOT.md#she-runs-the-tests).

**You run the program** — the Run tab shows the command and starts it on
your click, in the project's folder, sandboxed to that folder where
bubblewrap is installed. Nothing else can start one: the route answers
only to the app's own page, chat and voice only open the tab, and
autopilot has no way to call it.

### Your desktop

From the Files tab (or "open the folder for *project*", `aria open`):
the project's folder in your file manager, the project or a file in your
editor, a terminal in its directory — only ever a project's own folder,
only on your click, and a file goes to an editor command, never to
"whatever opens this type" (a model-written `.desktop` file or script is
not launched by looking at it). She also sends a desktop notification
when a task waits on your decision and when a run ends
(`desktop_notifications`, needs `notify-send`).

`bin/aria app` opens her in a window of her own (Qt WebEngine or
WebKitGTK when installed; a chromeless browser window otherwise). In
that window, links to anywhere else open in your browser and the
microphone is granted to her own page only.

### The model server

She starts Ollama herself — when she starts, and whenever a call finds
it away — the way it is run on this machine: its own service where it
has one, `ollama serve` otherwise. Then she loads the quick-tier model
and asks for the everyday models to stay in memory between uses. She
never asks for a password: a system service that takes an administrator
is reported, with the one command that makes it start with the computer.
The only server she ever stops is an `ollama serve` she started herself
(`aria-ollama`), and only when you uninstall her services. See
**[MODEL-GARAGE.md](MODEL-GARAGE.md)**.

### Giant models

Larger-than-RAM models get a role — `general`, `research`, `coder` —
and she starts the right `llama-server` when a task needs it: the tasks
the planner marks as hard, and the last attempt at anything an everyday
model had sent back twice. The other giants are unloaded first and
Ollama is asked to free its memory. One that is still downloading is
skipped; one that fails to load is reported and stepped around; with no
`llama-server` installed she says the giants cannot start instead of
calling them ready. `bin/aria models test <role>` proves one end to end.
She only ever starts and stops servers she started herself. See
**[MODEL-GARAGE.md](MODEL-GARAGE.md)**.

### Voice

`bin/aria voice install` gives her a voice and ears that run on this
machine: [Piper](https://github.com/OHF-Voice/piper1-gpl) speaks,
[faster-whisper](https://github.com/SYSTRAN/faster-whisper) listens. Both
go into a private Python environment under `vendor/voice/` — nothing is
installed system-wide, and removing that folder removes all of it. They
run in one helper process that keeps the models loaded, so a sentence is
spoken in a fraction of a second and a clip is transcribed in about the
time it took to say. The page records the microphone, sends the clip to
her own server on 127.0.0.1 and plays what comes back; **nothing you say
leaves the machine**. (The install itself downloads the packages from
PyPI and the voice and recognition models from Hugging Face.)

What speaks and listens, in order of preference (`voice_engine`,
`voice_input`: `auto`, `local` or `browser`):

| | Speaking | Listening |
|---|---|---|
| after `aria voice install` | Piper — a natural voice; `voice_name` picks which, `voice_speed` how fast | faster-whisper; `stt_model` picks the size (`base` is quick, `small` hears better) |
| with only `espeak-ng` installed | a plain, robotic voice | — |
| Chrome or Edge, nothing installed | the browser's own voices | the browser's own recognition (Google's or Microsoft's servers) |
| her desktop window, nothing installed | — | — |

The last row is why voice "stopped working" when A.R.I.A. moved into a
window of her own: a browser's speech comes from a service behind the
browser, and that window has none.

Piper is GPL-3.0 software. A.R.I.A. does not include it: `aria voice
install` fetches it from PyPI onto your machine and talks to it as a
separate process.

For Echo devices see **[ALEXA.md](ALEXA.md)**: a skill whose endpoint is
`aria voice-gateway` — the one authenticated route a tunnel is ever
pointed at. `bin/aria alexa` walks through the setup and says what is
left.

## Wired in

| Project | What it is | How A.R.I.A. uses it |
|---|---|---|
| [anthropics/skills](https://github.com/anthropics/skills) | Official Agent Skills | Default skill source (`system/skill-sources.txt`) |
| [prompt-master](https://github.com/nidhinjs/prompt-master) | Turns rough asks into optimized prompts | Skill source — `use skill prompt-master` in chat, or assign it to an agent |
| [andrej-karpathy-skills](https://github.com/multica-ai/andrej-karpathy-skills) | Karpathy-derived coding discipline | Skill source; also worth appending its CLAUDE.md to a promoted project's PM |
| [marketingskills](https://github.com/coreyhaines31/marketingskills) | 53 marketing skills | Skill source — give the `scribe` or a project's market-researcher agent `skills: [copywriting, launch, seo-audit]` |
| [n8n](https://github.com/n8n-io/n8n) | Self-hosted workflow automation | **A.R.I.A.'s hands.** Name n8n webhook URLs (`aria settings set webhooks.morning-digest <url>`), then say "trigger morning-digest" in chat or `aria trigger deploy-site`. n8n's 400+ nodes (email, calendars, home automation, deploys) become things she can set in motion — only the flows you listed. |
| [uptime-kuma](https://github.com/louislam/uptime-kuma) | Self-hosted monitoring | Set `heartbeat_url` (`aria settings set heartbeat_url <url>`) to a Kuma *push* monitor; every successful auto-pipeline pass pings it, so you get alerted if A.R.I.A. stops running. |
| [OpenHands](https://github.com/OpenHands/openhands) | Autonomous AI coding agent | `aria handoff <slug>` generates `openhands.sh` in the project: Docker launch, workspace mounted, LLM pointed at your local smart tier, task seeded from requirements. Generated-not-executed — review before running. |
| [OmniRoute](https://github.com/cheaper-inference/OmniRoute) | Self-hosted AI gateway (1 endpoint, 1400+ models) | Any OpenAI-compatible server is a backend now: `aria settings set backends.omniroute http://localhost:20128`, its key in `ARIA_KEY_OMNIROUTE` (or `backend_keys.omniroute`), then e.g. `aria settings set deep omniroute/auto`. Note: routing to cloud providers leaves your machine — keep tiers local where privacy matters. |
| [colibri](https://github.com/JustVugg/colibri) | Tiny C engine that streams MoE experts from disk | Another way to run huge models on your 16GB/64GB box: `coli serve` exposes `/v1`, so `aria settings set backends.colibri http://localhost:8338` + `aria settings set deep colibri/<model>`. Candidate replacement for the llama.cpp deep preset if RAM gets tight. |
| [Soup](https://github.com/MakazhanAlpamys/Soup) | Fine-tune LLMs from one YAML | Two hooks: `soup serve` is OpenAI-compatible (add as a backend), and longer-term you can fine-tune a personal triage model on your own ledger history, export to GGUF, `ollama create`, and point `fast` at it. |
| [ponytail](https://github.com/DietrichGebert/ponytail) | "The smallest change that fully solves the task" — rules and skills for agents that write too much | **How much she writes.** The principle is built in — the `brevity` setting gives every call a two-line rule, a length and a stop, and the coder goes down its ladder before writing code. The skills themselves are an `engine-only` source: once installed, `ponytail` and `ponytail-review` are offered to the planner on every project (`output_skills`) and can be put on a task from its Team tab. Her rule is two lines, not ponytail's whole prompt: its [own benchmark on a small local model](https://github.com/DietrichGebert/ponytail/blob/main/benchmarks/results/2026-06-15-llama3.2-local.md) (llama3.2 through Ollama) found no stable reduction in what was written, and runs 10–15% slower for the longer prompt. That is also why the lengths here are enforced by the engine — a stop in tokens, edits instead of whole files — rather than left to an instruction. |
| [agent-skills](https://github.com/addyosmani/agent-skills) | 26 engineering workflows as skills (spec, plan, incremental implementation, test-driven development, review, simplification…) and five specialist agents (accessibility, code review, security, tests, web performance) | An `engine-only` skill source. The skills join the library the planner is offered from; `code-simplification` is one of the `output_skills`; the five agents join the agent library. |
| [graphify](https://github.com/Graphify-Labs/graphify) | A folder of code, docs and notes as a knowledge graph | **The brain map's vocabulary and file format** — see [The map, and graphify](#the-map-and-graphify). Export her map in its form; show a graph it made instead of hers. Not installed or run by her. |
| [ECC](https://github.com/affaan-m/ecc) | ~330 skills and ~70 specialist agents for coding harnesses | An `engine-only` skill source (`system/skill-sources.txt`): `aria install-skills` links its skills into `skills-library/` and its `agents/` folder becomes the **agent library**. Autopilot never loads them wholesale — for each project the planner is offered the specialists and skills that fit the goal (a Django project sees `django-reviewer` and `django-patterns`; a marketing one sees `seo-specialist`). For Claude Code itself, install it as a plugin: `/plugin marketplace add https://github.com/affaan-m/ECC`. |

## Documented — use alongside, not inside

- **[Proxmox VE](https://www.proxmox.com/en/products/proxmox-virtual-environment/overview) / [Coolify](https://github.com/coollabsio/coolify) / [homelab-1](https://github.com/orinocoz/homelab-1) / [awesome-selfhosted](https://github.com/awesome-selfhosted/awesome-selfhosted)** —
  the natural home for the full stack: one host (VM or Coolify project)
  running Ollama + A.R.I.A. + n8n + Uptime Kuma. A.R.I.A. itself stays a
  plain systemd service; nothing in it assumes a hypervisor. The
  awesome-selfhosted list and homelab-1 are seeded into the researcher
  agent as reference leads.
- **[awesome-tunneling](https://github.com/anderspitman/awesome-tunneling)** —
  for reaching A.R.I.A. from your phone. She binds 127.0.0.1 **on
  purpose** and has no auth layer, so never expose her with a public
  tunnel; use a private overlay (Tailscale/WireGuard class) and keep the
  LAN boundary. The one thing a public tunnel may point at is the voice
  gateway on port 8701, which is built for it ([ALEXA.md](ALEXA.md)).
- **[build-your-own-x](https://github.com/codecrafters-io/build-your-own-x)** —
  reference lead for the researcher agent: when a captured idea is
  "build my own …", the matching tutorial belongs in research.md.
- **[agent-reach](https://github.com/Panniantong/agent-reach)** — read-only
  CLI access to X/Reddit/YouTube/etc. Install it yourself
  (`~/.agent-reach/`) and use it from Claude Code sessions, where there's
  a real tool harness; A.R.I.A.'s local chat deliberately has no shell
  execution, so it is not auto-wired. Paste its output into `/review` or
  a capture when research needs gated sources.
- **[remotion](https://github.com/remotion-dev/remotion)** — videos in
  React. Fits the `content-ideas` lane: a promoted content project's PM
  (or CrewAI crew) can scaffold a Remotion project; not wired by default.
- **[TauricResearch](https://github.com/TauricResearch) (TradingAgents)** —
  multi-agent trading framework. Deliberately NOT integrated: wiring an
  autonomous pipeline to financial decisions is a different risk class.
  If you explore it, run it standalone, paper-trading only.

## The control model

Everything above follows one pattern: **a switch you flip, and a boundary
that holds whatever a model says.**

- She has no shell. Agents produce text and files; files land only inside
  their project, never over the approved requirements or her own records.
  The one thing she executes is a project's own tests, inside a sandbox
  with no network and nothing writable but a scratch copy.
- Programs are started by you, from the Run tab — never by chat, voice
  or autopilot.
- The web is read-only and stops at your local network.
- Git stays on `aria/autopilot`; nothing is forced; merging is yours.
- The vault is written only under `ARIA/`, and read only there unless
  you widen the map to your own notes (`brain_scope: vault`).
- Webhooks, backends, skills and agents are the ones you named.
- The server binds 127.0.0.1 and has no login — never expose it. It also
  refuses what a web page could send it from your own browser: a foreign
  Host (DNS rebinding), a request marked as coming from another site —
  another local port included, such as a project's own web app — and a
  POST with a foreign Origin. (`ARIA_ALLOWED_HOSTS=name,…` adds hostnames
  if you reach it through your own private proxy.) The only thing built
  to face the internet is `aria voice-gateway`.
- The human gate: nothing is executed without a plan you approved, a
  task she marks as yours to decide waits for your answer, and a voice
  can give neither.
