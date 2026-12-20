# Contributing to Construction Skills

Thank you for your interest in improving Construction Skills. Contributions from practicing professionals (engineers, quantity surveyors, BIM, QA/QC and site staff) are as valuable as code contributions: domain review keeps every skill accurate and useful on real projects.

Most skill content and documentation is written in Vietnamese. Code, comments, commit messages and schemas are in English.

## Ground rules

- Use **synthetic or shareable data only**. Never include real project records, client names, CDE paths, credentials, databases or drawings in issues, pull requests or test fixtures.
- Keep pull requests focused. Separate executable changes (tools, adapters, native code) from skill content changes.
- Do not present compiled or simulated results as evidence that a change works on a real model.
- Report security issues privately. See [SECURITY.md](SECURITY.md).

## Development setup

Requirements: **Python 3.13** and **Node.js 24**.

```shell
python -m venv .venv
# Windows
.\.venv\Scripts\Activate.ps1
# Linux / macOS
source .venv/bin/activate

python -m pip install --only-binary=:all: --no-binary=odfpy -r requirements-phase1.txt
python -m pip check
```

## Running the tests

```shell
python -m servers.catalog                 # validate every skill pack and print the catalog
python -m servers.guide                   # rebuild the offline guide (index.html)
python examples/openbim/check.py -v       # OpenBIM sample checks
python -m unittest discover -s tests -v   # full Python suite
node examples/client.mjs python           # independent Node.js stdio client
```

- `servers.guide` regenerates [index.html](index.html) from the skill packs and embedded documents. Run it after any content change.
- The [Python client](tests/test_hub.py) and the [Node.js client](examples/client.mjs) start a real Hub over stdio against a temporary SQLite store.
- The [OpenBIM and DXF tests](tests/test_openbim.py) use the native libraries listed in `requirements-phase1.txt`.

### Lint and browser tests

```shell
python -m pip install ruff==0.14.10
ruff check servers publish tests examples native
npm ci --ignore-scripts
npx --no-install playwright install chromium
npm run test:pages
```

The page runner discovers every `tests/*.cjs` file. Locally it uses your installed Chrome with an isolated profile; set `CS_BROWSER=chromium` to match CI on Linux, and `PYTHON` to point at the project interpreter if needed.

### MCP protocol schemas

CI downloads three MCP schemas pinned in [schemas/protocol.lock.json](schemas/protocol.lock.json) and runs `python -m tests.check_protocol .venv` before the test suite. To reproduce locally, download each URL from the lock file into `.venv/` as `mcp-core.json`, `mcp-skills.json` and `mcp-tasks.json`. The checker verifies SHA-256 digests, protocol examples and list results. If a digest changes, identify the upstream change and assess compatibility before updating the lock.

### Desktop bridge tests (Windows)

The [native bridge tests](tests/test_native.py) replace only the transport layer with mock responses to exercise host selection, confirmation, document changes and disconnects:

```shell
python -m unittest tests.test_native -v
```

To reproduce the Windows CI job you need Windows x64, .NET SDK 8 or later, the .NET 8 Desktop Runtime and the .NET Framework 4.8 Developer Pack:

```shell
python native/Smoke/check.py
python -m unittest tests.test_native_windows -v
```

These tests use real named pipes with an in-memory test process and never start an Autodesk application. When you change C# commands, also verify them manually on a recoverable synthetic copy in each affected application, following the [Phase 2 guide](docs/phase2.md). Record the API version, add-in load status, cancellation behavior, reconciliation after a lost connection, and any steps not yet tested.

Keep the [tool schema](schemas/tools.json), [parameter list](servers/native_schema.py), [dispatcher](servers/native.py), C# code and skill examples in sync. Every operation must reject unknown fields, the wrong host and stale document versions. Never bundle Autodesk libraries, data stores or user information.

## Adding a skill pack

A new workflow is a single folder under `skills/`; the catalog discovers it automatically.

1. **Copy a template.** Start from [ifc-ids-check](skills/ifc-ids-check/), or from [vn-quantity-surveyor](skills/vn-quantity-surveyor/) for a job role (update `role_id` and the practice exercise). Role folders use the `vn-` prefix and include `references/first-week.md`. To recognize additional names or abbreviations for a role, extend the [role lexicon](schemas/roles.json) and add disambiguation cases to the [routing tests](tests/test_routing.py).
2. **Write `SKILL.md`.** Keep the front matter (`name`, `description`, `license: MIT`, and string `metadata` with `version` and `domain`; roles also set `role-group` and `locale`). Describe when to use the skill, the procedure, limits, output criteria, the recipient and test cases with expected answers. Avoid wording that could be confused with a neighboring role.
3. **Fill in `skill.json`** according to the [skill schema](schemas/skill.schema.json). Prompt names must be unique and template variables must match the declared arguments. Reference only tools present in the [tool catalog](schemas/tools.json), and declare the highest effect level in the order `read → preview → plan → control → commit`. This is a static metadata check; the runtime enforces each permission independently.
4. **Add `examples/case.json`** with the keys `tool`, `input` and `output`. Role packs also include `templates/ledger.csv` whose first five columns follow the [role guide](docs/vi-roles.md). Keep the default example unchanged and add new scenarios in separate files.
5. **Respect the pack limits.** UTF-8 `.md`, `.csv` and `.json` files only, safe ASCII file names, no symbolic links, at most 512 files and 16 MiB, and every file listed in the resource manifest.
6. **Test it.** Cover a typical request with synthetic data, a case with missing data, a request routed to the wrong role and a request beyond the skill's authority. Rebuild the guide and run the test suite. Each pack must remain readable when downloaded on its own.

## Proposing a new tool or adapter

Open an issue before adding permissions, executable formats, native libraries or data-changing behavior. The proposal should cover the intended users, data sources, units, tolerances, size limits, schema, positive and negative examples, minimum permissions, disconnect behavior, cancellation and rollback. Update the capability table in the [architecture blueprint](docs/MASTER-BLUEPRINT.md) and add tests. Do not register a tool on a live endpoint until its implementation meets these requirements.

To add a read tool, declare it in [schemas/tools.json](schemas/tools.json) and map its name to a function taking `ctx, name, args` in the appropriate [operations module](servers/operations/). Keep the Hub's mode-based permission checks, add tests, and list new files in the [release manifest](servers/release-files.txt). Routing phrases and priorities live in [schemas/route-rules.json](schemas/route-rules.json); routing rules only select guidance and never call tools.

## Pull request checklist

- [ ] The description states the scope, inputs, expected outputs, data sources and how to reproduce the result.
- [ ] Tests, lint and `python -m servers.guide` pass locally.
- [ ] Only synthetic or shareable data is included.
- [ ] Changes to business definitions explain the difference from the previous behavior and how to reconcile earlier results.
- [ ] Tools that write data or send it outside the machine follow the [security checklist](SECURITY.md#review-checklist-for-tools-and-integrations).

## Review process

- **Domain reviewers** check meaning, units, missing-data handling and handover records. **Maintainers** check implementation, dependencies and reproducibility.
- Tools that can write data or send it elsewhere need one security reviewer and one domain reviewer, both independent of the author.
- Reviewers with a conflict of interest hand the review to someone else.

## Versioning and releases

The project follows [Semantic Versioning](https://semver.org/). Patches fix wording or bugs without changing a contract, minor versions add compatible features, and major versions introduce breaking changes such as units, required fields or output meaning. While the project is at 0.x, breaking changes ship in minor versions with published migration notes.

All skills share one release version. To bump it, change `VERSION` in [servers/version.py](servers/version.py) and run:

```shell
python -B -m servers.version
```

This updates the current version headings, every skill's metadata and the acceptance results, then rebuilds the guide. Historical milestones are left unchanged.

When the role or crew catalog changes, keep existing table codes, check saved cards and CSV templates, and refresh the generated evidence in this order:

```shell
python -B -m examples.acceptance.coverage --refresh
python -B -m examples.acceptance.shifts --build
python -B -m examples.workbench.assurance --refresh
python -B -m servers.guide
```

Compare the ZIP bundles, the page and the CLI output before packaging. Refresh synthetic records only when every difference is explained.

Each planned release ships with a changelog, a compatibility table, schema locks, an SBOM, checksums, signatures, test results and upgrade and downgrade notes. Releases are never published automatically from a pull request, and each capability is announced only after it has been tested.

## License

By contributing, you agree that your contributions are licensed under the [MIT License](LICENSE).
