<div align="center">

<img src="docs/icon.svg" width="96" height="96" alt="">

# Construction Skills · v0.36.0

**Start a new construction job with an AI assistant that knows the role**

[![CI](https://img.shields.io/github/actions/workflow/status/nhutruong-struct/construction-skills/contracts.yml?branch=master&label=CI)](https://github.com/nhutruong-struct/construction-skills/actions/workflows/contracts.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-f36318)](LICENSE)
![Guide: works offline](https://img.shields.io/badge/guide-works%20offline-33414b)
![MCP Hub: Python 3.13](https://img.shields.io/badge/MCP%20Hub-Python%203.13-33414b)

[Open the guide](https://nhutruong-struct.github.io/construction-skills/) · [Role catalog](docs/vi-roles.md) · [Report a problem](https://github.com/nhutruong-struct/construction-skills/issues) · [Roadmap](ROADMAP.md)

<a href="https://nhutruong-struct.github.io/construction-skills/"><img src="docs/poster.jpg" width="820" alt="The start page of the guide: a box to describe your work, example roles, a drawing of a building under construction and cards for the featured roles. Opens the live guide."></a>

<sub>Click the picture to open the guide. Nothing to install, no account.</sub>

</div>

Construction Skills helps people who start a new construction role in Vietnam, and the AI assistants that support them. Say what your job is and it gives you a first task, the documents to ask for, a practice case and the checks to run before you pass a number on. It has an offline web guide, skill packs for AI assistants, and a local MCP Hub that checks project files.

> [!IMPORTANT]
> Everything it produces is a draft for a qualified person to review. It never replaces sign-off, approval or acceptance. The roles have been checked on made-up data only, [not yet in a real organization](#good-to-know).

## Contents

- [Features](#features)
- [Get started](#get-started)
- [Usage](#usage)
- [MCP Hub](#mcp-hub)
- [Revit, AutoCAD and Navisworks](#revit-autocad-and-navisworks)
- [Verification](#verification)
- [Good to know](#good-to-know)
- [Work on the source](#work-on-the-source)
- [Contributing](#contributing)
- [License](#license)

## Features

- **38 roles.** Management, design and BIM, construction, commercial and operations. Each has a first-week plan, a ledger template and a practice case.
- **One step at a time.** Describe your job in your own words. The guide finds the role and leads you from the handover to a checked draft.
- **Works with any AI chat.** Copy the instructions for a step, or download all roles as one ZIP file.
- **Checks real deliverables.** Quantity takeoff, rebar schedules (BBS), cost and schedule links (4D/5D), clashes with BCF, IFC against IDS, CDE delivery and handover (COBie/FM).
- **Connects to Autodesk applications.** Revit, AutoCAD and Navisworks, with a person approving every change that goes through the Hub.
- **Private.** The guide is a single HTML file that makes no network requests. What you type stays in the page until you copy or save it.
- **Two languages.** The guide is in Vietnamese (default) and English.

## Get started

1. Open the [guide](https://nhutruong-struct.github.io/construction-skills/). It starts in Vietnamese; for English, click the globe at the top and choose **English**.
2. Type your role or describe your work, for example "I just joined as a subcontractor QS", and click **Start**.
3. Follow the steps. **Copy AI instructions** gives you the text to paste into your AI chat.

To use it without internet, download the repository and open `index.html`.

> [!NOTE]
> The skill packs and most documents are written in Vietnamese and follow Vietnamese practice.

## Usage

### Choose how to work

| To | Do this |
|---|---|
| Learn a role by yourself | Use the [guide](https://nhutruong-struct.github.io/construction-skills/) in the browser |
| Get help in any AI chat | Click **Get AI skills** in the guide and give `vn-nhan-viec.zip` to your assistant |
| Add one skill to an assistant that supports Agent Skills | Take its folder from [`skills/`](skills/), for example [`vn-quantity-surveyor`](skills/vn-quantity-surveyor/SKILL.md) |
| Let an assistant read and check project files | Run the [MCP Hub](#mcp-hub) |
| Work in an open Revit model or AutoCAD drawing | Use the [Autodesk skills](#revit-autocad-and-navisworks) |

There are 97 skill packs: one for each role, and the rest for single tasks such as checking a rebar schedule or a clash report.

### Follow the steps

| Step | What you do |
|---|---|
| 1. Get started | See your first task and which document to find first |
| 2. Review handover | Sort what you received: usable, out of date or missing |
| 3. Practice | Try a case with made-up data |
| 4. Compare answers | See the solution, after you have tried |
| 5. Work on your task | Draft one real line from documents you are allowed to use |
| 6. Check draft | Check the sources, units and revisions |
| 7. Hand over | Write down what is done, what is open and who is next |
| 8. Review | Go through the feedback with your mentor |

You can go straight to the step you need, and save a card to continue later.

### Example

The practice case for a quantity surveyor:

> Take off the level 4 floor slab in zone A: 420 m², 150 mm thick, minus openings of 20 m². The accepted cumulative volume is 56 m³ and the previous period was 40 m³. What do you record for this period?

| | Calculation | Result |
|---|---|---|
| Volume by design | (420 − 20) × 0.15 | 60 m³ |
| **Recorded for this period** | 56 − 40 | **16 m³** |
| Still to be explained | 60 − 56 | 4 m³ |

The assistant does not give the answer away. It asks which measurement rules apply and where the previous period was signed off, then waits for you to try. The full case is in the [first-week plan](skills/vn-quantity-surveyor/references/first-week.md).

## MCP Hub

The Hub runs on your computer and gives an AI application the skills and the file checks through the Model Context Protocol. You need Python 3.13.

```powershell
git clone https://github.com/nhutruong-struct/construction-skills.git
cd construction-skills
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements-phase1.txt
```

On Linux or macOS, activate the environment with `source .venv/bin/activate`.

Then add the Hub to your AI application as a stdio server:

| Setting | Value |
|---|---|
| Program | The full path to `.venv\Scripts\python.exe`, or `.venv/bin/python` |
| Working folder | The full path to the repository |
| Arguments | `-m servers.hub --project demo --mode read_only` |

Add `--legacy` if your application still uses the 2025-11-25 version of the protocol. To try it, tell the assistant "I am a QS".

| Mode | What it can do |
|---|---|
| `read_only` (start here) | Read and check project data. No changes. |
| `mock_mode` | Try everything on a separate simulated store. Never connects to Autodesk applications. |
| `plan_and_approve` | Change data, after a person has reviewed and approved the plan at the terminal. A plan expires after 10 minutes. |

More about [connecting](docs/mcp-wire.md), [IFC, IDS, BCF and DXF files](docs/file-workers.md), [schedule, quantity and cost tables](docs/tables.md) and [installing offline](docs/setup.md).

## Revit, AutoCAD and Navisworks

| You have | Use |
|---|---|
| RevitBridge in your AI application | The [Revit skill](skills/live-revit/SKILL.md) |
| AutoCADBridge in your AI application | The [AutoCAD skill](skills/live-autocad/SKILL.md) |
| Navisworks, or no bridge yet | The Hub with the add-ins from this repository: follow the [Phase 2 guide](docs/phase2.md) |

The assistant first confirms which session and document it is connected to, and reads the result back after each change. Start on a copy: changes in Autodesk applications are not undone automatically.

| Application | Tested so far |
|---|---|
| AutoCAD 2024 and 2025 | Drawing and reading back on test drawings, through AutoCADBridge |
| Revit 2024.3 | Creating walls, reading them and undoing on a test model, through RevitBridge |
| Navisworks Manage 2026 | The add-in builds, and the checks run on simulated data. Not yet tried in Navisworks. |
| Add-ins 0.4.0 from this repository | With a simulated process only. Not yet tried in an Autodesk application. |

Details are in the [field results](docs/field.md).

## Verification

[Acceptance report v0.36.0](docs/acceptance-35.md) · [Excel workbook](examples/workbench/assurance-results.xlsx) · [JSON results](examples/workbench/assurance-results.json)

| Checked on made-up data | Passed | What it shows |
|---|---|---|
| Ways to ask for a task | 108 | Each request finds the right command, role and skill |
| Situations where it must stop | 324 | It stops when a source, a read permission or a target is missing |
| Handovers between roles | 12 | Results stay consistent when a source is corrected later |

Run them again yourself:

```shell
python -B -m examples.workbench.assurance --verify
```

## Good to know

- No role has been tried in a real organization yet. Check every result against your project's own records and the standards that apply. The [roadmap](ROADMAP.md) lists what is left before 1.0.
- It covers civil buildings with reinforced concrete structures. Bridges, roads, utility infrastructure and industrial plants are not covered.
- The Hub is made for one person on one computer. It has no user accounts and does not encrypt its data. Read [SECURITY.md](SECURITY.md) before you connect it to real project data.
- Nothing is sent to a CDE automatically. The CDE checks work with local files and a simulation.
- Upgrading from 0.35? Read the [migration notes](docs/release.md#migrate-036).

## Work on the source

You need Python 3.13 and Node.js 24. Install the packages as for the [MCP Hub](#mcp-hub), then:

```shell
python -m servers.catalog
python -m servers.guide
python -m unittest discover -s tests
```

This validates every skill pack, rebuilds `index.html` and runs the Python tests. The browser and Windows tests are described in [CONTRIBUTING.md](CONTRIBUTING.md).

| Folder | Contents |
|---|---|
| [`skills`](skills/) | Skill packs, one folder for each role or task |
| `servers` | The MCP Hub, the checks and the script that builds the guide |
| `native` | Add-ins for Revit, AutoCAD and Navisworks (C#) |
| `schemas` | Tool catalog, skill format and routing rules |
| `templates` | Source of the guide |
| `examples` | Made-up data and trials you can repeat |
| [`docs`](docs/) | Guides, reports and the [architecture](docs/MASTER-BLUEPRINT.md) |
| `tests` | Python and browser tests |
| `index.html` | The guide. It is generated, so change `templates` or `skills` instead. |

## Contributing

Corrections, ideas and pull requests are welcome, above all from people who do these jobs.

- **Problems and ideas:** [open an issue](https://github.com/nhutruong-struct/construction-skills/issues) with the role, the step and what you expected. Never include real project records.
- **Skills:** a new skill is one folder. [CONTRIBUTING.md](CONTRIBUTING.md#adding-a-skill-pack) explains the format and which pack to copy.
- **Code:** open an issue before you add a tool, a permission or a dependency. Run the tests before you send a pull request.
- **Security:** report vulnerabilities privately, as described in [SECURITY.md](SECURITY.md).

## License

[MIT](LICENSE)
