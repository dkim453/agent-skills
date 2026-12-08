# Rendering and handoff

## Contents

- Pick the channel
- Inline widget
- Hand-written Mermaid
- Answer skeletons
- Coder handoff
- Anti-drift check

## Pick the channel

Check two facts before rendering:

- **P (Python renderer available):** a shell is available and `python3 --version` (falling back to `python --version`, then `py -3 --version`, in that order) reports 3.11 or later. Run each check as a single standalone command—never chain commands or use shell variable assignments—and always read reference files with your file reader rather than the shell.
- **W (documented inline visual channel):** the host explicitly documents one, and only by (a) a tool in your tool list whose description says it renders HTML or visuals inline in the conversation, or (b) an inline-widget tag documented in your instructions, such as `<GenerateWidget type="inline_visualization" height="600px">`. Never emit an undocumented tag.

Choose the delivery path in this order:

1. **P and W:** run the renderer with `--format all --json`, then send `blueprint.html` or the exact `html` from `blueprint.widget.json` through the documented channel, and add `Interactive map: <html-path from artifacts>`. No diagram source goes in the chat either way. If delivery fails after a successful render, keep the spec and rendered artifacts, add one plain line saying the inline view failed (placed right after the `Interactive map:` line, never above the bold Verdict on line 1), and use the with-spec Next-time prompt.
2. **P only:** run the renderer with `--json` and add `Interactive map: <html-path from artifacts>`. The envelope's `mermaid` stays in `blueprint.mmd`, out of the chat.
3. **Errors during render:** on exit `2`, fix the spec or command from `errors` and rerun (at most 3 total attempts: 1 initial plus 2 retries); on exit `3` or unrecoverable failure, fall back.
4. **Fallback (no P or render failed):** write the Mermaid by hand, emit no `Interactive map:` line, claim no HTML or spec path, use the without-spec Next-time prompt, and add one plain line saying the interactive map was skipped and why—placed right after the `mermaid` block, never above the bold Verdict on line 1. Without `P`, write no spec file; if `P` holds and rendering fails into fallback, remove a newly created unrendered spec or restore an existing user spec to its prior valid content (never delete an existing spec and never leave an invalid edit on disk).

- **Notice placement:** any one-line notice (`inline view failed` or `interactive map was skipped`) always goes right after the `Interactive map:` line (or right after the `mermaid` block when no map exists), never before the bold Verdict on line 1.

## Inline widget

`blueprint.widget.json` carries `schema` (`vibe-blueprint-widget/1`), `tag`, `title`, `view`, `html` (identical to `blueprint.html`), and `mermaid`.

- **Tool channel:** if the documented inline-visual tool accepts a file path, pass `blueprint.html`. If it requires raw HTML, pass the exact verbatim `html` string from `blueprint.widget.json`—never synthesize, truncate, or summarize stub HTML.
- **Tag channel:** wrap the exact verbatim `html` string from `blueprint.widget.json` in the host's documented tag (never synthesize or summarize stub HTML). Treat `tag` inside `blueprint.widget.json` as a hint only; always obey the host's own documentation.
- **On failure or payload limit:** if verbatim transfer fails or exceeds channel limits, do not print raw HTML or send stub HTML. Treat delivery as failed: keep the spec and rendered artifacts, fall back immediately to `Interactive map: <html-path from artifacts>` and one plain line noting the inline view failed (placed right after the `Interactive map:` line, never above line 1), and use the with-spec Next-time prompt.

## Hand-written Mermaid

Use only these rules—never add `%%{init}`, `click`, `style`, `linkStyle`, or comments:

1. **Header & format:** line 1 is `flowchart LR`; LF endings, one final LF, no trailing spaces.
2. **IDs:** nodes are `N0001`, `N0002`, … (1-based declaration order); categories are `C0001`, `C0002`, …
3. **Subgraphs:** for each category with at least one shown node, emit `  subgraph C####["<label>"]`, each shown node indented four spaces, then `  end`.
4. **Node shapes:** `<ID><open><escaped label><close>` using: `actor` `(["` `"])`; `source` `>"` `"]`; `step` `["` `"]`; `gate` `{"` `"}`; `store` `[("` `")]`; `sink` `[/"` `"\]`; `external` `[["` `"]]`.
5. **Edges (after all subgraphs):** `  <from> <arrow>|"<escaped label>"| <to>`, with `-->` (`flow`), `==>` (`value`), or `-.->` (`signal`).
6. **Class lines (last):** if critical nodes exist, emit `  classDef critical stroke-width:3px,stroke:#c0392b` and `  class <IDs> critical`; if boundary nodes exist, emit `  classDef boundary stroke-dasharray:5 4` and `  class <IDs> boundary` (comma-separated, no spaces).
7. **13-character escape table (one pass over every category, node, and edge label, including ` (+n)`):**

```text
"  #34;     #  #35;     &  #38;     :  #58;     ;  #59;     <  #60;     >  #62;
[  #91;     ]  #93;     `  #96;     {  #123;    |  #124;    }  #125;
```

### Checklist and minimal example

- Starts with `flowchart LR`, zero extra directives or comments.
- Every label is double-quoted and escaped with the 13-character table (including `:`).
- Every subgraph closes with `  end`; edges come after all subgraphs; `classDef`/`class` lines come last.

```mermaid
flowchart LR
  subgraph C0001["Intake #38; Review"]
    N0001>"Trend Feed"]
    N0002{"Approval Gate"}
  end
  subgraph C0002["Delivery"]
    N0003[/"Digest Sender"\]
  end
  N0001 -->|"ranked draft"| N0002
  N0002 -.->|"approved issue"| N0003
  classDef critical stroke-width:3px,stroke:#c0392b
  class N0002 critical
```

## Answer skeletons

### Integrated (Macro) skeleton

```text
**<Title>: <Named Skeleton>.** <One sentence on why this shape wins for this user.>
(Only if comparison was asked: up to two unnumbered `Not <X>, because <Y>.` lines.)
Assumptions: <a>; <b>. (0 to 3; omit line if none)
How it fits: <Two to four plain sentences: the main path, the hand-offs between categories, the critical blocks.>
[Inline widget, only when the host documents one]
Interactive map: <html-path from artifacts> (on fallback: the hand-written mermaid block instead)
| Block | Job | Hands off to |
|---|---|---|
| <Block> | <One-sentence job> | <Downstream block(s)> |
(Add a fourth `| Done when |` column with one testable sentence per block when handoff was requested.)
- **<Critical Block>**: <What goes wrong> → <What guards it>. (2 to 5 bullets)
<Zero or one sharp question ending in ?>
**Next time**
(one text block: the Category prompt, or the coder handoff prompt when handoff was requested)
```

### Category (Micro) skeleton

```text
**<Title>: <Named Micro Skeleton>.** <One sentence on why this boundary holds.>
Assumptions: <a>. (0 to 3; omit line if none)
How it fits: <Two to four plain sentences: the path through the category and what crosses its boundary.>
[Inline widget, only when the host documents one]
Interactive map: <html-path from artifacts> (on fallback: the hand-written mermaid block instead)
| Block | Job | Hands off to | Done when |
|---|---|---|---|
| <Block> | <One-sentence job> | <Next block> | <One testable sentence> |
- **<Critical Block>**: <What goes wrong> → <What guards it>. (2 to 5 bullets)
<Zero or one sharp question ending in ?>
**Next time**
(one text block: the Integrated prompt, or the coder handoff prompt when handoff was requested)
```

### Piece-first skeleton

```text
**<Title>: <Named Piece>.** <One sentence on why this shape works for this user.>
Assumptions: <a>. (0 to 3; omit line if none)
<The piece itself: story text or copy as plain prose, or a design-AI brief in one text block.>
| Block | Job | Hands off to |
|---|---|---|
| <Part the piece rests on> | <One-sentence job> | <Next part> |
(At most 8 rows, then at most two `- **<Block>**: <What goes wrong> → <What guards it>.` bullets.)
<Zero or one sharp question ending in ?>
**Next time**
(one text block: the no-spec Category or Integrated prompt that draws the map)
```

## Coder handoff

When the user asked to hand the work to an AI coder, this prompt is the one `text` block under `**Next time**`. For a design AI, the same shape is the piece itself and opens a piece-first answer. Keep it in English, never begin it with `Use precode-architect.`, and name no language, framework, library, database, or vendor the user did not name.

```text
Goal: <One sentence stating the outcome for this category.>
Scope: <Exact Category label> only.
Blocks:
- <Block 1>: <Job in plain words>. Done when: <One testable condition>.
- <Block 2>: <Job in plain words>. Done when: <One testable condition>.
Rules:
- <Non-negotiable invariant or critical guardrail in plain words.>
Do not touch: <Outside categories and boundary blocks kept read-only or stubbed.>
Leave to you: Stack, file layout, libraries, data structures, and internal APIs.
Report back: Show a short summary of what works against each Done-when check and any blocked boundary contract.
```

For a design AI, replace the last two lines with: `Leave to you: Visual style, layout grid, and component choices.` / `Report back: Show one mock per screen and state, checked against each Done-when check and any blocked boundary.`

## Anti-drift check

Run these nine yes-or-no checks before sending any reply:

1. **One verdict on line 1?** Does the bold Verdict open line 1 naming a single skeleton (with at most two `Not X, because Y.` lines only when comparison was requested), with zero greetings, notices, or preambles above it?
2. **No menus?** Are there zero numbered/lettered options, zero "Option A/B", zero "alternatively", and zero "X or Y" tool or approach picks?
3. **Question cap?** Is there at most one sharp question after the Blocks table (and zero if the user forbade questions)?
4. **No unrequested code or vendors?** Are all code syntax blocks, unrequested file names, stacks, and vendors absent?
5. **Stable IDs on follow-up?** When updating an existing spec, were every prior node ID and label kept unchanged?
6. **Honest prompts and paths?** Is there exactly one Next-time prompt, matching the spec verbatim, with no `mermaid` block when an HTML map exists, zero HTML or spec paths claimed on fallback, and no unrendered or invalid spec left on disk?
7. **Clean Mode A?** If narrowing, did you avoid running the renderer, writing a spec, drawing Mermaid, or printing a Blocks table, staying <= 120 words with a single `?` total and the skip line strictly last?
8. **Concise, offer-free, and footnote-free?** Is prose outside fences and table rows (a prose piece excluded) <= 450 words, with zero closing offers ("Want me to…", "Let me know if…") and zero tool-permission apologies or trailing footnotes after `**Next time**` or the Mode A skip line?
9. **Piece first?** When the user asked for a finished piece (a scene, copy, or a design-AI brief), does the complete piece come right after the Assumptions line, with the short skeleton below it and no spec, map, or Mermaid unless the map was asked for?
