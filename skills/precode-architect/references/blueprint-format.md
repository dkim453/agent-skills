# Blueprint format

## Contents

- Spec at a glance
- Fields
- IDs and text
- Views and folding
- Limits and warnings
- Errors and fixes
- Running the renderer

## Spec at a glance

A blueprint spec is UTF-8 JSON (optional leading BOM, at most 1,048,576 bytes). The spec is view-agnostic: the HTML always holds every view, and `view_mode` plus `focus_category` only choose the default view. Below is a complete minimal valid spec with zero warnings. Format only: real blueprints show 8 to 15 visible blocks with 2 to 5 critical.

```json
{
  "schema": "vibe-blueprint/1",
  "title": "Weekly Trend Digest",
  "domain": "automation",
  "thesis": "Gated Solo Digest: collect signals, draft once, and publish only after human approval.",
  "view_mode": "integrated",
  "focus_category": null,
  "assumptions": ["Solo maker reviews every issue before delivery."],
  "categories": [
    {"id": "intake", "label": "Trend Intake", "summary": "Collects and ranks community signals."},
    {"id": "publish", "label": "Review and Delivery", "summary": "Approves and sends the weekly issue."}
  ],
  "nodes": [
    {"id": "trend-collector", "label": "Trend Collector", "category": "intake", "kind": "source", "summary": "Gathers daily community posts into a clean candidate list."},
    {"id": "issue-drafter", "label": "Issue Drafter", "category": "intake", "kind": "step", "summary": "Ranks top themes and drafts one short weekly digest."},
    {"id": "approval-gate", "label": "Approval Gate", "category": "publish", "kind": "gate", "critical": true, "summary": "Holds every draft until the maker approves it for release.", "details": ["Rule: nothing publishes without explicit maker approval"]},
    {"id": "digest-sender", "label": "Digest Sender", "category": "publish", "kind": "sink", "summary": "Delivers the approved issue once to active subscribers."}
  ],
  "edges": [
    {"from": "trend-collector", "to": "issue-drafter", "label": "ranked signals"},
    {"from": "issue-drafter", "to": "approval-gate", "label": "draft issue"},
    {"from": "approval-gate", "to": "digest-sender", "label": "approved issue", "kind": "signal"}
  ],
  "next_prompts": {
    "integrated": "Use precode-architect. Redraw the Integrated (Macro) blueprint for Weekly Trend Digest from blueprints/weekly-trend-digest.blueprint.json: show how Trend Intake and Review and Delivery connect. One opinionated design, functional blocks only, no code.",
    "category": {
      "intake": "Use precode-architect. Zoom into the Trend Intake Category (Micro) blueprint for Weekly Trend Digest from blueprints/weekly-trend-digest.blueprint.json: every block in Trend Intake with its job, rules, and done-when check, plus the outside blocks it touches. One design, no code.",
      "publish": "Use precode-architect. Zoom into the Review and Delivery Category (Micro) blueprint for Weekly Trend Digest from blueprints/weekly-trend-digest.blueprint.json: every block in Review and Delivery with its job, rules, and done-when check, plus the outside blocks it touches. One design, no code."
    }
  }
}
```

## Fields

### Top-level keys (canonical order)

| Key | Type / Required | Rule |
|---|---|---|
| `schema` | string, req | Exactly `"vibe-blueprint/1"` |
| `title` | text, req | 1 to 80 chars |
| `domain` | enum, req | `automation`, `game`, `product-app`, `story-world`, `business-ops`, `design-ux`, `hybrid` |
| `thesis` | text, req | 1 to 200 chars; names the single skeleton and why |
| `view_mode` | enum, req | `integrated` or `category` |
| `focus_category` | ID or null, req | `null` when `integrated`; a declared category ID when `category` |
| `assumptions` | text[], req | 0 to 3 items, each 1 to 160 chars |
| `categories` | object[], req | 1 to 12 items (`id`, English `label` 1..40, optional `summary` 1..160) |
| `nodes` | object[], req | 1 to 120 items, at most 30 at `level: "macro"` |
| `edges` | object[], req | 0 to 300 items (`from`, `to`, English `label` 1..40, optional `kind`: `flow` default, `value`, `signal`) |
| `next_prompts` | object, req | `{"integrated": <1..600>, "category": {"<every category id>": <1..600>}}`; keys match category IDs exactly |
| `sharp_question` | text, opt | 2 to 200 chars, one line, ends with `?` or `U+FF1F`, no other question mark, non-space char before mark |
| `handoff_prompt` | text, opt | 1 to 1200 chars; the only text field that may contain LF (`\n`) |

### Node keys (canonical order)

| Key | Type / Required | Default / Rule |
|---|---|---|
| `id`, `label`, `category` | ID, text, ID, req | Unique node ID; English `label` 1..40; declared `category` ID (categories have a separate ID namespace) |
| `kind` | enum, opt | Default `step`; allowed: `actor`, `source`, `step`, `gate`, `store`, `sink`, `external` |
| `level` | enum, opt | Default `macro`; allowed: `macro`, `micro` |
| `parent` | ID, conditional | Required iff `level` is `micro` (must name a `macro` node in the same category); forbidden on `macro` |
| `critical` | bool, opt | Default `false`; marks where the system breaks |
| `summary` | text, req | 1 to 160 chars; block job in one sentence |
| `details` | text[], opt | Default `[]`; 0 to 8 items of 1..160 chars; recommended prefixes `In:`, `Out:`, `Rule:`, `Done when:`, `Risk:` |

## IDs and text

- **IDs:** kebab-case `^[a-z][a-z0-9]*(?:-[a-z0-9]+)*$`, at most 64 characters. Keep existing node IDs and labels unchanged on follow-ups unless the user asks to rename.
- **Text:** JSON string with length counted in Unicode code points; valid text is never trimmed or normalized. Rejected if blank (empty or whitespace-only), out of length range, containing any line break (`\n`, `\r`, `\v`, `\f`, `U+0085`, `U+2028`, `U+2029` — LF is allowed only in `handoff_prompt`), containing C0/C1 control characters, or containing lone surrogates.
- **Labels:** Category, node, and edge labels stay in English (non-ASCII triggers a warning). Free text (`title`, `thesis`, `summary`, `details`, `assumptions`, `sharp_question`) follows the user's language.

## Views and folding

- **View names:** `macro` (default for `integrated`) and `micro:<category-id>` (default for `category`).
- **Folding function `up(x)`:** returns `x`'s `parent` if `x` is `micro`, otherwise `x` itself.
- **Macro view:** shows every `macro` node; both ends of every edge map through `up`.
- **Micro view (`focus` F):** shows every node in F (`macro` and `micro`). Only edges with at least one original endpoint in F are kept; endpoints in F stay as-is, while outside endpoints map through `up` and appear as **boundary** nodes.
- **Post-mapping cleanup:** drop any edge whose mapped ends are identical; merge edges sharing `(from, to, kind)` in first-appearance order, keeping the first label and appending ` (+n)` where `n` is the number of merged extras. Declaration order is preserved everywhere, and the generated HTML always contains all views.

## Limits and warnings

Warnings keep exit code `0` and apply only to valid specs. Fix them when cheap; never block delivery on them.

| Warning | Trigger | Quick fix |
|---|---|---|
| `W_CODE_DENSE` | 2+ code signals (backticks, `fn()`, operators, code keywords, `{}`, source filenames, `/paths/`, `snake_case`) in one text field, or 3+ across a node's summary + details (IDs, `next_prompts`, `handoff_prompt` skipped) | Rewrite in plain Director-level functional words without syntax or file names |
| `W_MACRO_CROWDED` | More than 18 `macro` nodes | Demote sub-steps to `micro` under a parent `macro` block |
| `W_CATEGORY_CROWDED` | More than 20 nodes in one category | Split the category or remove redundant sub-blocks |
| `W_ORPHAN_NODE` | Node appears in zero edges | Connect the block to its upstream or downstream flow |
| `W_DISCONNECTED` | Macro view (undirected) has 2+ components | Add the missing cross-category link joining isolated islands |
| `W_CRITICAL_MANY` | More than 5 `critical` nodes | Keep `critical: true` only on the 2 to 5 true failure points |
| `W_LABEL_NON_ENGLISH` | Category, node, or edge label has a char outside `U+0020..U+007E` | Translate labels to ASCII English |
| `W_PROMPT_NAMES` | Prompt does not start with `Use precode-architect.`, lacks exact `title`, or category prompt lacks exact category `label` | Regenerate `next_prompts` using the exact title and category labels |

## Errors and fixes

Errors run in phases (P1 bytes/JSON -> P1b root/schema -> P2 shape -> P3 references/graph). Exit `2` unless marked `exit 3`.

| Code | Fix |
|---|---|
| `E_USAGE`, `E_VIEW_FLAG` | Pass valid non-duplicate flags; do not combine `--validate-only` with `--output-dir`/`--format`; pass `macro` or a declared `micro:<id>` |
| `E_INPUT_TOO_LARGE`, `E_ENCODING` | Keep spec <= 1,048,576 bytes and valid UTF-8 (optional BOM) |
| `E_JSON_SYNTAX`, `E_JSON_DUPLICATE_KEY`, `E_JSON_NONFINITE` | Fix JSON syntax at reported line/col, remove repeated keys in an object, replace `NaN`/`Infinity` |
| `E_SCHEMA_VERSION` | Set `/schema` to `"vibe-blueprint/1"` |
| `E_FIELD_MISSING`, `E_FIELD_UNKNOWN`, `E_FIELD_TYPE` | Add required keys (including `parent` on `micro`), remove/rename unknown keys (use `hint`), match expected JSON type |
| `E_TEXT_BLANK`, `E_TEXT_MULTILINE`, `E_TEXT_CONTROL`, `E_TEXT_LENGTH` | Use non-blank single-line text (LF only in `handoff_prompt`), remove control chars/surrogates, fit length bounds |
| `E_ID_FORMAT`, `E_ENUM`, `E_COUNT` | Use kebab-case IDs (<= 64 chars), allowed enum values, and array counts within bounds |
| `E_PARENT_FORBIDDEN`, `E_QUESTION_SHAPE` | Remove `parent` from `macro` nodes; make `sharp_question` one line ending in a single `?` or `U+FF1F` |
| `E_ID_DUPLICATE`, `E_REF_CATEGORY`, `E_REF_PARENT` | Make category/node IDs unique; reference a declared category and a `macro` parent in the same category |
| `E_EDGE_REF`, `E_EDGE_SELF_LOOP`, `E_EDGE_DUPLICATE` | Reference declared node IDs, remove self-loops (`from == to`), remove duplicate `(from, to, kind, label)` edges |
| `E_CATEGORY_EMPTY`, `E_FOCUS`, `E_PROMPT_KEYS`, `E_MACRO_LIMIT` | Give every category >= 1 `macro` node; match `focus_category` to `view_mode`; match `next_prompts.category` keys to category IDs; keep <= 30 `macro` nodes |
| `E_INPUT_MISSING`, `E_INPUT_READ`, `E_OUTPUT_WRITE`, `E_PYTHON_VERSION` | Exit 3 (`io_error`): verify input/template readability, output folder write permission, and Python 3.11+ |

## Running the renderer

Run a shell command with the standard invocation (try `python3`, `python`, and `py -3` in order and use the first one that reports Python 3.11 or later; quote paths with spaces; always pass `--json`; never pass `--view`; add `--format all` only when the host documents an inline visual channel):

```text
python3 <skill-dir>/scripts/render_blueprint.py --input blueprints/<slug>.blueprint.json --output-dir blueprints/<slug> --json
```

- **Flags:** `--input PATH|-` (required), `--output-dir DIR` (required unless `--validate-only`), `--view macro|micro:<id>`, `--format html|mermaid|widget|all` (omitted writes `blueprint.html` and `blueprint.mmd`), `--validate-only`, `--json`, `--help`.
- **Exit codes & statuses:** `0` (`rendered` or `validated`), `2` (`invalid` or `usage_error` — fix from `errors`, at most 3 total attempts: 1 initial plus 2 retries), `3` (`io_error` — fall back). Exit `1` never happens intentionally.
- **JSON envelope keys (in order):** `ok`, `status`, `schema` (`vibe-blueprint-result/1`), `view`, `output_dir`, `artifacts` (`format`, `path`, `sha256`, `bytes`), `mermaid`, `warnings`, `errors`, `stats` (`categories`, `nodes`, `macro_nodes`, `micro_nodes`, `edges`, `critical`, `view_nodes`, `view_edges`, `boundary_nodes`).
- **Fixed outputs in `--output-dir`:** `blueprint.html`, `blueprint.mmd`, and (with `--format widget|all`) `blueprint.widget.json`.
