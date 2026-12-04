"""The map of A.R.I.A.'s Obsidian brain: the notes in the vault and what
connects them.

Stdlib only, no engine imports. It reads; the only things it ever writes
are the two files the owner asks for by name (the map as JSON, the map as
an Obsidian canvas), and those go under <vault>/ARIA/ like everything else
she writes.

What becomes a node
  a note           every .md file in scope — her own ARIA/ folder, or the
                   whole vault (read only)
  a tag            #tag in a note's text, or `tags:` in its properties
                   (the tags she files her own notes under — aria, note,
                   research, journal, project — say what kind of note it
                   is; they become its type, not a tag everything hangs on)
  an unwritten     a [[link]] to a note that does not exist yet (Obsidian
  note             draws these too)

What becomes a connection
  references               a [[wikilink]], ![[embed]] or [text](note.md)
                           from one note to another           EXTRACTED
  tagged                   a note carries a tag               EXTRACTED
  mentions                 a note names another note in its text without
                           linking it                         INFERRED
  semantically_similar_to  two notes that share their distinctive words
                           and are not linked                 INFERRED

The words — file_type, relation, the EXTRACTED / INFERRED / AMBIGUOUS
confidence on every connection, communities, the most-connected nodes — and
the file format (NetworkX node-link JSON: "nodes" and "links") are
graphify's (github.com/Graphify-Labs/graphify, Apache-2.0). So a graph that
graphify made of the same vault can be shown and asked about here, and the
map written by export_json() is in the form graphify's own tools read.
Nothing of graphify is imported or run: it is an optional tool the owner
may use beside this one.
"""

import datetime
import difflib
import heapq
import json
import math
import os
import re
import threading
import time
import unicodedata
import urllib.parse
from pathlib import Path

ROOT_FOLDER = "ARIA"                 # her own folder in the vault
SKIP_DIRS = {".obsidian", ".trash", ".git", ".github", "node_modules",
             "graphify-out", ".graphify", ".stfolder", ".stversions",
             "__pycache__"}
MAX_NOTES = 4000                     # more than this is not drawn anyway
MAX_READ = 400_000                   # bytes read of one note
MAX_GRAPH_FILE = 80_000_000          # a graphify graph bigger than this
SCHEMA_VERSION = 1                   # graphify's graph.json schema
SCORES = {"EXTRACTED": 1.0, "INFERRED": 0.55, "AMBIGUOUS": 0.2}
GRAPHIFY_PLACES = ("graphify-out/graph.json", "ARIA/graphify-out/graph.json")
# what aria_brain files a note under, and what that makes the note
HER_TAGS = ("project", "research", "journal", "note")
# the folders she files loose notes in (aria_brain.py); any other folder of
# hers is a project's, named after its slug
HER_FOLDERS = {"notes": "note", "research": "research", "journal": "journal"}
# how far one step along a connection is, for the shortest way between two
# notes: a written link is the nearest thing, a shared tag the loosest
STEP = {"references": 1.0, "mentions": 1.25, "semantically_similar_to": 1.6,
        "tagged": 1.75}

FRESH = 2.0                          # seconds a map is used unchecked

_LOCK = threading.Lock()
_CACHE = {}                          # (vault, scope) -> {"sig", "graph"}
_BUILDING = set()                    # maps being made in the background


class GraphError(ValueError):
    """The vault cannot be mapped; the message says what to fix."""


# ---------------------------------------------------------------- reading

def normalize_id(text):
    """An id in graphify's form: caseless, word characters and "_" only."""
    cur = str(text)
    if cur.isascii():
        cur = cur.lower()
    else:
        for _ in range(6):
            nxt = unicodedata.normalize("NFKC", cur.casefold())
            if nxt == cur:
                break
            cur = nxt
    return re.sub(r"_+", "_", re.sub(r"[^\w]+", "_", cur)).strip("_")


def _norm_label(label):
    flat = unicodedata.normalize("NFKD", str(label))
    return "".join(c for c in flat if not unicodedata.combining(c)).lower()


def _scope_root(vault, scope):
    vault = Path(vault)
    return vault / ROOT_FOLDER if scope != "vault" else vault


def _walk(root):
    """Every note under `root` as (relative posix path, DirEntry), in a
    stable order — stat only, nothing is read."""
    out, stack = [], [Path(root)]
    while stack:
        here = stack.pop()
        try:
            entries = sorted(os.scandir(here), key=lambda e: e.name.lower())
        except OSError:
            continue
        for e in entries:
            try:
                if e.is_dir(follow_symlinks=False):
                    if e.name not in SKIP_DIRS and not e.name.startswith("."):
                        stack.append(Path(e.path))
                elif e.name.lower().endswith(".md") \
                        and e.is_file(follow_symlinks=False):
                    out.append(e)
            except OSError:
                continue
    return sorted(out, key=lambda e: e.path.lower())


def signature(vault, scope):
    """What the map was made from: it is made again when this changes."""
    root = _scope_root(vault, scope)
    count, newest, size = 0, 0.0, 0
    for e in _walk(root):
        try:
            st = e.stat(follow_symlinks=False)
        except OSError:
            continue
        count += 1
        newest = max(newest, st.st_mtime)
        size += st.st_size
    return [str(root), count, round(newest, 3), size]


def _properties(text):
    """(properties, body, lines the properties took) of one note."""
    lines = text.split("\n")
    if not lines or lines[0].strip() != "---":
        return {}, text, 0
    end = next((i for i in range(1, min(len(lines), 400))
                if lines[i].strip() in ("---", "...")), None)
    if end is None:
        return {}, text, 0
    props, key = {}, None
    for line in lines[1:end]:
        m = re.match(r"^([A-Za-z_][\w -]*?)\s*:\s*(.*)$", line)
        if m:
            key, val = m.group(1).strip().lower(), m.group(2).strip()
            if val.startswith("[") and val.endswith("]"):
                props[key] = [v.strip(" \"'") for v in val[1:-1].split(",")
                              if v.strip(" \"'")]
            elif val == "":
                props[key] = []
            else:
                props[key] = val.strip("\"'")
        elif key is not None:
            m = re.match(r"^\s*-\s+(.*)$", line)
            if m:
                if not isinstance(props.get(key), list):
                    props[key] = []
                props[key].append(m.group(1).strip(" \"'"))
    return props, "\n".join(lines[end + 1:]), end + 1


def _listed(value):
    """A property that holds a list of single words (tags)."""
    if isinstance(value, list):
        return [str(v) for v in value]
    return [v for v in re.split(r"[,\s]+", str(value or "")) if v]


def _phrases(value):
    """A property that holds a list of phrases (aliases)."""
    if isinstance(value, list):
        return [str(v).strip() for v in value if str(v).strip()]
    return [v.strip() for v in str(value or "").split(",") if v.strip()]


_FENCE = re.compile(r"^(```|~~~).*?^\1[^\n]*$", re.M | re.S)
_WIKI = re.compile(r"(!?)\[\[([^\[\]|\n]+?)(?:\|[^\[\]\n]*)?\]\]")
_MDLINK = re.compile(r"(?<!!)\[[^\]\n]*\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")
_TAG = re.compile(r"(?<![\w/&#])#([A-Za-z][\w/-]*)")
_WORD = re.compile(r"[a-z][a-z0-9']{2,}")
_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}(?:[ T_-]\d{2,4})?\s*")
STOP = set("""the and for that this with from have has had are was were been
not but you your all can will would could should what when where which who
how why its it's into about than then them they their there here also more
most some such only other over under very just each any may might must one
two three use used using make made does did doing done get got out per via
our ours his her she him himself herself itself these those while still yet
too own same new now next last first need needs note notes file files link
links see page pages todo done because before after between both few many
much like well back even every being tell know think want please thank
thanks give show find say said says look going anything something everything
really actually again around had've i'm i've don't doesn't didn't can't
won't isn't aren't what's that's there's let's lets got have've""".split())


def _stem(w):
    """A word without its ending — crude, and only ever compared with
    other words cut the same way."""
    if len(w) > 4 and w.endswith("ies"):
        w = w[:-3] + "y"
    elif len(w) > 4 and w.endswith("es") and w[-3] in "sxzh":
        w = w[:-2]
    elif len(w) > 3 and w.endswith("s") and not w.endswith(("ss", "us", "is")):
        w = w[:-1]
    if len(w) > 5 and w.endswith("ing"):
        w = w[:-3]
    elif len(w) > 4 and w.endswith("ed"):
        w = w[:-2]
    if len(w) > 4 and w.endswith("e"):
        w = w[:-1]
    return w


def _stems(text):
    """The telling words of a piece of text, cut to their stems."""
    return [_stem(w) for w in _WORD.findall(text) if w not in STOP]


def _strip_code(body):
    """The text without code, line numbers unchanged: a [[link]] or #tag
    inside a code block is not one."""
    body = _FENCE.sub(lambda m: "\n" * m.group(0).count("\n"), body)
    return re.sub(r"`[^`\n]*`", " ", body)


def _read_note(vault, rel, entry):
    try:
        with open(entry.path, "rb") as fh:
            raw = fh.read(MAX_READ)
        st = entry.stat(follow_symlinks=False)
    except OSError:
        return None
    text = raw.decode("utf-8", "replace").replace("\r\n", "\n")
    props, body, offset = _properties(text)
    plain = _strip_code(body)
    stem = Path(rel).stem
    heading = re.search(r"^#\s+(.+?)\s*#*\s*$", plain, re.M)
    title = str(props.get("title") or "").strip() \
        or (heading.group(1).strip() if heading else "")
    line_of = lambda pos: plain.count("\n", 0, pos) + offset + 1
    links = []
    for m in _WIKI.finditer(plain):
        target = re.split(r"[#^]", m.group(2), maxsplit=1)[0].strip()
        if target:
            links.append((target, line_of(m.start()),
                          "embed" if m.group(1) else "link"))
    for m in _MDLINK.finditer(plain):
        target = m.group(1)
        if re.match(r"[a-zA-Z][a-zA-Z0-9+.-]*:", target) \
                or target.startswith("#"):
            continue                              # a web address, an anchor
        target = urllib.parse.unquote(target.split("#", 1)[0]).strip()
        if target and (target.lower().endswith(".md")
                       or "." not in Path(target).name):
            links.append((target, line_of(m.start()), "link"))
    tags = [t.lstrip("#").strip().strip("/").lower() for t in
            _listed(props.get("tags")) + _listed(props.get("tag"))]
    slug = str(props.get("aria-slug") or "").strip().lower()
    kind_of = ""
    parts = Path(rel).parts
    folder = parts[1].lower() if len(parts) > 2 \
        and parts[0] == ROOT_FOLDER else ""
    if "aria" in tags:
        # one of her own: what she filed it under is its type
        kind_of = next((t for t in HER_TAGS if t in tags),
                       "document" if slug else "note")
        tags = [t for t in tags if t != "aria" and t not in HER_TAGS
                and t != slug]
    elif folder in HER_FOLDERS:
        kind_of = HER_FOLDERS[folder]       # hers by where it is filed
    elif folder:
        # A paper of one of her projects, mirrored as the pipeline wrote
        # it: its own properties (slug:, type:), no tag of hers —
        # ARIA/<slug>/<slug>-research.md and the like.
        slug = slug or str(props.get("slug") or "").strip().lower() or folder
        kind_of = "document"
    tags += [m.group(1) for m in _TAG.finditer(
        re.sub(r"^#{1,6}\s.*$", "", plain, flags=re.M))]
    seen, clean = set(), []
    for t in tags:
        t = t.strip("/").lower()
        if t and t not in seen:
            seen.add(t)
            clean.append(t)
    # the words of the note, for finding a name said in passing and what
    # the note is about: without the targets of its links (a link is a
    # connection already, and its words are another note's name)
    said = _WIKI.sub(" ", plain)
    said = _MDLINK.sub(lambda m: m.group(0)[:m.group(0).index("](")], said)
    flat = re.sub(r"[-_/]+", " ", said.lower())
    prose = re.sub(r"\s+", " ", re.sub(
        r"^#{1,6}\s.*$|!?\[\[|\]\]|[*_>`|]", " ", plain, flags=re.M)).strip()
    return {
        "rel": rel, "stem": stem, "title": title,
        "aliases": _phrases(props.get("aliases"))
        + _phrases(props.get("alias")),
        "tags": clean, "links": links, "flat": flat,
        "words": len(re.findall(r"\w+", plain)),
        "excerpt": prose[:240],
        "mtime": st.st_mtime,
        "slug": slug, "type": kind_of,
    }


# ------------------------------------------------------------- the graph

def _names(note):
    """What a note is called in running text: its file name, its title,
    its aliases — without a leading date, hyphens as spaces."""
    out = []
    for raw in [note["stem"], note["title"]] + note["aliases"]:
        name = " ".join(re.sub(r"[-_/]+", " ", _DATE.sub(
            "", str(raw)).lower()).split())
        if name and name not in out:
            out.append(name)
    return out


def _terms(note):
    """The words a note is about, with how often — the words of its name
    count three times. (Not its tags: a shared tag is a connection of its
    own.)"""
    counts = {}
    head = " ".join([note["stem"], note["title"]]).lower()
    # (one of a project's documents is named after the project and the
    # kind of document — "garden-sensors-research" — which says nothing
    # about what is in it)
    for w in _stems(re.sub(r"[-_/]+", " ", head)):
        counts[w] = counts.get(w, 0) + (1 if note["type"] == "document"
                                        else 3)
    for w in _stems(note["flat"][:60000]):
        counts[w] = counts.get(w, 0) + 1
    return counts


def _louvain(ids, weights):
    """Communities by modularity (Louvain, one level of local moving
    repeated on the merged graph). Deterministic: nodes in id order, ties
    to the smaller community. `weights` is {(a, b): w} with a < b."""
    members = {i: [i] for i in ids}
    adj = {i: {} for i in ids}
    for (a, b), w in weights.items():
        if a in adj and b in adj and a != b:
            adj[a][b] = adj[a].get(b, 0.0) + w
            adj[b][a] = adj[b].get(a, 0.0) + w
    total = sum(sum(n.values()) for n in adj.values()) / 2.0
    if total <= 0:
        return {i: n for n, i in enumerate(sorted(ids))}
    loops = {i: 0.0 for i in ids}
    for _ in range(12):
        nodes = sorted(adj)
        comm = {n: n for n in nodes}
        degree = {n: sum(adj[n].values()) + 2 * loops[n] for n in nodes}
        tot = dict(degree)
        moved_any = False
        for _ in range(24):
            moved = False
            for n in nodes:
                here = comm[n]
                links = {}
                for m, w in adj[n].items():
                    links[comm[m]] = links.get(comm[m], 0.0) + w
                tot[here] -= degree[n]
                best, gain = here, links.get(here, 0.0) \
                    - tot[here] * degree[n] / (2 * total)
                for c in sorted(links):
                    g = links[c] - tot[c] * degree[n] / (2 * total)
                    if g > gain + 1e-12:
                        best, gain = c, g
                tot[best] += degree[n]
                if best != here:
                    comm[n] = best
                    moved = moved_any = True
            if not moved:
                break
        if not moved_any:
            break
        merged, nadj, nloops = {}, {}, {}
        for n in nodes:
            merged.setdefault(comm[n], []).extend(members[n])
        for n in nodes:
            c = comm[n]
            nadj.setdefault(c, {})
            nloops[c] = nloops.get(c, 0.0) + loops[n]
            for m, w in adj[n].items():
                d = comm[m]
                if d == c:
                    nloops[c] += w / 2.0
                else:
                    nadj[c][d] = nadj[c].get(d, 0.0) + w
        members, adj, loops = merged, nadj, nloops
    out = {}
    order = sorted(members.values(), key=lambda g: (-len(g), min(g)))
    for n, group in enumerate(order):
        for i in group:
            out[i] = n
    return out


def build(vault, scope="aria", similar=True):
    """Read the vault and return its map: {"directed", "multigraph",
    "graph", "nodes", "links"} in graphify's node-link form."""
    vault = Path(vault)
    scope = "vault" if scope == "vault" else "aria"
    root = _scope_root(vault, scope)
    entries = _walk(root) if root.is_dir() else []
    truncated = max(0, len(entries) - MAX_NOTES)
    notes = []
    for e in entries[:MAX_NOTES]:
        rel = Path(e.path).relative_to(vault).as_posix()
        note = _read_note(vault, rel, e)
        if note:
            notes.append(note)

    # ---- ids, and how a link's words find their note
    used, nodes, by_path, by_name, by_alias = set(), {}, {}, {}, {}

    def fresh(base):
        nid, n = base or "note", 2
        while nid in used:
            nid, n = f"{base}_{n}", n + 1
        used.add(nid)
        return nid

    for note in notes:
        note["id"] = fresh(normalize_id(note["rel"][:-3]))
        by_path[note["rel"][:-3].lower()] = note["id"]
        by_name.setdefault(note["stem"].lower(), []).append(note)
        for a in note["aliases"]:
            by_alias.setdefault(a.lower(), note["id"])
    # notes of the vault that are outside what is being read: a link to
    # one still lands on it (by name only — it is not opened)
    outside_path, outside_name = {}, {}
    if scope == "aria" and vault.is_dir():
        for e in _walk(vault)[:MAX_NOTES * 3]:
            rel = Path(e.path).relative_to(vault).as_posix()
            if rel[:-3].lower() not in by_path:
                outside_path[rel[:-3].lower()] = rel
                outside_name.setdefault(Path(rel).stem.lower(), []).append(rel)

    def nearest(cands, src, key):
        folder = str(Path(src).parent).lower()
        return sorted(cands, key=lambda c: (
            str(Path(key(c)).parent).lower() != folder,
            key(c).count("/"), key(c).lower()))[0]

    def resolve(target, src):
        """('note', id) | ('outside', rel) | ('missing', name)."""
        t = target.replace("\\", "/").strip()
        if t.lower().endswith(".md"):
            t = t[:-3]
        if t.startswith(("./", "../")):
            t = os.path.normpath(os.path.join(
                str(Path(src).parent), t)).replace("\\", "/")
        low = t.lower().strip("/")
        here = (str(Path(src).parent).lower() + "/" + low).lstrip("./")
        for key in (low, here):
            if key in by_path:
                return "note", by_path[key]
        base = low.rsplit("/", 1)[-1]
        if base in by_name:
            return "note", nearest(by_name[base], src,
                                   lambda n: n["rel"])["id"]
        if low in by_alias:
            return "note", by_alias[low]
        for key in (low, here):
            if key in outside_path:
                return "outside", outside_path[key]
        if base in outside_name:
            return "outside", nearest(outside_name[base], src, lambda r: r)
        return "missing", t.rsplit("/", 1)[-1].strip() or t

    for note in notes:
        nodes[note["id"]] = {
            "id": note["id"], "label": note["stem"],
            "norm_label": _norm_label(note["stem"]),
            "file_type": "document", "kind": "note",
            "source_file": note["rel"], "source_location": "L1",
            "title": note["title"], "tags": note["tags"],
            "words": note["words"], "excerpt": note["excerpt"],
            "modified": datetime.datetime.fromtimestamp(
                note["mtime"]).isoformat(timespec="minutes"),
        }
        for key in ("aliases", "type", "slug"):
            if note[key]:
                nodes[note["id"]][key] = note[key]

    links, seen = [], {}

    def connect(a, b, relation, confidence, score, src, line, weight=1.0):
        if a == b:
            return
        key = (a, b, relation)
        if key in seen:
            seen[key]["weight"] = round(seen[key]["weight"] + weight, 3)
            return
        seen[key] = {"source": a, "target": b, "relation": relation,
                     "confidence": confidence,
                     "confidence_score": round(score, 3),
                     "source_file": src, "source_location": f"L{line}",
                     "weight": weight}
        links.append(seen[key])

    # ---- what is written down: links and tags
    side = {}                                  # outside / missing -> id
    linked = set()                             # pairs of notes that link
    for note in notes:
        for target, line, how in note["links"]:
            kind, hit = resolve(target, note["rel"])
            if kind == "note":
                dest = hit
            else:
                dest = side.get((kind, hit.lower()))
                if dest is None:
                    if kind == "outside":
                        dest = fresh(normalize_id(hit[:-3]))
                        nodes[dest] = {
                            "id": dest, "label": Path(hit).stem,
                            "norm_label": _norm_label(Path(hit).stem),
                            "file_type": "document", "kind": "outside",
                            "source_file": hit, "source_location": "L1"}
                    else:
                        dest = fresh("missing_" + normalize_id(hit))
                        nodes[dest] = {
                            "id": dest, "label": hit,
                            "norm_label": _norm_label(hit),
                            "file_type": "concept", "kind": "missing",
                            "source_file": note["rel"],
                            "source_location": f"L{line}"}
                    side[(kind, hit.lower())] = dest
            connect(note["id"], dest, "references", "EXTRACTED", 1.0,
                    note["rel"], line)
            linked.add(frozenset((note["id"], dest)))
    # a tag nearly every note carries says nothing about any of them
    carried = {}
    for note in notes:
        for t in note["tags"]:
            carried[t] = carried.get(t, 0) + 1
    common = sorted(t for t, n in carried.items()
                    if len(notes) > 5 and n > 0.6 * len(notes))
    for note in notes:
        for t in note["tags"]:
            if t in common:
                continue
            tid = side.get(("tag", t))
            if tid is None:
                tid = fresh("tag_" + normalize_id(t))
                nodes[tid] = {"id": tid, "label": "#" + t,
                              "norm_label": _norm_label("#" + t),
                              "file_type": "concept", "kind": "tag",
                              "source_file": note["rel"],
                              "source_location": "L1"}
                side[("tag", t)] = tid
            connect(note["id"], tid, "tagged", "EXTRACTED", 1.0,
                    note["rel"], 1, weight=0.5)

    # ---- what is only implied: a note named in another's text
    index = {}                                  # word -> notes holding it
    for n, note in enumerate(notes):
        for w in set(_WORD.findall(note["flat"])):
            index.setdefault(w, set()).add(n)
    for note in notes:
        for name in _names(note):
            words = [w for w in _WORD.findall(name) if w not in STOP]
            if not words:
                continue
            if len(name.split()) < 2:
                # one word: only when it is long and names little else
                if len(name) < 6 or len(index.get(words[0], ())) \
                        > max(3, 0.15 * len(notes)):
                    continue
            elif len(name) < 8:
                continue
            cands = None
            for w in sorted(words, key=lambda w: len(index.get(w, ()))):
                cands = index.get(w, set()) if cands is None \
                    else cands & index.get(w, set())
                if not cands:
                    break
            if not cands:
                continue
            pattern = re.compile(r"(?<!\w)" + re.escape(name) + r"(?!\w)")
            for n in sorted(cands):
                other = notes[n]
                if other["id"] == note["id"] or frozenset(
                        (other["id"], note["id"])) in linked:
                    continue
                m = pattern.search(other["flat"])
                if m:
                    connect(other["id"], note["id"], "mentions", "INFERRED",
                            0.75, other["rel"],
                            other["flat"].count("\n", 0, m.start()) + 1,
                            weight=0.75)
                    linked.add(frozenset((other["id"], note["id"])))

    # ---- what each note is about: its most telling words (kept for
    # finding the notes that bear on a question; never written out)
    counts = [_terms(note) for note in notes]
    df = {}
    for c in counts:
        for w in c:
            df[w] = df.get(w, 0) + 1
    weigh = lambda w, k: (1 + math.log(k)) * math.log(1 + len(notes) / df[w])
    for note, c in zip(notes, counts):
        nodes[note["id"]]["_terms"] = [w for _, w in sorted(
            ((weigh(w, k), w) for w, k in c.items()), reverse=True)[:30]]

    # ---- and two notes about the same thing that never met
    if similar and len(notes) > 2:
        # a word in one note only connects nothing; one in a great many
        # says nothing
        shared = min(150, max(2, 0.5 * len(notes)))
        vectors, posting = [], {}
        for n, c in enumerate(counts):
            scored = sorted((weigh(w, k), w) for w, k in c.items()
                            if 1 < df[w] <= shared)[-24:]
            norm = math.sqrt(sum(s * s for s, _ in scored)) or 1.0
            vec = {w: s / norm for s, w in scored}
            vectors.append(vec)
            for w in vec:
                posting.setdefault(w, []).append(n)
        for n, vec in enumerate(vectors):
            scores = {}
            for w, s in vec.items():
                for m in posting[w]:
                    if m > n:
                        scores[m] = scores.get(m, 0.0) + s * vectors[m][w]
            for m, s in sorted(scores.items(), key=lambda x: (-x[1], x[0]))[:3]:
                a, b = notes[n]["id"], notes[m]["id"]
                if notes[n]["slug"] and notes[n]["slug"] == notes[m]["slug"]:
                    continue        # one project's papers: its hub joins them
                if s >= 0.33 and frozenset((a, b)) not in linked:
                    connect(a, b, "semantically_similar_to", "INFERRED",
                            min(0.95, s), notes[n]["rel"], 1,
                            weight=round(min(0.95, s), 3))

    # ---- who belongs together, and how connected each one is
    weights = {}
    for link in links:
        a, b = sorted((link["source"], link["target"]))
        weights[(a, b)] = weights.get((a, b), 0.0) + link["weight"]
    comm = _louvain(sorted(nodes), weights)
    degree = {i: 0 for i in nodes}
    for link in links:
        degree[link["source"]] += 1
        degree[link["target"]] += 1
    groups = {}
    for i, c in comm.items():
        groups.setdefault(c, []).append(i)
    names = {}
    for c, group in groups.items():
        real = [i for i in group if nodes[i]["kind"] != "tag"] or group
        top = max(real, key=lambda i: (degree[i], -len(nodes[i]["label"]),
                                       i))
        names[c] = _DATE.sub("", nodes[top]["label"]) or nodes[top]["label"]
    for i, node in nodes.items():
        node["community"] = comm[i]
        node["community_name"] = names[comm[i]]
        node["degree"] = degree[i]
    return {
        "directed": False, "multigraph": False,
        "graph": {"schema_version": SCHEMA_VERSION, "built_by": "aria",
                  "scope": scope, "root": str(root),
                  "built_at": datetime.datetime.now().isoformat(
                      timespec="seconds"),
                  "common_tags": common, "truncated": truncated,
                  "hyperedges": []},
        "nodes": [nodes[i] for i in sorted(nodes)],
        "links": sorted(links, key=lambda l: (l["source"], l["target"],
                                              l["relation"])),
        "hyperedges": [],
    }


def load(vault, scope="aria", force=False):
    """The map of the vault, made again only when a note changed."""
    vault = str(Path(os.path.expanduser(str(vault))))
    if not Path(vault).is_dir():
        raise GraphError(f"Obsidian vault not found: {vault}")
    scope = "vault" if scope == "vault" else "aria"
    with _LOCK:
        kept = _CACHE.get((vault, scope))
        if kept and not force and time.time() - kept["checked"] < FRESH:
            return kept["graph"]
    sig = signature(vault, scope)
    with _LOCK:
        kept = _CACHE.get((vault, scope))
        if kept and kept["sig"] == sig and not force:
            kept["checked"] = time.time()
            return kept["graph"]
    graph = _prepare(build(vault, scope))
    with _LOCK:
        _CACHE[(vault, scope)] = {"sig": sig, "graph": graph,
                                  "checked": time.time()}
    return graph


def peek(vault, scope="aria"):
    """The map if it is in memory — current or not — without making
    anyone wait for it: when it is out of date, or not made yet, it is
    made in the background for the next time. (A chat reply must not wait
    for a vault to be read.)"""
    vault = str(Path(os.path.expanduser(str(vault))))
    scope = "vault" if scope == "vault" else "aria"
    key = (vault, scope)
    with _LOCK:
        kept = _CACHE.get(key)
        if kept and time.time() - kept["checked"] < FRESH:
            return kept["graph"]
    if not Path(vault).is_dir():
        return None
    sig = signature(vault, scope)
    with _LOCK:
        kept = _CACHE.get(key)
        if kept and kept["sig"] == sig:
            kept["checked"] = time.time()
            return kept["graph"]
        if key in _BUILDING:
            return kept["graph"] if kept else None
        _BUILDING.add(key)

    def work():
        try:
            load(vault, scope, force=True)
        except Exception:
            pass
        finally:
            with _LOCK:
                _BUILDING.discard(key)

    threading.Thread(target=work, daemon=True).start()
    return kept["graph"] if kept else None


# ---------------------------------------------------- graphify's own graph

def graphify_file(vault):
    """A graph that graphify made of this vault, if there is one:
    {"path", "nodes", "links", "built"} — or None."""
    for place in GRAPHIFY_PLACES:
        f = Path(vault) / place
        try:
            if f.is_file() and 2 < f.stat().st_size <= MAX_GRAPH_FILE:
                return {"path": str(f), "size": f.stat().st_size,
                        "built": datetime.datetime.fromtimestamp(
                            f.stat().st_mtime).isoformat(timespec="minutes")}
        except OSError:
            continue
    return None


def load_json(path):
    """read_json(), kept until the file changes."""
    path = str(path)
    try:
        st = os.stat(path)
    except OSError as exc:
        raise GraphError(f"cannot read {path}: {exc}")
    sig = [st.st_mtime, st.st_size]
    with _LOCK:
        kept = _CACHE.get(("file", path))
        if kept and kept["sig"] == sig:
            return kept["graph"]
    graph = read_json(path)
    with _LOCK:
        _CACHE[("file", path)] = {"sig": sig, "graph": graph,
                                  "checked": time.time()}
    return graph


def read_json(path):
    """A graph in graphify's node-link form, as this module works with
    it. Accepts "links" or "edges", ids of any type, and nodes without a
    label; anything else in the file is left alone."""
    path = Path(path)
    try:
        if path.stat().st_size > MAX_GRAPH_FILE:
            raise GraphError(f"{path.name} is too large to show here")
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise GraphError(f"cannot read {path}: {exc}")
    if not isinstance(data, dict) or not isinstance(data.get("nodes"), list):
        raise GraphError(f"{path.name} is not a graph (no list of nodes)")
    rows = data.get("links") if isinstance(data.get("links"), list) \
        else data.get("edges") if isinstance(data.get("edges"), list) else []
    nodes, ids = [], set()
    for n in data["nodes"]:
        if not isinstance(n, dict) or n.get("id") is None:
            continue
        nid = str(n["id"])
        if nid in ids:
            continue
        ids.add(nid)
        label = str(n.get("label") or n.get("name") or nid)
        kind = str(n.get("file_type") or "concept")
        nodes.append({
            **{k: v for k, v in n.items() if k not in ("id", "label")},
            "id": nid, "label": label, "norm_label": _norm_label(label),
            "file_type": kind,
            "kind": str(n.get("kind") or
                        ("note" if kind in ("document", "paper") else kind)),
            "source_file": str(n.get("source_file") or ""),
        })
    links = []
    for l in rows:
        if not isinstance(l, dict):
            continue
        a, b = str(l.get("source")), str(l.get("target"))
        if a in ids and b in ids and a != b:
            conf = str(l.get("confidence") or "EXTRACTED").upper()
            links.append({
                **l, "source": a, "target": b,
                "relation": str(l.get("relation") or "related_to"),
                "confidence": conf if conf in SCORES else "AMBIGUOUS",
                "confidence_score": l.get("confidence_score",
                                          SCORES.get(conf, 0.2)),
                "weight": l.get("weight", 1.0)})
    meta = data.get("graph") if isinstance(data.get("graph"), dict) else {}
    graph = {"directed": bool(data.get("directed")), "multigraph": False,
             "graph": {**meta, "built_by": meta.get("built_by", "graphify"),
                       "file": str(path)},
             "nodes": nodes, "links": links, "hyperedges": []}
    if any(n.get("community") is None for n in nodes):
        weights = {}
        for l in links:
            a, b = sorted((l["source"], l["target"]))
            weights[(a, b)] = weights.get((a, b), 0.0) + 1.0
        comm = _louvain(sorted(ids), weights)
        for n in nodes:
            n["community"] = comm[n["id"]]
    return _prepare(graph)


def export_json(graph):
    """The map as graphify writes one: node-link JSON, every node with its
    label, file_type, source_file, source_location and community, every
    link with its relation and confidence. (Read by `graphify explain`,
    `graphify path` and `graphify export html` with --graph.)"""
    keep = lambda d: {k: v for k, v in d.items() if not k.startswith("_")}
    lead = lambda d, first: {**{k: d[k] for k in first if k in d},
                             **{k: d[k] for k in sorted(d) if k not in first}}
    return json.dumps({
        "directed": bool(graph.get("directed")), "multigraph": False,
        "graph": {k: v for k, v in graph["graph"].items()
                  if k not in ("file",)},
        "nodes": [lead(keep(n), ("id", "label")) for n in graph["nodes"]],
        "links": [lead(keep(l), ("source", "target", "relation"))
                  for l in graph["links"]],
        "hyperedges": [],
    }, ensure_ascii=False, indent=1) + "\n"


# --------------------------------------------------------------- asking

def _prepare(graph):
    """Indexes used by every question; kept under "_" keys, which are
    never written out."""
    by_id = {n["id"]: n for n in graph["nodes"]}
    near = {i: [] for i in by_id}
    for l in graph["links"]:
        near[l["source"]].append((l["target"], l, True))
        near[l["target"]].append((l["source"], l, False))
    for n in graph["nodes"]:
        n["degree"] = len(near[n["id"]])
        # how many notes it is connected to — a tag is not a note
        n["_ties"] = len({o for o, _, _ in near[n["id"]]
                          if by_id[o]["kind"] != "tag"})
        # … and how many of those are written down, not worked out
        n["_written"] = len({o for o, l, _ in near[n["id"]]
                             if by_id[o]["kind"] != "tag"
                             and l["confidence"] == "EXTRACTED"})
        n.setdefault("community", 0)
    graph["_by_id"], graph["_near"] = by_id, near
    return graph


def plain_name(label):
    """A note's name the way it is said: without the date it is filed
    under."""
    return _DATE.sub("", str(label)).strip() or str(label)


def find(graph, text, kinds=None):
    """The node a person means by `text`: its exact name, title, alias or
    name without the date; then a name that begins with those words or
    holds them all; then, for more than a few letters, a name that begins
    with or contains the text, or the closest spelling. None when nothing
    is close — a guess here would answer about the wrong note."""
    want = " ".join(re.sub(r"[-_/#]+", " ", _norm_label(text)).split())
    if not want:
        return None
    rows = [n for n in graph["nodes"] if not kinds or n["kind"] in kinds]

    def names(n):
        out = [n["label"], n.get("title") or ""] + list(n.get("aliases") or [])
        out.append(plain_name(n["label"]))
        return [" ".join(re.sub(r"[-_/#]+", " ", _norm_label(x)).split())
                for x in out if x]

    best = lambda hits: max(hits, key=lambda n: (
        n["kind"] == "note", n.get("degree", 0), -len(n["label"])))
    named = [(n, names(n)) for n in rows]
    words = want.split()
    tests = [lambda x: x == want]
    if any(len(w) > 2 and w not in STOP for w in words):
        # (words like "the" or "my" are part of many names and mean none)
        tests += [lambda x: x.split()[:len(words)] == words,
                  lambda x: all(w in x.split() for w in words)]
    else:
        hits = [n for n, ns in named if want in ns]
        return best(hits) if hits else None
    if len(want) >= 4:
        tests.append(lambda x: x.startswith(want))
    if len(want) >= 5:
        tests.append(lambda x: want in x)
    for test in tests:
        hits = [n for n, ns in named if any(test(x) for x in ns)]
        if hits:
            return best(hits)
    if len(want) < 5:
        return None
    pool = {x: n for n, ns in named for x in ns}
    close = difflib.get_close_matches(want, list(pool), n=1, cutoff=0.78)
    return pool[close[0]] if close else None


def explain(graph, node_id):
    """One node and everything it touches, grouped by how."""
    node = graph["_by_id"].get(node_id)
    if node is None:
        return None
    groups = {}
    for other, link, out in graph["_near"][node_id]:
        o = graph["_by_id"][other]
        key = (link["relation"], out)
        groups.setdefault(key, []).append({
            "id": other, "label": o["label"], "kind": o["kind"],
            "community": o.get("community", 0),
            "confidence": link["confidence"],
            "where": link.get("source_location", "")})
    order = ["references", "mentions", "tagged", "semantically_similar_to"]
    rows = []
    for (relation, out), items in sorted(
            groups.items(), key=lambda kv: (
                order.index(kv[0][0]) if kv[0][0] in order else 9,
                kv[0][0], not kv[0][1])):
        rows.append({"relation": relation, "out": out,
                     "says": _relation_says(relation, out, graph),
                     "items": sorted(items, key=lambda i: i["label"].lower())})
    return {"node": {k: v for k, v in node.items() if not k.startswith("_")},
            "groups": rows}


def _relation_says(relation, out, graph):
    plain = {
        ("references", True): "links to",
        ("references", False): "linked from",
        ("mentions", True): "mentions, without a link",
        ("mentions", False): "mentioned, without a link, in",
        ("tagged", True): "tagged",
        ("tagged", False): "notes with this tag",
        ("semantically_similar_to", True): "about the same things as",
        ("semantically_similar_to", False): "about the same things as",
    }
    if (relation, out) in plain:
        return plain[(relation, out)]
    words = relation.replace("_", " ")
    return words if out or not graph.get("directed") else words + " (from)"


def _step(link):
    """How far one step along this connection is."""
    return STEP.get(link["relation"]) or \
        {"EXTRACTED": 1.0, "INFERRED": 1.5}.get(link["confidence"], 2.0)


def path(graph, a, b):
    """The nearest way from one node to another, as the nodes it passes
    with the connection that leads to each — or [] when there is none.
    Written links count as nearer than implied connections, and a shared
    tag as the loosest of all, so the way that is found is the one a
    person would follow."""
    by_id, near = graph["_by_id"], graph["_near"]
    if a not in by_id or b not in by_id:
        return []
    best, prev, heap, n = {a: 0.0}, {a: None}, [(0.0, 0, a)], 0
    while heap:
        d, _, here = heapq.heappop(heap)
        if here == b:
            break
        if d > best.get(here, 1e18):
            continue
        for other, link, out in near[here]:
            nd = d + _step(link)
            if nd < best.get(other, 1e18) - 1e-9:
                best[other], prev[other] = nd, (here, link, out)
                n += 1
                heapq.heappush(heap, (nd, n, other))
    if b not in prev:
        return []
    steps, cur = [], b
    while cur is not None:
        hop = prev[cur]
        steps.append({
            "id": cur, "label": by_id[cur]["label"],
            "kind": by_id[cur]["kind"],
            "via": None if hop is None else {
                "relation": hop[1]["relation"], "out": hop[2],
                "confidence": hop[1]["confidence"],
                "says": _relation_says(hop[1]["relation"], hop[2], graph)}})
        cur = hop[0] if hop else None
    return steps[::-1]


def summary(graph, top=8):
    """The map in numbers and names: how much there is, the most connected
    notes, the groups, the connections that cross between groups, and the
    notes no link leads to or from (a shared tag, or looking alike, is not
    a link)."""
    nodes, links = graph["nodes"], graph["links"]
    by_id = graph["_by_id"]
    kinds = {}
    for n in nodes:
        kinds[n["kind"]] = kinds.get(n["kind"], 0) + 1
    conf = {}
    for l in links:
        conf[l["confidence"]] = conf.get(l["confidence"], 0) + 1
    groups = {}
    for n in nodes:
        groups.setdefault(n.get("community", 0), []).append(n)
    communities = []
    for c, members in sorted(groups.items(),
                             key=lambda kv: (-len(kv[1]), kv[0])):
        if len(members) < 2:
            continue
        real = [m for m in members if m["kind"] != "tag"] or members
        lead = sorted(real, key=lambda n: (-n["_ties"], n["label"]))
        communities.append({
            "id": c, "size": len(members),
            "name": members[0].get("community_name") or _DATE.sub(
                "", lead[0]["label"]) or lead[0]["label"],
            "top": [{"id": n["id"], "label": n["label"]} for n in lead[:4]]})
    hubs = [{"id": n["id"], "label": n["label"], "degree": n["_ties"],
             "kind": n["kind"], "community": n.get("community", 0)}
            for n in sorted((n for n in nodes
                             if n["kind"] != "tag" and n["_ties"] > 0),
                            key=lambda n: (-n["_ties"], n["label"]))[:top]]
    bridges = []
    for l in links:
        a, b = by_id[l["source"]], by_id[l["target"]]
        if a.get("community") != b.get("community") \
                and "tag" not in (a["kind"], b["kind"]):
            bridges.append((
                SCORES.get(l["confidence"], 0.2) * min(a["_ties"],
                                                       b["_ties"]),
                {"source": {"id": a["id"], "label": a["label"]},
                 "target": {"id": b["id"], "label": b["label"]},
                 "relation": l["relation"], "confidence": l["confidence"],
                 "says": _relation_says(l["relation"], True, graph)}))
    bridges = [b for _, b in sorted(
        bridges, key=lambda x: (-x[0], x[1]["source"]["label"]))[:top]]
    orphans = [{"id": n["id"], "label": n["label"]} for n in sorted(
        (n for n in nodes if n["kind"] == "note" and n["_written"] == 0),
        key=lambda n: n["label"].lower())]
    return {"notes": kinds.get("note", 0), "tags": kinds.get("tag", 0),
            "missing": kinds.get("missing", 0),
            "outside": kinds.get("outside", 0),
            "other": sum(v for k, v in kinds.items()
                         if k not in ("note", "tag", "missing", "outside")),
            "nodes": len(nodes), "links": len(links), "confidence": conf,
            "words": sum(n.get("words", 0) for n in nodes),
            "communities": communities, "hubs": hubs, "bridges": bridges,
            "orphans": orphans[:60], "orphan_count": len(orphans)}


def related(graph, text, k=4, floor=0.18):
    """The notes that have most to do with a piece of text: scored by the
    words they share with it — a word in a note's name or tags counts
    three times one in its text, a rare word more than a common one.
    [{"id", "label", "score", "source_file", "excerpt", "why"}], best
    first; nothing under `floor`."""
    asked = {}
    for w in _WORD.findall(re.sub(r"[-_/]+", " ", _norm_label(text))):
        if w not in STOP:
            asked.setdefault(_stem(w), w)
    notes = [n for n in graph["nodes"] if n["kind"] == "note"]
    if not asked or not notes:
        return []
    index = graph.get("_recall")
    if index is None:
        df, bags = {}, []
        for n in notes:
            head = set(_stems(re.sub(r"[-_/#]+", " ", " ".join(
                [n["norm_label"], _norm_label(n.get("title") or "")]
                + list(n.get("tags") or []) + list(n.get("aliases") or [])
            ).lower())))
            body = set(n.get("_terms") or ()) | set(_stems(
                _norm_label(n.get("excerpt") or "")))
            bags.append((head, body))
            for w in head | body:
                df[w] = df.get(w, 0) + 1
        index = graph["_recall"] = (df, bags)
    df, bags = index
    # (a word no note holds says the question is partly about something
    # else — it weighs like a word half the notes hold, no more)
    idf = lambda w: math.log(1 + len(notes) / df[w]) if w in df \
        else math.log(3)
    full = 3.0 * sum(idf(w) for w in asked)
    scored = []
    for n, (head, body) in zip(notes, bags):
        s, why, named = 0.0, [], []
        for w in asked:
            if w in head:
                s += 3.0 * idf(w)
                named.append(asked[w])
            elif w in body:
                s += idf(w)
            else:
                continue
            why.append(asked[w])
        if s / full >= floor:
            scored.append((-s / full, n["id"], n, sorted(why), sorted(named)))
    return [{"id": nid, "label": n["label"], "score": round(-neg, 3),
             "source_file": n.get("source_file", ""),
             "excerpt": n.get("excerpt", ""), "why": why, "named": named}
            for neg, nid, n, why, named in sorted(
                scored, key=lambda x: x[:2])[:k]]


# ------------------------------------------------------ for the app page

def view(graph, limit=1500):
    """The map as the page draws it: nodes and links as short rows, the
    biggest `limit` nodes when there are more."""
    nodes = graph["nodes"]
    dropped = 0
    if len(nodes) > limit:
        keep = sorted(nodes, key=lambda n: (-n["degree"], n["id"]))[:limit]
        dropped = len(nodes) - limit
        nodes = sorted(keep, key=lambda n: n["id"])
    index = {n["id"]: i for i, n in enumerate(nodes)}
    return {
        "nodes": [{"id": n["id"], "label": n["label"], "kind": n["kind"],
                   "c": n.get("community", 0), "d": n["degree"],
                   "type": n.get("type", ""), "slug": n.get("slug", ""),
                   "file": n.get("source_file", "")} for n in nodes],
        "links": [[index[l["source"]], index[l["target"]],
                   l["relation"], l["confidence"][:1]]
                  for l in graph["links"]
                  if l["source"] in index and l["target"] in index],
        "dropped": dropped,
    }


def note_text(vault, rel, limit=2400):
    """The beginning of a note, for the page — only a .md file inside the
    vault is ever read."""
    vault = Path(vault).resolve()
    dest = (vault / rel).resolve()
    if vault not in dest.parents or dest.suffix.lower() != ".md" \
            or not dest.is_file():
        return ""
    try:
        with open(dest, "rb") as fh:
            text = fh.read(limit * 4).decode("utf-8", "replace")
    except OSError:
        return ""
    body = _properties(text.replace("\r\n", "\n"))[1].strip()
    return body if len(body) <= limit else \
        body[:limit].rsplit("\n", 1)[0] + "\n\n…"


def passage(vault, rel, text, limit=350):
    """The part of a note that has most to do with `text`: its paragraph
    holding most of the words asked about (the first one when none stands
    out), under the heading it sits beneath."""
    vault = Path(vault).resolve()
    dest = (vault / rel).resolve()
    if vault not in dest.parents or dest.suffix.lower() != ".md" \
            or not dest.is_file():
        return ""
    try:
        with open(dest, "rb") as fh:
            raw = fh.read(MAX_READ).decode("utf-8", "replace")
    except OSError:
        return ""
    body = _strip_code(_properties(raw.replace("\r\n", "\n"))[1])
    asked = set(_stems(re.sub(r"[-_/]+", " ", _norm_label(text))))
    best, heading, under = (-1, ""), "", ""
    for block in re.split(r"\n\s*\n", body):
        block = block.strip()
        if not block:
            continue
        m = re.match(r"^(#{1,6})\s+(.+?)\s*#*$", block.split("\n")[0])
        if m:
            # (the note's own title says nothing its name has not said)
            heading = m.group(2) if len(m.group(1)) > 1 else ""
            block = "\n".join(block.split("\n")[1:]).strip()
            if not block:
                continue
        if block.startswith(">") or len(block) < 25:
            continue                       # a disclaimer, a stray line
        score = len(asked & set(_stems(re.sub(
            r"[-_/]+", " ", _norm_label(block)))))
        if score > best[0]:
            best, under = (score, block), heading
    if best[0] < 0:
        return ""
    said = " ".join(re.sub(r"!?\[\[([^\]|]+\|)?([^\]]+)\]\]", r"\2",
                           re.sub(r"[*_`]", "", best[1])).split())
    said = said if len(said) <= limit else \
        said[:limit].rsplit(" ", 1)[0] + "…"
    return (under + ": " if under and best[0] > 0 else "") + said


def obsidian_link(vault, rel):
    """obsidian://open for a note: clicking it opens the note in Obsidian
    on this machine."""
    return ("obsidian://open?vault=" + urllib.parse.quote(Path(vault).name)
            + "&file=" + urllib.parse.quote(rel[:-3] if rel.lower()
                                            .endswith(".md") else rel))


# ------------------------------------------------- the two files she writes

def _target(vault, name):
    base = (Path(vault) / ROOT_FOLDER).resolve()
    dest = (base / name).resolve()
    if base != dest.parent:
        raise GraphError(f"refused a path outside {ROOT_FOLDER}/")
    base.mkdir(parents=True, exist_ok=True)
    return dest


def write_json(vault, graph, name="brain-graph.json"):
    """Write the map into the vault's ARIA folder, in graphify's form."""
    dest = _target(vault, name)
    dest.write_text(export_json(graph), encoding="utf-8")
    return dest


def canvas(graph, limit=400):
    """The map as an Obsidian canvas (JSON Canvas): every note a card that
    opens it, grouped by community, the written-down links as arrows."""
    notes = sorted((n for n in graph["nodes"]
                    if n["kind"] in ("note", "outside")
                    and str(n.get("source_file", "")).lower()
                    .endswith(".md")),
                   key=lambda n: (-n["degree"], n["id"]))[:limit]
    groups = {}
    for n in notes:
        groups.setdefault(n.get("community", 0), []).append(n)
    cards, edges, where = [], [], {}
    W, H, GAP = 260, 60, 30
    x = 0
    for c, members in sorted(groups.items(),
                             key=lambda kv: (-len(kv[1]), kv[0])):
        cols = max(1, math.ceil(math.sqrt(len(members))))
        rows = math.ceil(len(members) / cols)
        cards.append({
            "id": f"group-{c}", "type": "group", "x": x - GAP,
            "y": -GAP - 30, "width": cols * (W + GAP) + GAP,
            "height": rows * (H + GAP) + GAP + 30,
            "label": members[0].get("community_name") or f"group {c}",
            "color": str(c % 6 + 1)})
        for i, n in enumerate(members):
            where[n["id"]] = True
            cards.append({
                "id": n["id"], "type": "file", "file": n["source_file"],
                "x": x + (i % cols) * (W + GAP),
                "y": (i // cols) * (H + GAP), "width": W, "height": H})
        x += cols * (W + GAP) + 3 * GAP
    for n, l in enumerate(graph["links"]):
        if l["relation"] == "references" and l["source"] in where \
                and l["target"] in where:
            edges.append({"id": f"e{n}", "fromNode": l["source"],
                          "toNode": l["target"], "toEnd": "arrow"})
    return json.dumps({"nodes": cards, "edges": edges}, indent=1) + "\n"


def write_canvas(vault, graph, name="Brain map.canvas"):
    dest = _target(vault, name)
    dest.write_text(canvas(graph), encoding="utf-8")
    return dest
