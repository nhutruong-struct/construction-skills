# Construction Skills · v0.36.0

**Onboarding guides, practice exercises and MCP tools for construction professionals in Vietnam.**

**[Open the live guide](https://nhutruong-struct.github.io/construction-skills/)** · [Documentation](docs/) · [Contributing](CONTRIBUTING.md) · [Security](SECURITY.md)

Construction Skills helps people starting a new construction role, and the AI assistants supporting them, pick up real work quickly and safely. It combines role-based skill packs, an offline web guide and a local MCP Hub that reads project files, checks quantities and coordinates with Revit, AutoCAD and Navisworks under explicit human approval.

> [!NOTE]
> The skill content and most of the documentation are written in **Vietnamese** and target Vietnamese practice. The offline guide includes an English display mode.

## Scope

The workflows focus on **civil buildings with reinforced concrete structures**. Bridges, roads, utility infrastructure and industrial plants are not yet covered.

All bundled sample data is synthetic. Results from this project support professional judgement; they never replace sign-off, approval or acceptance by a qualified person.

## Highlights

- **38 roles** across management, design, site, commercial and support, each with a first-week checklist, a ledger template and a worked practice case. See the [role catalog](docs/vi-roles.md).
- **Guided onboarding.** Introduce yourself in plain language, such as "I just joined as a subcontractor QS", and the guide picks a first assignment, explains the steps and offers a portable `vn-nhan-viec.zip` bundle for use in any chat assistant.
- **Professional reviews** for quantity takeoff, rebar schedules (BBS), 4D/5D cost and schedule links, clash review with BCF, CDE delivery, IFC/IDS checks and handover (COBie/FM). Every review can be re-run from the command line.
- **Desktop bridges.** Read and propose changes in Revit 2024, AutoCAD 2024/2025 and Navisworks Manage 2026, with a preview, a confirmation dialog and a readback after each change.
- **Reproducible evidence.** Acceptance reports, Excel workbooks and JSON results are published with the source data, so anyone can verify them independently.

## Quick start

### Use the guide

Open the [live guide](https://nhutruong-struct.github.io/construction-skills/), or download the repository and open `index.html` in a browser. The page works fully offline.

### Run the MCP Hub

Requires Python 3.13. From the repository root, in a dedicated virtual environment:

```shell
python -m pip install -r requirements-phase1.txt
python -m servers.hub --project demo --mode read_only
```

The Hub starts over stdio in read-only mode and waits for an MCP client. A host calls `onboarding_start` to identify the user's role and `onboarding_step` to guide each step. See [connecting and testing over MCP](docs/mcp-wire.md), [IFC, IDS, BCF and DXF examples](docs/file-workers.md) and [schedule, quantity and cost tables](docs/tables.md).

| Mode | Behavior |
|---|---|
| `read_only` | Reads and analyses project data. No changes. |
| `mock_mode` | Uses a separate simulated store. Never attaches to Autodesk processes. |
| `plan_and_approve` | Every change needs a plan reviewed and approved by a person at a trusted terminal. |

### Use with Revit, AutoCAD and Navisworks

If your AI assistant already has **RevitBridge** or **AutoCADBridge**, use the [Revit skill](skills/live-revit/SKILL.md) or the [AutoCAD skill](skills/live-autocad/SKILL.md) directly. The assistant verifies the session and document, calls the available tools and checks the results. For Navisworks, or when a project uses the Construction Skills add-ins, follow the [Phase 2 guide](docs/phase2.md).

## Verification status

[Acceptance report v0.36.0](docs/acceptance-35.md) · [Excel workbook](examples/workbench/assurance-results.xlsx) · [JSON results](examples/workbench/assurance-results.json)

The current release passes 108 assignment prompts, 324 incomplete-input scenarios and 12 handover chains. Re-run the checks with:

```shell
python -B -m examples.workbench.assurance --verify
```

| Host | Status |
|---|---|
| AutoCAD 2024 and 2025 | Verified end to end on test drawings |
| Revit 2024.3 | Verified on a test model, including undo |
| Navisworks Manage 2026 | Build and simulated data verified; live trial pending |
| CDE providers | Local simulation only |

Live trials with each of the 38 roles in a real organization are still pending. See [field verification](docs/field.md) and the [roadmap](ROADMAP.md) for what remains before 1.0. Upgrading from 0.35? Read the [migration notes](docs/release.md#migrate-036).

## Repository layout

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

## Limitations

- Built for a single local account. There is no multi-user authentication yet.
- Changes made in Autodesk applications are not rolled back automatically.
- Nothing is published to a CDE automatically.
- Sample data is synthetic; validate every result against your project's own records and applicable standards.

Read [SECURITY.md](SECURITY.md) before connecting the Hub to real project data.

## Contributing

Contributions are welcome, especially from practicing engineers, QS, BIM and site professionals. See [CONTRIBUTING.md](CONTRIBUTING.md) for the development setup, the skill pack format and the review process.

## License

Released under the [MIT License](LICENSE).
