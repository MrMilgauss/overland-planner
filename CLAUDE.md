# Overland Route Planner

Source of truth for requirements: `REQUIREMENTS.md` (hard constraints HC-1..HC-5 are non-negotiable).

## Development Paradigm

This project follows the **object-oriented** paradigm. Use @nw-software-crafter for implementation.

## Mutation Testing Strategy

This project uses **per-feature** mutation testing. Runs after refactoring during each delivery, scoped to modified files. Kill rate gate: >= 80%. This is a project rule: it stays on although nWave 4 switches mutation testing off by default.

<!-- BEGIN nWave-beta-section (managed by nwave-ai; do not edit) -->

## nWave (beta) — How to Work in This Project

Four routes are open to a Request:
- Spine waves (whole-feature default): wave gates, independent review and
  source-blind EXAMINE where applicable; durable authorities. Evolution retains
  lasting facts; integration closes delivered work.
- Host-led nwdes steps: the root runs roles with generated prompts; roles record typed
  values with kind verbs and close; nwdes writes the records, launches no model, and
  the host keeps no role reply. Public oracle before code. See nw-nwdes, nwdes --help.
- Express: one executor, steps recorded by nwexpress, independent review always (nw-express).
- Working directly: fastest; nothing attests the result.

The LLM chooses the route by what survives and the cost of late refusal,
and invokes the applicable waves. The final whole-candidate review and integration happen once per Request; per-slice reviews give early feedback, not final approval.
Each Request opens with the LLM's working S/M/L assessment and why; it never decides the route.
The LLM revises it as evidence changes and suggests the fastest route that
keeps what must survive; the user decides scope and trade-offs.
Working directly remains open when little must survive.
Human WIP limit: 4. Finish open work before starting new work.
One close receipt closes only that invocation: keep ready work moving; a refused close is unfinished work.
When a review or EXAMINE rejects work, or new work is ready, the Lane flow
of the nw-throughput skill holds what comes next.
Whichever route this Request takes, say which one.

| User wants... | Load / run |
|---|---|
| Validate a problem, compare directions, clarify jobs and journeys | `/nw-discover`, `/nw-diverge`, `/nw-discuss` |
| Architecture and reuse, operational constraints | `/nw-design`, `/nw-devops` |
| Public oracle, dispatch one Request | `/nw-distill`, `/nw-deliver` |
| Fix one observed defect | `/nw-bugfix` |
| Review an artifact or diff, reduce test noise | `/nw-review`, `/nw-optimize-tests` |
| Resume after an interruption | `git worktree list`; per lane `nwdes document read --kind feature --feature NAME --name handoff.json`; skill `nw-nwdes` |
| Parallel lanes, thin slices | `nw-swarm`, `nw-throughput`, `nw-product-value-slicing` |
| S/M/L evidence, splitting a Request | skill `nw-auto` |
| Anything else (methodology, routing, upgrade) | skill `nw-buddy` |

**Batch independent tool calls in one turn (one per turn is a violation); sequence only when one result feeds the next.**

### Asking the User a Question

Fixed shape, every time: **context** -> **recommendation** -> **options** (each
with its consequence/risk) -> one direct question. Real section headers and
bold labels — never a wall of text. User-facing output follows **ASD-STE100**
(Simplified Technical English).

Owner answer pending: independent ready work continues; only dependent work waits. Boundary and durable record: `nw-auto` §4.

- Disk: scratch only in an ignored `.scratch/` folder in the lane or workspace; it goes with the lane once declared disposable.
- Evidence is source in git, a receipt and a verdict; never a binary, a cache or a copy of a tree.
- One owner per build directory. Detail: skill `nw-throughput`.

### Communication

<!-- GENERATED:communication-rules START — source of truth: nwave_ai.platform.effective_config() (ADR-CFG-001 Slice 2 -- ~/.nwave/config.json + .nwave/config.json); do not hand-edit (docgen renders this region) -->
- Communication verbosity: **standard**
- Commit attribution: **enabled**
<!-- GENERATED:communication-rules END -->

### Privacy — Non-Negotiable

nWave stores workflow data locally and collects no telemetry. Jev, a remote question service, is **off** for this project (`"jev": "unauthorized"` in `.nwave/config.json`); when on, it sends only permitted data classes. Switch it with `"jev": "authorized"` or `"jev": "unauthorized"` in `.nwave/config.json`. `TYPESAFE_API_KEY` is only Jev's technical prerequisite, not its authorization. Feedback via GitHub Issues is welcome, never required.

<!-- END nWave-beta-section -->
