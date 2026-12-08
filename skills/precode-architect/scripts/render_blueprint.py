"""Validate a Director's blueprint and render its portable views."""
from __future__ import annotations

import json
import sys


if sys.version_info < (3, 11):
    message = "Python 3.11 or later is required."
    if "--json" in sys.argv[1:]:
        issue = dict(code="E_PYTHON_VERSION", path="", message=message, hint=None)
        result = dict(ok=False, status="io_error", schema="vibe-blueprint-result/1",
                      view=None, output_dir=None, artifacts=[], mermaid=None,
                      warnings=[], errors=[issue], stats=None)
        sys.stdout.buffer.write((json.dumps(result, separators=(",", ":")) + "\n").encode("utf-8"))
    else:
        sys.stderr.buffer.write(("error E_PYTHON_VERSION: " + message + "\n").encode("utf-8"))
    raise SystemExit(3)

import argparse
import base64
from collections import Counter
from dataclasses import dataclass
from decimal import Decimal
import difflib
import hashlib
from html import escape
import math
import os
from pathlib import Path
import re
import shutil
import tempfile
import textwrap

SCHEMA = "vibe-blueprint/1"
MAX_BYTES = 1_048_576
TEMPLATE = Path(__file__).resolve().parent.parent / "assets" / "blueprint-template.html"
DOMAIN_LABELS = {"automation": "Automation", "game": "Game", "product-app": "Product app", "story-world": "Story world",
                 "business-ops": "Business & ops", "design-ux": "Design & UX", "hybrid": "Hybrid"}
DOMAINS = tuple(DOMAIN_LABELS)
KIND_LABELS = {"actor": "Who acts", "source": "Input", "step": "Step", "gate": "Check",
               "store": "Record", "sink": "Output", "external": "Outside service"}
SHAPES = {
    "actor": ('(["', '"])'), "source": ('>"', '"]'), "step": ('["', '"]'),
    "gate": ('{"', '"}'), "store": ('[("', '")]'), "sink": ('[/"', '"\\]'),
    "external": ('[["', '"]]'),
}
ARROWS = {"flow": "-->", "value": "==>", "signal": "-.->"}
ID = re.compile(r"[a-z][a-z0-9]*(?:-[a-z0-9]+)*")
BREAKS = frozenset("\n\r\v\f\x85\u2028\u2029")
CONTROL = re.compile(r"[\x00-\x09\x0b-\x1f\x7f-\x9f\ud800-\udfff]")
ID_RULE = ("id",)
TEXT = ("text", 160)
LABEL = ("text", 40)
PROMPT = ("text", 600)
RULES = {
    "root": {
        "schema": ("version",), "title": ("text", 80), "domain": ("enum", DOMAINS),
        "thesis": ("text", 200), "view_mode": ("enum", ("integrated", "category")),
        "focus_category": ("nullable_id",), "assumptions": ("list", 0, 3, TEXT),
        "categories": ("list", 1, 12, ("object", "category")),
        "nodes": ("list", 1, 120, ("object", "node")),
        "edges": ("list", 0, 300, ("object", "edge")),
        "next_prompts": ("object", "prompts"), "sharp_question": ("question", 200),
        "handoff_prompt": ("multiline", 1200),
    },
    "category": {"id": ID_RULE, "label": LABEL, "summary": TEXT},
    "node": {
        "id": ID_RULE, "label": LABEL, "category": ID_RULE, "kind": ("enum", tuple(SHAPES)),
        "level": ("enum", ("macro", "micro")), "parent": ID_RULE, "critical": ("bool",),
        "summary": TEXT, "details": ("list", 0, 8, TEXT),
    },
    "edge": {"from": ID_RULE, "to": ID_RULE, "label": LABEL, "kind": ("enum", tuple(ARROWS))},
    "prompts": {"integrated": PROMPT, "category": ("prompt_map",)},
}
REQUIRED = {
    "root": ("schema", "title", "domain", "thesis", "view_mode", "focus_category",
             "assumptions", "categories", "nodes", "edges", "next_prompts"),
    "category": ("id", "label"), "node": ("id", "label", "category", "summary"),
    "edge": ("from", "to", "label"), "prompts": ("integrated", "category"),
}


def pointer(path, token):
    return path + "/" + str(token).replace("~", "~0").replace("/", "~1")


def issue(code, path, message, hint=None):
    return {"code": code, "path": path, "message": message, "hint": hint}


def issue_order(entry):
    tokens = []
    for part in entry["path"].split("/")[1:]:
        token = part.replace("~1", "/").replace("~0", "~")
        if token.isdecimal():
            if not token.isascii():
                token = "".join(str(int(c)) for c in token)
            digits = token.lstrip("0") or "0"
            tokens.append((0, len(digits), digits))
        else:
            tokens.append((1, token))
    return tokens, entry["code"], entry["path"]


class BlueprintError(Exception):
    def __init__(self, status, errors):
        self.status = status
        self.errors = sorted(errors, key=issue_order)
        super().__init__(self.errors[0]["message"])


def fail(code, message, path="", status="invalid", hint=None):
    raise BlueprintError(status, [issue(code, path, message, hint)])


def spelling_hint(value, allowed):
    matches = difflib.get_close_matches(value, allowed, n=1, cutoff=0.6)
    return f'Did you mean "{matches[0]}"?' if matches else None


class Members(list):
    """Ordered JSON members, including repeats, before objects are materialized."""


def unpack_json(value, path, problems):
    if isinstance(value, Members):
        obj = {}
        for key, child in value:
            location = pointer(path, key)
            if key in obj:
                problems.append(issue("E_JSON_DUPLICATE_KEY", location, "This object repeats a member."))
            obj[key] = unpack_json(child, location, problems)
        return obj
    if isinstance(value, list):
        return [unpack_json(child, pointer(path, i), problems) for i, child in enumerate(value)]
    if isinstance(value, float) and not math.isfinite(value):
        problems.append(issue("E_JSON_NONFINITE", path, "A JSON number must be finite."))
    return value


def parse_input(raw):
    if len(raw) > MAX_BYTES:
        fail("E_INPUT_TOO_LARGE", "Input exceeds 1,048,576 bytes.")
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        fail("E_ENCODING", "Input must use UTF-8.")
    try:
        pairs = json.loads(text, object_pairs_hook=Members, parse_int=Decimal)
        problems = []
        spec = unpack_json(pairs, "", problems)
    except json.JSONDecodeError as error:
        fail("E_JSON_SYNTAX", f"Invalid JSON at line {error.lineno}, column {error.colno}.")
    except RecursionError:
        fail("E_JSON_SYNTAX", "JSON nesting exceeds the parser limit at line 1, column 1.")
    if problems:
        raise BlueprintError("invalid", problems)
    if not isinstance(spec, dict):
        fail("E_FIELD_TYPE", "The blueprint must be an object.", hint="Expected an object.")
    if "schema" not in spec:
        fail("E_FIELD_MISSING", "The schema member is required.", "/schema")
    if spec["schema"] != SCHEMA:
        fail("E_SCHEMA_VERSION", f"Set the schema to {SCHEMA}.", "/schema")
    return spec


def check_text(value, path, rule, errors):
    kind, limit = rule
    if not isinstance(value, str):
        errors.append(issue("E_FIELD_TYPE", path, "The value has the wrong JSON type.", "Expected a string."))
        return
    elif not value or value.isspace():
        code, reason = "E_TEXT_BLANK", "Text must contain a non-space character."
    elif any(c in value for c in (BREAKS - {"\n"} if kind == "multiline" else BREAKS)):
        code, reason = "E_TEXT_MULTILINE", "This text contains a disallowed line break."
    elif CONTROL.search(value):
        code, reason = "E_TEXT_CONTROL", "Text contains a control character or an unpaired surrogate."
    elif not (2 if kind == "question" else 1) <= len(value) <= limit:
        code, reason = "E_TEXT_LENGTH", f"Text must fit the allowed length of up to {limit} characters."
    elif kind == "question" and (value[-1] not in "?\uff1f" or not value[:-1].strip()
                                 or any(c in value[:-1] for c in "?\uff1f")):
        code, reason = "E_QUESTION_SHAPE", "Write one question with one final question mark."
    else:
        return
    errors.append(issue(code, path, reason))


def check_object(obj, path, name, errors):
    fields = RULES[name]
    for key in REQUIRED[name]:
        if key not in obj:
            errors.append(issue("E_FIELD_MISSING", pointer(path, key), "This member is required."))
    for key, value in obj.items():
        location = pointer(path, key)
        if key in fields:
            check_value(value, location, fields[key], errors)
        else:
            errors.append(issue("E_FIELD_UNKNOWN", location, "This member is not recognized.", spelling_hint(key, fields)))
    if name == "node":
        level = obj.get("level", "macro")
        if level == "micro" and "parent" not in obj:
            errors.append(issue("E_FIELD_MISSING", pointer(path, "parent"), "A micro block needs a parent."))
        if level == "macro" and "parent" in obj:
            errors.append(issue("E_PARENT_FORBIDDEN", pointer(path, "parent"), "Only micro blocks have parents."))


def check_value(value, path, rule, errors):
    kind = rule[0]
    if kind == "version" or (kind == "nullable_id" and value is None):
        return
    if kind in ("text", "question", "multiline"):
        check_text(value, path, rule, errors)
        return
    expected = {"list": list, "object": dict, "prompt_map": dict, "bool": bool}.get(kind, str)
    if type(value) is not expected:
        hint = {str: "Expected a string.", list: "Expected an array.", dict: "Expected an object.",
                bool: "Expected true or false."}[expected]
        if kind == "nullable_id":
            hint = "Expected a string or null."
        errors.append(issue("E_FIELD_TYPE", path, "The value has the wrong JSON type.", hint))
    elif kind in ("id", "nullable_id") and (len(value) > 64 or not ID.fullmatch(value)):
        errors.append(issue("E_ID_FORMAT", path, "Use a kebab-case ID of at most 64 characters."))
    elif kind == "enum" and value not in rule[1]:
        errors.append(issue("E_ENUM", path, "Choose one of the declared values.", "Allowed: " + ", ".join(rule[1])))
    elif kind == "list":
        low, high, item_rule = rule[1:]
        if not low <= len(value) <= high:
            errors.append(issue("E_COUNT", path, f"Keep between {low} and {high} items."))
        for index, item in enumerate(value):
            check_value(item, pointer(path, index), item_rule, errors)
    elif kind == "object":
        check_object(value, path, rule[1], errors)
    elif kind == "prompt_map":
        for key, prompt in value.items():
            location = pointer(path, key)
            check_value(key, location, ID_RULE, errors)
            check_text(prompt, location, PROMPT, errors)


def index_unique(records, path, errors):
    index = {}
    for i, record in enumerate(records):
        key = record["id"]
        if key in index:
            errors.append(issue("E_ID_DUPLICATE", f"/{path}/{i}/id", "This ID was declared earlier."))
        else:
            index[key] = record
    return index


def check_graph(spec, errors):
    cats = index_unique(spec["categories"], "categories", errors)
    nodes = index_unique(spec["nodes"], "nodes", errors)
    macro = Counter()
    for i, node in enumerate(spec["nodes"]):
        group = node["category"]
        if group not in cats:
            errors.append(issue("E_REF_CATEGORY", f"/nodes/{i}/category", "Category ID was not declared.",
                                spelling_hint(group, cats)))
        if node.get("level", "macro") == "macro":
            macro[group] += 1
        else:
            parent = nodes.get(node["parent"])
            if not parent or parent.get("level", "macro") != "macro" or parent["category"] != group:
                parents = (key for key, n in nodes.items() if n["category"] == group and n.get("level", "macro") == "macro")
                errors.append(issue("E_REF_PARENT", f"/nodes/{i}/parent", "Use a macro parent from the same category.",
                                    spelling_hint(node["parent"], parents)))
    if sum(macro.values()) > 30:
        errors.append(issue("E_MACRO_LIMIT", "/nodes", "The blueprint permits at most 30 macro blocks."))
    for i, group in enumerate(spec["categories"]):
        if not macro[group["id"]]:
            errors.append(issue("E_CATEGORY_EMPTY", f"/categories/{i}", "The category needs a macro block."))
    focus = spec["focus_category"]
    if (spec["view_mode"] == "category" and focus not in cats
            or spec["view_mode"] == "integrated" and focus is not None):
        hint = spelling_hint(focus, cats) if spec["view_mode"] == "category" and focus is not None else None
        errors.append(issue("E_FOCUS", "/focus_category", "The focus must agree with the view and categories.", hint))

    keys = spec["next_prompts"]["category"].keys()
    missing = sorted(cats.keys() - keys)
    if missing:
        errors.append(issue("E_PROMPT_KEYS", "/next_prompts/category", "Missing prompts for " + ", ".join(missing) + "."))
    for extra in keys - cats.keys():
        errors.append(issue("E_PROMPT_KEYS", pointer("/next_prompts/category", extra), "This prompt has no category."))

    seen = set()
    for i, edge in enumerate(spec["edges"]):
        path = f"/edges/{i}"
        for side in ("from", "to"):
            if edge[side] not in nodes:
                errors.append(issue("E_EDGE_REF", pointer(path, side), "This endpoint was not declared.",
                                    spelling_hint(edge[side], nodes)))
        if edge["from"] == edge["to"]:
            errors.append(issue("E_EDGE_SELF_LOOP", path, "An authored edge must join different blocks."))
        identity = (edge["from"], edge["to"], edge.get("kind", "flow"), edge["label"])
        if identity in seen:
            errors.append(issue("E_EDGE_DUPLICATE", path, "This edge repeats an earlier edge."))
        seen.add(identity)


def validate(raw):
    spec = parse_input(raw)
    errors = []
    check_object(spec, "", "root", errors)
    if not errors:
        check_graph(spec, errors)
    if errors:
        raise BlueprintError("invalid", errors)
    return spec


@dataclass
class Link:
    start: int
    end: int
    kind: str
    label: str
    original: int
    extra: int = 0

    @property
    def caption(self):
        return f"{self.label} (+{self.extra})" if self.extra else self.label


@dataclass
class View:
    name: str
    nodes: list[int]
    boundary: set[int]
    edges: list[Link]


class Graph:
    def __init__(self, spec):
        self.spec = spec
        self.nodes = spec["nodes"]
        self.categories = spec["categories"]
        self.index = {node["id"]: i for i, node in enumerate(self.nodes)}
        self.up = [self.index[node.get("parent", node["id"])] for node in self.nodes]
        self.endpoints = [(self.index[e["from"]], self.index[e["to"]]) for e in spec["edges"]]

    def project(self, name):
        focus = name.partition(":")[2]
        inside = {i for i, n in enumerate(self.nodes) if n["category"] == focus}
        shown = inside.copy() if focus else set(self.up)
        boundary = set()
        merged = {}
        for i, (start, end) in enumerate(self.endpoints):
            if focus and start not in inside and end not in inside:
                continue
            start = start if start in inside else self.up[start]
            end = end if end in inside else self.up[end]
            if start == end:
                continue
            if focus:
                boundary.update(j for j in (start, end) if j not in inside)
            edge = self.spec["edges"][i]
            kind = edge.get("kind", "flow")
            key = (start, end, kind)
            if key in merged:
                merged[key].extra += 1
            else:
                merged[key] = Link(start, end, kind, edge["label"], i)
        return View(name, sorted(shown | boundary), boundary, list(merged.values()))

    def stats(self, view):
        macro_count = len(set(self.up))
        return dict(categories=len(self.categories), nodes=len(self.nodes), macro_nodes=macro_count,
                    micro_nodes=len(self.nodes) - macro_count, edges=len(self.endpoints),
                    critical=sum(n.get("critical", False) for n in self.nodes),
                    view_nodes=len(view.nodes), view_edges=len(view.edges), boundary_nodes=len(view.boundary))


SIGNALS = tuple(re.compile(pattern) for pattern in (
    chr(96), r"\b[A-Za-z_][A-Za-z0-9_]*\([^()\s]*\)", r"=>|==|!=|<=|>=|:=|\+=|-=|&&|\|\|",
    r"\b(?:def|function|func|fn)\s+[A-Za-z_]\w*\s*\(|\b(?:const|let|var)\s+[A-Za-z_]\w*\s*="
    r"|^\s*import\s|\bSELECT\b[^.]*\bFROM\b|\bINSERT\s+INTO\b|\bCREATE\s+TABLE\b|\bUPDATE\s+\w+\s+SET\b",
    r"[{}]", r"\b[\w-]+\.(?:py|ts|tsx|js|jsx|mjs|sql|json|ya?ml|sh|go|rs|kt|swift|java|rb|php|cs|dart)\b",
    r"\b(?:GET|POST|PUT|PATCH|DELETE)\s+/|(?:^|\s)/[A-Za-z0-9_-]+/", r"\b[a-z][a-z0-9]*_[a-z0-9_]+\b",
))


def warnings_for(graph, macro):
    spec = graph.spec
    warnings = []

    def warn(code, path, message):
        warnings.append(issue(code, path, message))

    def examine(value, path, label=False):
        if label and not all(" " <= c <= "~" for c in value):
            warn("W_LABEL_NON_ENGLISH", path, "Use a printable English label for this block or flow.")
        signals = {i for i, regex in enumerate(SIGNALS) if regex.search(value)}
        if len(signals) >= 2:
            warn("W_CODE_DENSE", path, "Describe the behavior in plain language.")
        return signals

    for key in ("title", "thesis", "sharp_question"):
        if key in spec:
            examine(spec[key], "/" + key)
    for i, value in enumerate(spec["assumptions"]):
        examine(value, f"/assumptions/{i}")
    counts = Counter(n["category"] for n in graph.nodes)
    for i, cat in enumerate(graph.categories):
        path = f"/categories/{i}"
        examine(cat["label"], path + "/label", label=True)
        if "summary" in cat:
            examine(cat["summary"], path + "/summary")
        if counts[cat["id"]] > 20:
            warn("W_CATEGORY_CROWDED", path, "This category contains more than 20 blocks.")
    touched = {j for pair in graph.endpoints for j in pair}
    for i, node in enumerate(graph.nodes):
        path = f"/nodes/{i}"
        label_hits = examine(node["label"], path + "/label", label=True)
        hits = [examine(node["summary"], path + "/summary")]
        for j, detail in enumerate(node.get("details", [])):
            hits.append(examine(detail, f"{path}/details/{j}"))
        if max(map(len, [label_hits, *hits])) < 2 and len(set.union(*hits)) >= 3:
            warn("W_CODE_DENSE", path, "Several implementation details obscure this block's job.")
        if i not in touched:
            warn("W_ORPHAN_NODE", path, "No authored edge touches this block.")
    for i, edge in enumerate(spec["edges"]):
        examine(edge["label"], f"/edges/{i}/label", label=True)
    if len(macro.nodes) > 18:
        warn("W_MACRO_CROWDED", "/nodes", "The integrated view contains more than 18 blocks.")
    if sum(n.get("critical", False) for n in graph.nodes) > 5:
        warn("W_CRITICAL_MANY", "/nodes", "More than five blocks are marked critical.")

    neighbors = {n: set() for n in macro.nodes}
    for edge in macro.edges:
        neighbors[edge.start].add(edge.end)
        neighbors[edge.end].add(edge.start)
    visited = set()
    todo = [macro.nodes[0]]
    while todo:
        node = todo.pop()
        if node not in visited:
            visited.add(node)
            todo.extend(neighbors[node] - visited)
    if len(visited) < len(macro.nodes):
        warn("W_DISCONNECTED", "/edges", "The integrated view contains disconnected groups.")

    prompts = spec["next_prompts"]
    named_prompts = [(prompts["integrated"], "/next_prompts/integrated", "")]
    for cat in graph.categories:
        key = cat["id"]
        named_prompts.append((prompts["category"][key], "/next_prompts/category/" + key, cat["label"]))
    for prompt, path, category_label in named_prompts:
        if (not prompt.startswith("Use precode-architect.") or spec["title"] not in prompt
                or category_label not in prompt):
            warn("W_PROMPT_NAMES", path, "Start with the skill invocation and name the project and applicable category.")
    return sorted(warnings, key=issue_order)


MERMAID_ESCAPES = str.maketrans({char: f"#{ord(char)};" for char in '"#&:;<>[]{}|' + chr(96)})


def mermaid(graph, view):
    node_id = lambda i: f"N{i + 1:04d}"
    lines = ["flowchart LR"]
    for ci, cat in enumerate(graph.categories, 1):
        members = [i for i in view.nodes if graph.nodes[i]["category"] == cat["id"]]
        if not members:
            continue
        lines.append(f'  subgraph C{ci:04d}["{cat["label"].translate(MERMAID_ESCAPES)}"]')
        for i in members:
            node = graph.nodes[i]
            opening, closing = SHAPES[node.get("kind", "step")]
            lines.append("    " + node_id(i) + opening + node["label"].translate(MERMAID_ESCAPES) + closing)
        lines.append("  end")
    for edge in view.edges:
        caption = edge.caption.translate(MERMAID_ESCAPES)
        lines.append(f'  {node_id(edge.start)} {ARROWS[edge.kind]}|"{caption}"| {node_id(edge.end)}')
    critical = [i for i in view.nodes if graph.nodes[i].get("critical")]
    if critical:
        lines.extend(("  classDef critical stroke-width:3px,stroke:#c0392b",
                      "  class " + ",".join(map(node_id, critical)) + " critical"))
    if view.boundary:
        lines.extend(("  classDef boundary stroke-dasharray:5 4",
                      "  class " + ",".join(map(node_id, sorted(view.boundary))) + " boundary"))
    return "\n".join(lines) + "\n"


def html_text(value):
    return escape(value, quote=True).replace("{{", "&#123;&#123;")


def wrapped_label(label):
    width = 21 if label.isascii() else 12
    lines = textwrap.wrap(label, width=width, break_on_hyphens=False)
    if len(lines) > 2:
        return [lines[0], lines[1][:width - 1].rstrip() + "\u2026"]
    return lines


CARD_W, CARD_H = 188, 72
COLUMN, ROW = 264, 114


def badge_position(x1, y1, x2, y2, occupied):
    """Place a numbered badge on a card-free segment, preferring its midpoint."""
    x, y = (x1 + x2) // 2, (y1 + y2) // 2
    span = abs(x2 - x1) + abs(y2 - y1)
    for distance in range(0, span // 2 + 1, 24):
        for offset in (distance, -distance) if distance else (0,):
            px, py = (x, y + offset) if x1 == x2 else (x + offset, y)
            if all(abs(px - other_x) >= 27 or abs(py - other_y) >= 19 for other_x, other_y in occupied):
                occupied.append((px, py))
                return px, py
    return x, y


def svg_edges(view, positions, width):
    # Count traffic before allocating tracks. Each gutter is shared by every route crossing it.
    plans, counts, ports = [], Counter(), Counter()
    for edge in view.edges:
        ax, ay = positions[edge.start]
        bx, by = positions[edge.end]
        x1 = ax + CARD_W if bx >= ax else ax
        x2 = bx if bx > ax else bx + CARD_W
        if ax == bx:
            tracks = [("gap", x1)]
        elif abs(ax - bx) == COLUMN and ay == by:
            tracks = [("direct", min(ax, bx), ay)]
        else:
            first = ax + CARD_W if bx > ax else ax - COLUMN + CARD_W
            last = bx - COLUMN + CARD_W if bx > ax else bx + CARD_W
            tracks = [("gap", first)]
            if first != last:
                tracks.extend([("row", ay + CARD_H), ("gap", last)])
        counts.update(tracks)
        if tracks[0][0] != "direct":
            ports.update([("out", x1, ay), ("in", x2, by)])
        plans.append((edge.kind, x1, ay, x2, by, tracks))

    used, occupied, paths = Counter(), [], []

    def port_y(side, x, top):
        # Keep straight crossings in the center. Fan arrivals above and departures below them.
        key = (side, x, top)
        used[key] += 1
        low = top + (CARD_H // 2 + 8 if side == "out" else 6)
        return low + (CARD_H // 2 - 14) * used[key] // (ports[key] + 1)

    for kind, x1, ay, x2, by, tracks in plans:
        coordinates = []
        for key in tracks:
            if key[0] == "gap":
                low, high = key[1] + 15, min(key[1] + COLUMN - CARD_W, width) - 15
            elif key[0] == "row":
                low, high = key[1] + 11, key[1] + ROW - CARD_H - 11
            else:
                center = key[2] + CARD_H // 2
                low, high = center - 7, center + 7
            used[key] += 1
            coordinates.append(low + (high - low) * used[key] // (counts[key] + 1))
        if tracks[0][0] == "direct":
            y = coordinates[0]
            route = f"M{x1} {y}H{x2}"
            badge = badge_position(min(x1, x2) + 15, y, max(x1, x2) - 15, y, occupied)
        else:
            y1, y2 = port_y("out", x1, ay), port_y("in", x2, by)
            if len(coordinates) == 1:
                rail = coordinates[0]
                route = f"M{x1} {y1}H{rail}V{y2}H{x2}"
                badge = badge_position(rail, y1, rail, y2, occupied)
            else:
                first, bridge, last = coordinates
                route = f"M{x1} {y1}H{first}V{bridge}H{last}V{y2}H{x2}"
                badge = badge_position(first, bridge, last, bridge, occupied)
        paths.append(f'<path class="edge edge-{kind}" d="{route}" data-badge="{badge[0]} {badge[1]}"/>')
    return "".join(paths)


def svg_view(graph, view, ordinal):
    focus = view.name.partition(":")[2]
    top = 82 if focus else 61
    lanes = [(ci, cat, [i for i in view.nodes if graph.nodes[i]["category"] == cat["id"]])
             for ci, cat in enumerate(graph.categories)]
    lanes = [(ci, cat, members) for ci, cat, members in lanes if members]
    width = len(lanes) * COLUMN + 20
    height = top + max(len(members) for _, _, members in lanes) * ROW
    positions, headings, boxes = {}, [], []
    for column, (ci, cat, members) in enumerate(lanes):
        x = 24 + column * COLUMN
        if cat["id"] == focus:
            headings.append(f'<rect class="focus-lane" x="{x - 12}" y="4" width="{CARD_W + 24}" height="{height - 8}" rx="12"/>')
            headings.append(f'<g class="focus-badge" transform="translate({x} 49)">'
                            '<rect width="75" height="20" rx="10"/><text x="10" y="14">Zoomed in</text></g>')
        lane_lines = wrapped_label(cat["label"])
        lane_y = 17 if len(lane_lines) == 2 else 29
        lane_text = "".join(f'<tspan x="{x}" y="{lane_y + j * 16}">{html_text(s)}</tspan>'
                            for j, s in enumerate(lane_lines))
        headings.append('<text class="lane"><title>' + html_text(cat["label"]) + "</title>" + lane_text + "</text>")
        headings.append(f'<path class="lane-rule tone-{ci % 5}" d="M{x} 42h{CARD_W}"/>')
        for row, i in enumerate(members):
            node = graph.nodes[i]
            y = top + row * ROW
            positions[i] = (x, y)
            classes = ["block", f"tone-{ci % 5}"]
            if node.get("critical"):
                classes.append("critical")
            if i in view.boundary:
                classes.append("boundary")
            # Accessible names repeat in neighboring views. Decimal quote entities save a byte each.
            aria = html_text(node["label"] + ": " + node["summary"]).replace("&quot;", "&#34;").replace("&#x27;", "&#39;")
            lines = wrapped_label(node["label"])
            kind = KIND_LABELS[node.get("kind", "step")]
            start_y = 41 if len(lines) == 2 else 49
            tspans = "".join(f'<tspan x="13" y="{start_y + j * 17}">{html_text(s)}</tspan>'
                             for j, s in enumerate(lines))
            boxes.append(f'<g class="{" ".join(classes)}" data-node="{i}" transform="translate({x} {y})" '
                         f'tabindex="0" role="button" aria-label="{aria}">'
                         f'<rect class="card" width="{CARD_W}" height="{CARD_H}" rx="9"/>'
                         f'<text class="kind" x="13" y="19">{kind}</text>'
                         f'<text class="block-label">{tspans}</text></g>')

    markers = "".join(f'<marker id="arrow-{ordinal}-{kind}" viewBox="0 0 10 8" refX="9" refY="4" '
                      f'markerWidth="8" markerHeight="7" orient="auto" markerUnits="userSpaceOnUse">'
                      f'<path class="tip-{kind}" d="M0 0L10 4L0 8z"/></marker>' for kind in ARROWS)
    style = ";".join([f"--map-width:{width}px", *(f"--{kind}-tip:url(#arrow-{ordinal}-{kind})" for kind in ARROWS)])
    return (f'<svg class="map" width="{width}" height="{height}" viewBox="0 0 {width} {height}" style="{style}" '
            f'role="group" aria-label="Blueprint diagram"><defs>{markers}</defs>'
            + "".join(headings) + svg_edges(view, positions, width)
            + '<g class="edge-labels" aria-hidden="true"></g>' + "".join(boxes) + "</svg>")


def json_data(value):
    text = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).translate(
        str.maketrans({"<": r"\u003c", ">": r"\u003e", "&": r"\u0026", "\u2028": r"\u2028", "\u2029": r"\u2029"}))
    return text.replace("{{", r"\u007b\u007b")


def compact_text_list(values):
    """Keep ordinary text readable, with a shorter UTF-8 representation for markup-heavy lists."""
    raw = json.dumps(values, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    packed = base64.b64encode(raw).decode("ascii")
    if len(packed) + 12 < len(json_data(values).encode("utf-8")):
        return {"utf8": packed}
    return values


def display_record(node, category_index):
    record = {k: node[k] for k in ("label", "summary", "kind", "level", "critical") if k in node}
    record["category"] = category_index
    if node.get("details"):
        record["details"] = compact_text_list(node["details"])
    return record


def source_dictionary(lines):
    """A folded connection may reuse its escaped caption with several endpoint pairs."""
    labels = {}
    entries = []
    for line in lines:
        parts = line.split('"')
        if len(parts) == 1:
            entries.append(line)
        else:
            before, label, after = parts
            entries.append([before, labels.setdefault(label, len(labels)), after])
    return entries, list(labels)


def render_html(graph, selected):
    try:
        template = TEMPLATE.read_text(encoding="utf-8")
    except (OSError, UnicodeError):
        fail("E_INPUT_READ", "The HTML template could not be read.", status="io_error")
    spec = graph.spec
    category_index = {c["id"]: i for i, c in enumerate(graph.categories)}
    data = {"nodes": [display_record(n, category_index[n["category"]]) for n in graph.nodes],
            "categories": [c["label"] for c in graph.categories],
            "edgeLabels": compact_text_list([e["label"] for e in spec["edges"]]), "kinds": KIND_LABELS, "views": []}
    buttons, diagrams = [], []
    source_lines = {}
    names = [("macro", "Whole system (Macro)")] + [("micro:" + c["id"], c["label"]) for c in graph.categories]
    for i, (name, label) in enumerate(names):
        view = selected if name == selected.name else graph.project(name)
        active = name == selected.name
        pressed = "true" if active else "false"
        hidden = "" if active else " hidden"
        if i == 1:
            buttons.append('<span class="view-label">Zoom in (Micro):</span>')
        buttons.append(f'<button type="button" class="view-button" data-view="{i}" aria-pressed="{pressed}">'
                       + html_text(label) + "</button>")
        diagrams.append(f'<div class="diagram" data-diagram="{i}"{hidden}>' + svg_view(graph, view, i) + "</div>")
        prompts = spec["next_prompts"]
        prompt = prompts["integrated"] if i == 0 else prompts["category"][graph.categories[i - 1]["id"]]
        # Macro and Micro repeat many exact lines. Store each line once, in first-seen order.
        lines = [source_lines.setdefault(line, len(source_lines)) for line in mermaid(graph, view).split("\n")[:-1]]
        data["views"].append(dict(name=name, prompt=prompt, lines=lines,
                                  edges=[[e.start, e.end, e.original, e.extra] for e in view.edges]))
    active_i = next(i for i, (name, _) in enumerate(names) if name == selected.name)
    data["initial"] = active_i
    data["sourceLines"], data["sourceLabels"] = source_dictionary(source_lines)
    safe_json = json_data(data)
    outline = []
    for cat in graph.categories:
        blocks = "".join("<dt>" + html_text(n["label"]) + "</dt><dd>" + html_text(n["summary"]) + "</dd>"
                         for n in graph.nodes if n["category"] == cat["id"])
        outline.append("<section><h3>" + html_text(cat["label"]) + "</h3><dl>" + blocks + "</dl></section>")

    assumptions = ""
    if spec["assumptions"]:
        items = "".join("<li>" + html_text(a) + "</li>" for a in spec["assumptions"])
        assumptions = '<details class="assumptions" open><summary>Assumptions</summary><ul>' + items + "</ul></details>"
    question = ""
    if "sharp_question" in spec:
        question = '<footer class="open-question"><h2>Open question</h2><p>' + html_text(spec["sharp_question"]) + "</p></footer>"
    handoff = ""
    if "handoff_prompt" in spec:
        handoff = ('<section class="source"><div class="source-head"><h2>Handoff prompt</h2>'
                   '<button type="button" data-copy="handoff">Copy handoff</button></div><pre id="handoff">'
                   + html_text(spec["handoff_prompt"]) + "</pre></section>")
    slots = dict(title=html_text(spec["title"]), domain=html_text(DOMAIN_LABELS[spec["domain"]]),
                 thesis=html_text(spec["thesis"]), assumptions=assumptions, buttons="".join(buttons),
                 diagrams="".join(diagrams), outline="".join(outline), question=question, handoff=handoff,
                 prompt=html_text(data["views"][active_i]["prompt"]), data=safe_json)
    return re.sub(r"\{\{([a-z]+)\}\}", lambda match: slots[match[1]], template)


FILES = {"html": "blueprint.html", "mermaid": "blueprint.mmd", "widget": "blueprint.widget.json"}


class CommandParser(argparse.ArgumentParser):
    def error(self, message):
        fail("E_USAGE", message.rstrip(".") + ".", status="usage_error")


def arguments(argv):
    parser = CommandParser(description=__doc__, allow_abbrev=False, add_help=False)
    parser.add_argument("--input", metavar="PATH|-", help="Read a UTF-8 blueprint or standard input.")
    parser.add_argument("--output-dir", metavar="DIR", help="Write the selected files to this directory.")
    parser.add_argument("--view", metavar="macro|micro:ID", help="Override the initial view.")
    parser.add_argument("--format", choices=["html", "mermaid", "widget", "all"], help="Default: HTML and Mermaid.")
    parser.add_argument("--validate-only", action="store_true", help="Validate and compute the view without writing files.")
    parser.add_argument("--json", action="store_true", help="Print one machine-readable result.")
    parser.add_argument("--help", action="store_true", help="Show this usage information.")
    flags = [arg.split("=", 1)[0] for arg in argv if arg.startswith("--")]
    if len(flags) != len(set(flags)):
        parser.error("Each flag may appear only once")
    args = parser.parse_args(argv)
    if args.help:
        return args, parser.format_help()
    if args.view is not None and args.view != "macro":
        prefix, colon, category = args.view.partition(":")
        if prefix != "micro" or not colon or not ID.fullmatch(category) or len(category) > 64:
            fail("E_VIEW_FLAG", "Use macro or micro:<category-id> for the view.", status="usage_error")
    if not args.input:
        parser.error("--input is required")
    if args.validate_only and (args.output_dir is not None or args.format is not None):
        parser.error("--validate-only cannot be combined with --output-dir or --format")
    if not args.validate_only and not args.output_dir:
        parser.error("--output-dir is required when rendering")
    return args, None


def read_input(path):
    try:
        if path == "-":
            return sys.stdin.buffer.read(MAX_BYTES + 1)
        with open(path, "rb") as stream:
            return stream.read(MAX_BYTES + 1)
    except FileNotFoundError:
        fail("E_INPUT_MISSING", "The input file does not exist.", status="io_error")
    except (OSError, ValueError, UnicodeError):
        fail("E_INPUT_READ", "The input could not be read.", status="io_error")


def build_files(graph, view, source, selected):
    formats = (("html", "mermaid") if selected is None else
               tuple(FILES) if selected == "all" else (selected,))
    content = {}
    if "html" in formats or "widget" in formats:
        page = render_html(graph, view)
        if "html" in formats:
            content["html"] = page.encode("utf-8")
        if "widget" in formats:
            widget = dict(schema="vibe-blueprint-widget/1",
                          tag=dict(name="GenerateWidget", type="inline_visualization", height="600px"),
                          title=graph.spec["title"], view=view.name, html=page, mermaid=source)
            content["widget"] = (json.dumps(widget, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    if "mermaid" in formats:
        content["mermaid"] = source.encode("utf-8")
    return content


def publish(content, directory):
    folder = Path(directory)
    out_text = directory.rstrip("/\\").replace(os.sep, "/")
    try:
        folder.mkdir(parents=True, exist_ok=True)
        temp = Path(tempfile.mkdtemp(prefix=".vibe-tmp-", dir=folder))
        try:
            changes = []
            for fmt in ("mermaid", "widget", "html"):
                if fmt not in content:
                    continue
                name = FILES[fmt]
                (temp / name).write_bytes(content[fmt])
                target = folder / name
                try:
                    unchanged = target.stat().st_size == len(content[fmt]) and target.read_bytes() == content[fmt]
                    if target.is_dir():
                        raise IsADirectoryError(str(target))
                except FileNotFoundError:
                    unchanged = False
                if not unchanged:
                    changes.append(name)
            for name in changes:
                os.replace(temp / name, folder / name)
        finally:
            shutil.rmtree(temp)
    except (OSError, ValueError, UnicodeError):
        fail("E_OUTPUT_WRITE", "The output files could not be written.", status="io_error")
    artifacts = [dict(format=fmt, path=out_text + "/" + name,
                      sha256=hashlib.sha256(content[fmt]).hexdigest(), bytes=len(content[fmt]))
                 for fmt, name in FILES.items() if fmt in content]
    return out_text, artifacts


def envelope(status, *, view=None, output_dir=None, artifacts=None, source=None, warnings=None, errors=None, stats=None):
    return dict(ok=status in ("validated", "rendered"), status=status, schema="vibe-blueprint-result/1",
                view=view, output_dir=output_dir, artifacts=artifacts or [], mermaid=source,
                warnings=warnings or [], errors=errors or [], stats=stats)


def execute(args):
    spec = validate(read_input(args.input))
    graph = Graph(spec)
    name = args.view or ("macro" if spec["view_mode"] == "integrated" else "micro:" + spec["focus_category"])
    if name != "macro" and name[6:] not in {c["id"] for c in graph.categories}:
        fail("E_VIEW_FLAG", "The requested view names an undeclared category.", status="usage_error")
    macro = graph.project("macro")
    view = macro if name == "macro" else graph.project(name)
    source = mermaid(graph, view)
    warnings = warnings_for(graph, macro)
    output, artifacts = None, []
    if not args.validate_only:
        output, artifacts = publish(build_files(graph, view, source, args.format), args.output_dir)
    return envelope("validated" if args.validate_only else "rendered", view=name, output_dir=output,
                    artifacts=artifacts, source=source, warnings=warnings, stats=graph.stats(view))


def write_utf8(stream, value):
    stream.buffer.write(value.encode("utf-8", errors="backslashreplace"))


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    try:
        args, help_text = arguments(argv)
        if help_text is not None:
            write_utf8(sys.stdout, help_text)
            return 0
        result = execute(args)
    except BlueprintError as failure:
        result = envelope(failure.status, errors=failure.errors)
    if "--json" in argv:
        write_utf8(sys.stdout, json.dumps(result, ensure_ascii=False, separators=(",", ":")) + "\n")
    else:
        if result["status"] == "validated":
            write_utf8(sys.stdout, "valid\n")
        for item in result["artifacts"]:
            write_utf8(sys.stdout, item["path"] + "\n")
        for level in ("warning", "error"):
            for item in result[level + "s"]:
                location = " " + item["path"] if item["path"] else ""
                message = f'{level} {item["code"]}{location}: {item["message"]}'
                if item["hint"]:
                    message += " Hint: " + item["hint"]
                write_utf8(sys.stderr, message + "\n")
    return 0 if result["ok"] else 3 if result["status"] == "io_error" else 2


if __name__ == "__main__":
    try:
        exit_code = main()
        sys.stdout.flush()
        sys.stderr.flush()
    except OSError:
        # A closed consumer cannot receive an envelope. Avoid a second failed flush on shutdown.
        with open(os.devnull, "wb") as sink:
            for stream in (sys.stdout, sys.stderr):
                os.dup2(sink.fileno(), stream.fileno())
        exit_code = 3
    raise SystemExit(exit_code)
