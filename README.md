# Agent Skills

Reusable AI agent skills maintained by `dkim453`.

| Skill | Summary | Install |
| --- | --- | --- |
| [`precode-architect`](skills/precode-architect/SKILL.md) | Turn a project idea into one opinionated, director-level blueprint before writing code. | `npx skills add dkim453/agent-skills --skill precode-architect` |

## Precode Architect

Turn a project idea into one opinionated system design you can direct and hand off. The skill works across apps and SaaS, games and their economies, AI automation pipelines, business models and operations, story worlds, and UI/UX. Each block names a job, and each arrow names what moves between blocks. You can follow a single design without reading implementation code or choosing from a menu.

Start with a broad idea and the agent asks one narrowing question per turn. Once the goal has a concrete loop or a specific part to explore, it draws the blueprint. To skip narrowing, send `Decide for me and draw the blueprint.`

## Install

Run this command from the project where you use your agent (or add `--global` / `-g` to install globally).

```sh
npx skills add dkim453/agent-skills --skill precode-architect
```

For a manual installation, copy the entire `skills/precode-architect/` folder into your client's skills directory. Keep its name and contents together so the renderer can locate its template. [Agent Skills specification](https://agentskills.io/specification)

## What a blueprint gives you

The **Integrated (Macro)** view shows how the whole system fits together. A **Category (Micro)** view opens one part, shows its internal blocks, and marks connections to surrounding parts. Each blueprint opens with a short plain-language walk-through and includes a block table, failure points and safeguards, and one English prompt you can paste into your next conversation. Ask for a handoff to a coding AI to get a scoped prompt with testable completion criteria. Ask for a finished piece, such as a scene or a brief a design AI can mock up, and you get the piece first with a short skeleton under it.

With a shell and Python 3.11 or later, the agent saves the blueprint as `blueprints/<slug>.blueprint.json`. The bundled renderer uses the Python standard library and writes the following files beside the spec in `blueprints/<slug>/`.

| File | What you can do with it |
| --- | --- |
| `blueprint.html` | Open an offline, interactive SVG map in a browser. Select a block to trace its connections, or switch categories to zoom in. |
| `blueprint.mmd` | Reuse the Mermaid source of the same view in tools that draw Mermaid. The reply points to the map instead of pasting diagram source. |
| `blueprint.widget.json` | Display the map inline when the host documents a visual channel. The agent requests this optional file for that channel. |

If a shell or Python 3.11+ is unavailable, the agent draws Mermaid by hand in its reply and supplies a follow-up prompt with enough context to continue.

## Example prompts

| Request | Try saying |
| --- | --- |
| Macro | Design a ceramics studio membership that connects trial workshops, fees, kiln capacity, and renewal. |
| Micro | Zoom into just the kiln booking flow. Show how a request becomes a confirmed slot. |
| Comparison verdict | Compare prepaid workshop packs and monthly memberships for this studio. Pick one and draw its operating model. |
| Broad idea | I want to build a mobile game. |

In the studio example, enrollment depends on a real place in the kiln schedule.

```mermaid
flowchart LR
    Trial["Trial Workshop"] -->|"member request"| Capacity{"Kiln Capacity Check"}
    Capacity -->|"available place"| Enroll["Member Enrollment"]
    Enroll -->|"renewal date"| Renew["Renewal Reminder"]
```

To try the renderer from a checkout, run the bundled idle-mining example from the repository root and open `workspace/idle-mining/blueprint.html`.

```sh
python3 -B skills/precode-architect/scripts/render_blueprint.py --input skills/precode-architect/assets/example.blueprint.json --output-dir workspace/idle-mining
```

## Tests

Run the standard-library test suite from the repository root.

```sh
python3 -B -m unittest discover -s tests -v
```

CI tests Python 3.11 and 3.14 on Linux, macOS, and Windows. A separate install smoke test copies the skill into a temporary home and renders the example from a fresh working directory.

## Repository layout

```text
agent-skills/
|-- README.md
|-- LICENSE
|-- .gitignore
|-- .gitattributes
|-- .github/workflows/ci.yml
|-- tests/
`-- skills/
    `-- precode-architect/
        |-- SKILL.md
        |-- LICENSE.txt
        |-- scripts/
        |   `-- render_blueprint.py
        |-- references/
        |   |-- domain-lenses.md
        |   |-- blueprint-format.md
        |   `-- rendering-and-handoff.md
        |-- assets/
        |   |-- blueprint-template.html
        |   |-- blueprint-schema.json
        |   `-- example.blueprint.json
        `-- evals/
            |-- evals.json
            `-- files/
                `-- idle-mining.blueprint.json
```

## License

The repository and the installed skill use the MIT License. [Repository license](LICENSE) and [bundled license](skills/precode-architect/LICENSE.txt)
