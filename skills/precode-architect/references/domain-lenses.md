# Domain lenses

## Contents

- Narrowing funnel
- Universal block grammar
- Lens: automation
- Lens: game
- Lens: product-app
- Lens: story-world
- Lens: business-ops
- Lens: design-ux
- Lens: hybrid
- One sharp question

## Narrowing funnel

Use Mode A only when the request names a broad category, platform, audience, or ambition with no anchor (such as "I want to build a mobile game", "an AI business that makes money", "a productivity app", or "an app for nurses"). Switch to Mode B as soon as any anchor exists:

- (a) a core verb-and-object loop or a genre or model that implies one ("idle game", "membership", "newsletter pipeline");
- (b) two or more parts to connect;
- (c) one part, screen, flow, or scene to zoom into;
- (d) an existing blueprint spec given or referenced;
- (e) a decision handover in any language ("decide for me", "just build it", "don't ask", "you pick");
- (f) four narrowing turns have already happened in this conversation.

When unsure between Mode A and Mode B, pick Mode B and state assumptions.

### Three-rung ladder

Ask for the first missing rung only, in one sentence ending with `?` (or `U+FF1F`). Keep the entire Mode A reply to at most one `?` (or `U+FF1F`) total: end any optional framing sentence with a period—never split the rung question and strawman into two `?` sentences. Keep the whole reply to at most 120 words, run nothing, draw nothing, write no files, and put the skip prompt `Decide for me and draw the blueprint.` (introduced in the user's language) on the very last line with no trailing footnotes, meta-notes, or tool-permission apologies.

1. **Rung 1 — Who and why.** Who it is for and the outcome they want (for money goals: who pays and for what).
   Model: *Who pays for this—I'd default to solo founders paying for a weekly competitor brief; is that it, or who should it be instead?*
2. **Rung 2 — Core loop.** What the user repeats or the main mechanism.
   Model: *What core loop brings players back each session—I'd default to mining resources offline, buying rig upgrades, and resetting for permanent multipliers; is that it, or what should it be instead?*
3. **Rung 3 — Skeleton-changing constraint or zoom scope.** Ask only if the answer would alter a Macro block or category link; otherwise enter Mode B.
   Model: *Will players ever trade items with each other—I'd default to strictly single-player progress with async leaderboards; is that it, or what should it be instead?*

### Strawman rule, exits, and handover

- **One strawman at most.** Carry at most one concrete default from the domain lens followed by an open correction (`I'd default to <hypothesis>; is that it, or what should it be instead?`). Never offer two candidates, numbered/bulleted choices, "Would you prefer X or Y?", stacked questions, or tool/stack/platform/budget/timeline questions unless that fact changes the Macro skeleton.
- **Exits.** Handover phrases or `Decide for me and draw the blueprint.` enter Mode B immediately with assumptions. "I don't know" or "not sure" accepts the strawman for that rung and advances. Never re-ask an answered rung. After four narrowing turns, Mode B is mandatory with open rungs turned into assumptions.
- **Handover to Mode B.** Re-run Step 0 after every user reply. The first Mode B blueprint builds directly on the user's answers and never restates answered rungs as assumptions.

### Good and banned narrowing questions

- **Good (game):** Who is this game for—I'd default to commuters playing three-minute puzzle bursts; is that it, or who should it be instead?
- **Good (automation):** Who pays for this workflow—I'd default to indie makers buying a weekly curated trend brief; is that it, or who should it be instead?
- **Good (product-app):** What recurring headache should this app solve first—I'd default to shift handoff checklists for small clinic teams; is that it, or what should it be instead?
- **Good (business-ops):** What single repeatable offer drives revenue here—I'd default to a monthly neighborhood studio membership with booked bench hours; is that it, or what should it be instead?
- **Good (story-world):** What central conflict keeps readers turning the page—I'd default to an investigator uncovering a coastal town's buried pact; is that it, or what should it be instead?
- **Good (design-ux):** What single first-session win proves the app's value—I'd default to logging one habit in under thirty seconds; is that it, or what should it be instead?
- **Banned — menu:** Which genre do you want: (1) idle miner, (2) roguelike deckbuilder, or (3) match-three puzzle?
- **Banned — two questions:** Who is your target audience, and how do you plan to monetize them in month one?
- **Banned — stack question:** Should we build the mobile client with Unity or Flutter, and host the backend on Firebase?
- **Banned — questionnaire:** Please tell me your target user, core loop, target platform, monthly budget, and launch deadline.
- **Banned — hidden "X or Y":** Would you prefer a B2B subscription dashboard or a one-time consumer mobile app?

## Universal block grammar

Map every system into five functional slots using the seven node kinds and three edge kinds:

| Slot | Node kinds | Role in the skeleton |
|---|---|---|
| Trigger / Entry | `actor`, `source`, `external` | Who acts, where inputs originate, or which outside party initiates or settles work |
| Core Rule / Engine | `step` | Transforms, ranks, routes, drafts, or executes domain logic |
| State / Truth | `store` | Authoritative ledger, queue, vault, inventory, or canon record |
| Guardrail / Check | `gate` | Approval, validation, rate limit, conflict rule, or anti-abuse check |
| Output / Loop | `sink` + closing edge | Consumes value or delivers output, with `flow`, `value`, or `signal` feeding back |

**Block naming rule.** Show 8 to 15 visible blocks per view, each with one job. Name every block with a Title Case English noun phrase that says the job (`Payment Gate`, `Trend Scraper`, `Approval Queue`). Mark 2 to 5 blocks `critical` where the system breaks. Use `flow` for moving work/items, `value` for money/currency/stock, and `signal` for triggers, notices, or check results.

**Macro vs. Micro scope.** In the Macro view, connect 3 to 6 categories so cross-layer loops stay visible in one picture. In the Micro view, zoom into the single focus category and keep outside systems strictly as boundary blocks rather than expanding their internals.

## Lens: automation

- **Default skeleton:** Gated Scheduled Pipeline (collect, rank, draft, human gate, deliver, learn).
- **Default categories (4):** Intake, Synthesis, Approval & Guardrails, Delivery & Feedback.
- **Typical blocks (11):** Source Feed (`source`), Rate Limiter (`gate`), Signal Collector (`step`), Raw Queue (`store`), Theme Ranker (`step`), Draft Builder (`step`), Spend Cap (`gate`), Human Review Gate (`gate`), Send-Once Guard (`gate`), Publisher (`sink`), Outcome Tracker (`step`).
- **Critical points (3):** Human Review Gate (blocks unreviewed public blasts), Spend Cap (halts runaway usage), Send-Once Guard (stops duplicate sends after delivery timeouts).
- **Key Macro coupling:** Outcome Tracker feeds engagement signals back into Theme Ranker so future runs improve without manual tuning.
- **Mode A Rung 1 strawman:** solo indie maker publishing one weekly curated brief for subscribers.
- **Mode A Rung 2 strawman:** collect daily signals, rank top items, draft an issue, approve, and send.
- **Best sharp question:** Must a human approve every issue before it goes out?

## Lens: game

- **Default skeleton:** Server-Ledger Core Loop (local play loop, monetization sinks, server authority).
- **Default categories (3):** Currency Loop, Monetization, Cloud Save & Anti-Cheat.
- **Typical blocks (13):** Player (`actor`), Idle Faucet (`source`), Soft Wallet (`store`), Upgrade Sink (`sink`), Progression Wall (`gate`), Prestige Reset (`step`), Offer Engine (`step`), Payment Gate (`gate`), Ad Reward Gate (`gate`), Time Warp Shop (`sink`), Hard Currency Ledger (`store`), Time Authority (`source`), Anti-Cheat Gate (`gate`).
- **Critical points (4):** Payment Gate (one-time receipt settlement), Hard Currency Ledger (server-owned truth), Time Authority (blocks device clock spoofing), Anti-Cheat Gate (clamps impossible saves).
- **Key Macro coupling:** Monetization feeds verified gems into the server-owned Hard Currency Ledger, Time Warp Shop turns gems into bounded soft-currency progress, and Time Authority feeds both offline production and anti-cheat bounds.
- **Mode A Rung 1 strawman:** casual mobile players seeking two-minute daily progression bursts.
- **Mode A Rung 2 strawman:** mine soft currency, buy faster upgrades, hit a wall, and prestige for permanent multipliers.
- **Best sharp question:** Will players ever trade currencies or items with each other?

## Lens: product-app

- **Default skeleton:** Role-Gated Workflow App (operator workspace, authoritative state, conflict guard, async notices).
- **Default categories (4):** Workspace UI, Core Workflow, Permissions & Integrity, Notifications & Integrations.
- **Typical blocks (11):** Operator (`actor`), Work Queue (`store`), Detail Panel (`step`), Action Bar (`step`), Role Gate (`gate`), Conflict Guard (`gate`), Primary Record (`store`), Audit Log (`store`), Alert Router (`step`), Notification Inbox (`sink`), External Partner (`external`).
- **Critical points (3):** Role Gate (blocks unauthorized actions), Conflict Guard (rejects stale or duplicate concurrent decisions), Audit Log (preserves verifiable history).
- **Key Macro coupling:** Workspace decisions always cross Role Gate and Conflict Guard before mutating Primary Record, which then emits signals to Alert Router and Notification Inbox.
- **Mode A Rung 1 strawman:** small B2B operations teams tracking recurring approvals without spreadsheets.
- **Mode A Rung 2 strawman:** receive a pending item, review evidence, approve or reject, and trigger fulfillment.
- **Best sharp question:** Can two reviewers act on the same item at the same time?

## Lens: story-world

- **Default skeleton:** Causal Lore Engine (factions, canon bible, scene triggers, branching consequences).
- **Default categories (4):** Factions & Cast, World Rules & Canon, Plot Arc & Scenes, Release & Continuity.
- **Typical blocks (10):** Protagonist (`actor`), Faction Agenda (`source`), Clue Discovery (`step`), Mistaken Belief (`store`), Canon Bible (`store`), Continuity Gate (`gate`), Branching Rule (`gate`), Forced Choice (`step`), Consequence Ledger (`store`), Episode Release (`sink`).
- **Critical points (3):** Continuity Gate (blocks contradictions against established canon), Branching Rule (prevents untrackable timelines), Consequence Ledger (ensures choices reshape later arcs).
- **Key Macro coupling:** Faction Agenda plants clues that collide with Mistaken Belief, forcing a choice recorded in Consequence Ledger that updates future scenes and Canon Bible.
- **Mode A Rung 1 strawman:** serialized mystery readers who enjoy piecing clues together across weekly chapters.
- **Mode A Rung 2 strawman:** surface one clue per chapter, test a belief, and force a costly choice.
- **Best sharp question:** Can a major choice permanently lock out later story branches?

## Lens: business-ops

- **Default skeleton:** Capacity-Bounded Growth Loop (acquisition, conversion, constrained fulfillment, retention).
- **Default categories (4):** Acquisition, Conversion & Billing, Fulfillment & Capacity, Retention & Renewal.
- **Typical blocks (11):** Prospect (`actor`), Lead Channel (`source`), Trial Offer (`step`), Enrollment Gate (`gate`), Payment Settlement (`external`), Capacity Cap (`gate`), Schedule Ledger (`store`), Service Delivery (`step`), Member CRM (`store`), Renewal Loop (`step`), Churn Recovery (`sink`).
- **Critical points (3):** Capacity Cap (prevents overselling beyond real fulfillment limits), Enrollment Gate (matches promise to tier rules), Churn Recovery (catches failed renewals before cancellation).
- **Key Macro coupling:** Capacity Cap directly constrains Enrollment Gate and Renewal Loop so membership promises never exceed real studio, staff, or inventory throughput.
- **Mode A Rung 1 strawman:** local repeat customers paying a monthly fee for predictable access.
- **Mode A Rung 2 strawman:** run a low-friction trial, convert to recurring membership, fulfill within capacity, and renew.
- **Best sharp question:** Does a hard physical or staffing ceiling throttle new signups automatically once capacity fills?

## Lens: design-ux

- **Default skeleton:** State-Complete User Journey (entry framing, guided action, recovery guards, measurable win).
- **Default categories (4):** Entry & Framing, Core Interaction, State & Recovery, Feedback & Handoff.
- **Typical blocks (10):** End User (`actor`), Entry Screen (`source`), Empty State (`step`), Primary Canvas (`step`), Input Validation (`gate`), Recovery Path (`gate`), Draft State (`store`), Confirmation Moment (`step`), First Small Win (`sink`), Design Spec Contract (`store`).
- **Critical points (3):** Input Validation (prevents silent failure before commitment), Recovery Path (handles empty, loading, timeout, and offline interruption), First Small Win (delivers visible payoff before drop-off).
- **Key Macro coupling:** Empty State and Draft State route through Input Validation and Recovery Path so every interrupted attempt still reaches Confirmation Moment and First Small Win.
- **Mode A Rung 1 strawman:** first-time mobile users who drop off during long setups.
- **Mode A Rung 2 strawman:** land on a guided empty state, complete one tiny action, see instant payoff, and unlock the workspace.
- **Best sharp question:** Must the flow recover cleanly if the user loses connection mid-task?

## Lens: hybrid

Use `hybrid` when a project spans two equal domains (for example, a live-ops game paired with a creator marketing funnel, or a serialized story IP with recurring commerce). Keep the dominant lens's 3 to 6 categories and import the secondary lens's critical gate plus at most two bridging blocks—never concatenate two full category trees.

- **Default skeleton:** Dominant Spine with Bridged Secondary Gate.
- **Default categories (4):** Primary Loop, Secondary Bridge, Shared Trust & Gates, Outcomes & Retention.
- **Typical blocks (10):** Primary Actor (`actor`), Core Trigger (`source`), Main Engine (`step`), Shared State (`store`), Secondary Hook (`step`), Cross-Domain Gate (`gate`), Integrity Check (`gate`), Value Sink (`sink`), Attribution Log (`store`), External Channel (`external`).
- **Critical points (3):** Cross-Domain Gate (keeps secondary incentives from breaking primary balance), Integrity Check (guards shared identity or currency), Attribution Log (verifies cross-layer impact).
- **Key Macro coupling:** Secondary Hook passes through Cross-Domain Gate and Integrity Check before writing to Shared State, preventing spillover exploits in the primary loop.
- **Mode A Rung 1 strawman:** one core audience experiencing a unified product rather than two disconnected systems.
- **Mode A Rung 2 strawman:** complete the primary loop, cross one controlled bridge into the secondary layer, and return value.
- **Best sharp question:** Does the primary loop always override the secondary layer when their rules conflict?

## One sharp question

Ask at most one sharp question after the Blocks table and "Where it breaks" bullets, written as a single sentence ending with `?` (or `U+FF1F`) and mirrored in `sharp_question`. Ask zero questions when the user forbade them or when no open unknown changes the Macro skeleton.

- **The test:** Would the answer add, remove, or rewire a Macro block or a cross-category link? If it only affects tuning, copy, or implementation details, turn it into an assumption instead.
- **Placement:** Immediately after "Where it breaks" and before `**Next time**`, as one plain sentence with no preamble or sub-questions.
- **Good:** *Should gems ever move from one player to another?* (Decides whether a trade ledger and anti-laundering gate exist.)
- **Good:** *Must a human approve every newsletter draft before delivery?* (Decides whether a critical approval gate sits on the main path.)
- **Bad:** *What color palette and font size should the dashboard use?* (Visual styling detail; does not change Macro blocks.)
- **Bad:** *Should we use a relational or document store, and which email provider do you prefer?* (Tool menu plus two stacked questions.)
