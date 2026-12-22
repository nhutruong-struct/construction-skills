# Construction Skills · v0.36.0

**Role-based onboarding skill packs, an offline web guide and a local MCP Hub that help construction professionals, and the AI assistants supporting them, do real project work safely.**

[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE) [![CI](https://github.com/nhutruong-struct/construction-skills/actions/workflows/contracts.yml/badge.svg)](https://github.com/nhutruong-struct/construction-skills/actions/workflows/contracts.yml) [![Live guide](https://img.shields.io/badge/guide-live-brightgreen.svg)](https://nhutruong-struct.github.io/construction-skills/)

**[Open the live guide](https://nhutruong-struct.github.io/construction-skills/)** · [Documentation](docs/) · [Roadmap](ROADMAP.md) · [Contributing](CONTRIBUTING.md) · [Security](SECURITY.md)

> [!NOTE]
> The skill content and most documentation follow **Vietnamese** practice and are written mostly in **Vietnamese**. The guide has an English display mode. Scope is **civil buildings with reinforced concrete structures**; bridges, roads, utility infrastructure and industrial plants are not covered. See [Status and limitations](#status-and-limitations).

## Contents

- [Why it exists](#why-it-exists)
- [What is inside](#what-is-inside)
- [Quick start](#quick-start)
- [Example](#example)
- [Revit, AutoCAD and Navisworks](#revit-autocad-and-navisworks)
- [How it is organised](#how-it-is-organised)
- [Verification](#verification)
- [Status and limitations](#status-and-limitations)
- [Documentation](#documentation)
- [Contributing, security and support](#contributing-security-and-support)
- [License](#license)

## Why it exists

A person who starts a new construction role has to learn the documents, the checks and the hand-over habits of that role quickly, and an AI assistant that helps them needs the same context. Construction Skills packages that context as plain files: what each role produces, what sources it needs, what to ask the mentor in the first week, and which checks to run before a number is passed on.

It is for new and changing professionals (engineers, QS, BIM, QA/QC, site and office staff), their mentors, and people who set up AI assistants for them. Everything it produces is a **draft for a qualified person to review**. It never replaces sign-off, approval or acceptance.

## What is inside

- **38 roles** across management, design, site, commercial and support. Each role has a first-week checklist, a ledger (CSV) template and a worked practice case. See the [role catalog](docs/vi-roles.md).
- **97 skill packs** in `skills/`: the 38 role packs plus workflow and review packs (for example rebar schedules, clash review, handover audit) and the Revit, AutoCAD and Navisworks skills. The first-week checklist, ledger template and practice case belong to the 38 role packs, not to every pack.
- **Guided onboarding.** Describe your job in plain language and the guide picks a first assignment and walks through it one step at a time. It can also export a portable `vn-nhan-viec.zip` bundle for use in any chat assistant.
- **Professional reviews** for quantity takeoff, rebar schedules (BBS), 4D/5D cost and schedule links, clash review with BCF, CDE delivery, IFC/IDS checks and handover (COBie/FM). Each review can be re-run from the command line on the bundled synthetic data.
- **Local MCP Hub** that reads registered project files and runs those checks. In `read_only` mode it only reads.
- **Desktop bridges** for Revit, AutoCAD and Navisworks, with a plan, a preview, a person's approval and a readback after each change.
- **Reproducible evidence.** Acceptance reports, an Excel workbook and JSON results are stored in the repository next to the source data.

## Quick start

### 1. Browser guide (no install)

Open the [live guide](https://nhutruong-struct.github.io/construction-skills/), or download the repository and open `index.html`. The page works fully offline.

### 2. Any AI chat

In the guide, choose your role or describe your job, then download the `vn-nhan-viec.zip` bundle and give it to your chat assistant. The bundle works without any tools: the assistant coaches you using the role's first-week plan and practice case, and drafts only. See [onboarding](docs/onboarding.md).

### 3. Agent Skills

Each folder in [`skills/`](skills/) is a self-contained pack with a `SKILL.md` (front matter, procedure, references and examples). Use a pack directly in an assistant that supports skills, for example [`vn-quantity-surveyor`](skills/vn-quantity-surveyor/SKILL.md) for a QS or [`live-revit`](skills/live-revit/SKILL.md) for Revit. List and validate every pack with:

```shell
python -m servers.catalog
```

### 4. MCP Hub

Requires Python 3.13. From the repository root, in a dedicated virtual environment:

```shell
python -m pip install -r requirements-phase1.txt
python -m servers.hub --project demo --mode read_only
```

The Hub starts over stdio in read-only mode and waits for an MCP client. A host calls `onboarding_start` to identify the user's role and `onboarding_step` to guide each step. Guides: [connecting and testing over MCP](docs/mcp-wire.md), [IFC, IDS, BCF and DXF examples](docs/file-workers.md), [schedule, quantity and cost tables](docs/tables.md), [offline installation](docs/setup.md).

| Mode | Behavior |
|---|---|
| `read_only` | Reads and analyses project data. No changes. |
| `mock_mode` | Uses a separate simulated store. Never attaches to Autodesk processes. |
| `plan_and_approve` | Every change needs a plan reviewed and approved by a person at a trusted terminal. |

## Example

The quantity surveyor pack ships with a practice case on synthetic data:

> Take off the level-4 floor slab in zone A: 420 m², 150 mm thick, minus openings of 20 m². Accepted cumulative volume is 56 m³ and the previous period was 40 m³. What is recorded for this period?

The assistant does not hand over the answer. It first asks which measurement rules and which previous-period sign-off apply, and asks you to try the case. The reference result is a design volume of (420 − 20) × 0.15 = 60 m³, but the amount recorded for the period is the accepted cumulative minus the previous cumulative: 56 − 40 = **16 m³**. Rows with two valid versions, a missing deduction rule or a falling cumulative are set aside and passed to the lead QS and the designer. The full case is in the [QS first-week plan](skills/vn-quantity-surveyor/references/first-week.md) and the [ledger template](skills/vn-quantity-surveyor/templates/ledger.csv).

## Revit, AutoCAD and Navisworks

Desktop access is optional and always under human control.

- **Your assistant already has RevitBridge or AutoCADBridge:** use the [Revit skill](skills/live-revit/SKILL.md) or the [AutoCAD skill](skills/live-autocad/SKILL.md) directly. The assistant verifies the session and document, calls the available tools and checks the results.
- **Navisworks, or a project that uses the Construction Skills add-ins:** follow the [Phase 2 guide](docs/phase2.md) and the add-in notes for [Revit](native/Revit/README.md), [AutoCAD](native/AutoCAD/README.md) and [Navisworks](native/Navisworks/README.md). The [Navisworks skill](skills/live-navisworks/SKILL.md) covers the assistant's side.
- Changes use the `plan_and_approve` mode: a plan is bound to one proposal, expires, and is approved by a person. Changes made inside Autodesk applications are **not** rolled back automatically.

Supported versions and what has been tested are listed in [Status and limitations](#status-and-limitations).

## How it is organised

| Path | Contents |
|---|---|
| `skills/` | Skill packs: one folder per role or workflow, with `SKILL.md`, `skill.json`, references and templates |
| `servers/` | MCP Hub, review engines, routing and the guide builder |
| `native/` | C# add-ins for Revit, AutoCAD and Navisworks |
| `schemas/` | Tool catalog, skill schema, routing rules and locked MCP protocol schemas |
| `examples/` | Synthetic datasets and reproducible trials |
| `docs/` | Guides, acceptance reports and the [architecture blueprint](docs/MASTER-BLUEPRINT.md) |
| `tests/` | Python and browser test suites |
| `index.html` | Offline guide, generated by `python -m servers.guide` |

The guide, the Hub and the portable bundle are all built from the same skill folders, so they share one version number.

## Verification

[Acceptance report v0.36.0](docs/acceptance-35.md) · [Excel workbook](examples/workbench/assurance-results.xlsx) · [JSON results](examples/workbench/assurance-results.json)

The offline checks run on **synthetic data** and cover:

- **108 assignment prompts** (36 records × 3 phrasings: original, reworded, new task): each must be routed to the right command, role and skill. This checks routing, not complete end-to-end work.
- **324 stop scenarios** (the 108 prompts × 3 cases where the system must stop: missing source, read permission not confirmed, target not chosen).
- **12 handover chains** between roles, including recalculation after a source is corrected.

Re-run them with (about two minutes or more):

```shell
python -B -m examples.workbench.assurance --verify
```

Continuous integration ([workflow](.github/workflows/contracts.yml)) runs lint, the Python suite, the offline replays, the browser tests and the Windows add-in tests. To run the suites yourself, see [CONTRIBUTING.md](CONTRIBUTING.md).

## Status and limitations

Pre-1.0. Be aware of the following before relying on it:

- **Not field-verified.** All sample data is synthetic. The 38 roles still await trials in a real organization ([field verification](docs/field.md)). Validate every result against your project's own records and applicable standards.
- **Vietnamese practice and language.** Content follows Vietnamese standards and working habits and is mostly in Vietnamese, with an English display mode in the guide.
- **Scope.** Civil buildings with reinforced concrete structures only.
- **Single local account.** No multi-user authentication, no store encryption. Read [SECURITY.md](SECURITY.md) before connecting the Hub to real project data.
- **No automatic rollback** of changes made in Autodesk applications, and nothing is published to a CDE automatically.

| Host | Status |
|---|---|
| Revit 2024.3 | Verified on a test model, including undo |
| AutoCAD 2024 and 2025 | Verified end to end on test drawings |
| Navisworks Manage 2026 | Build and simulated data verified; live trial pending |
| CDE providers | Local simulation only |

See the [roadmap](ROADMAP.md) for what remains before 1.0. Upgrading from 0.35? Read the [migration notes](docs/release.md#migrate-036).

## Documentation

Most documents are in Vietnamese.

- [Role catalog](docs/vi-roles.md) and [onboarding](docs/onboarding.md)
- [Architecture blueprint](docs/MASTER-BLUEPRINT.md) and [native bridges](docs/native-bridges.md)
- [Connecting over MCP](docs/mcp-wire.md), [file workers](docs/file-workers.md), [tables](docs/tables.md), [OpenBIM examples](examples/openbim/README.md)
- [Acceptance report](docs/acceptance-35.md), [field verification](docs/field.md), [release and migration](docs/release.md)
- [Roadmap](ROADMAP.md) and [handoff notes](HANDOFF.md)

## Contributing, security and support

Contributions are welcome, especially from practicing engineers, QS, BIM and site professionals. Domain review matters as much as code. See [CONTRIBUTING.md](CONTRIBUTING.md) for the development setup, the skill pack format and the review process. Use synthetic or shareable data only; never post real project records.

Questions and bug reports: open a [GitHub issue](https://github.com/nhutruong-struct/construction-skills/issues). Report vulnerabilities privately as described in [SECURITY.md](SECURITY.md).

## License

Released under the [MIT License](LICENSE).
