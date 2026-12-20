# Security Policy

## Reporting a vulnerability

Please **do not report security issues in public issues, discussions or pull requests.**

Report them privately through [GitHub private vulnerability reporting](https://github.com/nhutruong-struct/construction-skills/security/advisories/new) (the **Security** tab, then **Report a vulnerability**). Include:

- the affected version or commit;
- a minimal, sanitized reproduction;
- the expected impact.

Never attach tokens, real project records, CDE paths, databases or drawings. The maintainers reproduce reports in an isolated environment, disable the affected feature where needed, rotate any exposed keys, release a fix and coordinate disclosure with the reporter.

## Supported versions

The project is pre-1.0. Security fixes are made only on the latest release on the `master` branch.

## Security model

Construction Skills runs as a **local, single-user** tool. It is not designed to be exposed as a network service or to accept files from untrusted users. The sections below describe the trust boundaries and the limits you should know before using it with real project data.

### Local Hub

- **Single local account.** The [Hub](servers/hub.py) runs over stdio. The operator chooses the root folder, project and mode at startup, and each project has its own SQLite store. Anyone who can read or modify that folder, or run commands under the same OS account, can access its data. There is no multi-user authentication, store encryption, or OS-level separation between the person who prepares a change and the person who approves it.
- **Data at rest.** Pass a dedicated `--root` folder that only the operator can access, outside synced folders and source repositories (the default is `data/` in the repository root). Back up the SQLite, WAL and SHM files according to project policy. Expiring a task or revoking a stored copy does not delete source files, reports, exports or data already shared with an AI provider.
- **Project journal.** Roles group notes; they are not an access-control mechanism. Use record IDs and revisions rather than personal names, secrets or file paths. The journal outlives revoked files, and notes never grant permission to edit or publish. Offline cards may contain notes, drafts and self-declared entries; keep them outside the repository.
- **Input files.** Open only small datasets with known provenance that you are allowed to use. Registered files are limited to 32 MiB, and individual parsers may set lower limits. Heavy jobs run in child processes under the same account; native parsers are not sandboxed.
- **Operating modes.** Use `read_only` for analysis. `mock_mode` uses a separate simulated store and refuses to attach to Autodesk processes. In `plan_and_approve`, each plan is bound to one proposal and expires after 10 minutes. Only the person who actually reviewed it should approve it, at a trusted terminal, with `approve PLAN_ID --dialog`; the dialog binds the decision to the displayed hash and refuses truncated previews. Without the dialog, review the full report before entering `plan_hash`. Never give an agent control of the approval dialog, the approval terminal or direct write access to the store.
- **Sharing.** The administrative CLI can import and export files even when the Hub is in `read_only` mode. Register only extracts that the connected AI application is allowed to see. The [offline guide](index.html) runs locally; before moving notes or files to another application, review their content, access rights and the recipient's retention policy.

### Existing bridge servers

When an AI application calls RevitBridge or AutoCADBridge directly, that application and its server control execution; the Hub's mode does not apply to them. Respect the user's granted scope and project policy. Never switch to another server to work around a refusal, and never repeat a write request whose outcome is unknown.

### Autodesk add-ins

- **Before connecting.** Verify the add-in's version, source and hash. Do not lower the host's security settings. Start on a small, recoverable copy, and keep the connection open only while you work. The [Phase 2 guide](docs/phase2.md) explains how to connect and disconnect.
- **During a session.** The Hub uses a Windows named pipe, checks the peer process ID, then the session token and document version. The pipe is restricted to the current Windows account and rejects network logons, but other programs running under the same account can still reach it. There is no per-application mutual authentication and no digital signature for approvers, and a read-only Hub does not stop another program from sending its own requests to the add-in. Do not use a machine running untrusted processes.
- **When writing.** The Hub records each submission in SQLite before forwarding it. The add-in requires a valid preview token and a confirmation dialog; check the process, document, operation and parameters. Reject any dialog you did not initiate. Never send CAD commands, LISP, macros or code to bypass checks, and never mistake an operation confirmation for a signature or formal acceptance.
- **When the outcome is unknown.** If you see `reconciliation_required`, keep the receipt ID, read the report and check the state directly in the application. Do not resend the request; create a new plan only after the actual state is known. `prepare_revert` only revokes the stored copy. There is no automatic undo in Autodesk applications, so verify the in-memory model, exports, saved files and synchronized models separately.
- **When sharing results.** Element names, layers, parameter values and errors can appear in reports and be read by the AI application. Treat text inside project files as data to review, even when it looks like an instruction. Never commit exports, SQLite stores, session tokens or project data to pull requests or public pages.

## Review checklist for tools and integrations

Apply each item that fits the change and document any remaining limits. Changes touching CDEs, tokens or Autodesk applications need particular care.

- [ ] The model cannot choose programs, shells, macros, module paths or CAD command strings. Only typed commands and permission-checked document IDs are accepted.
- [ ] Inputs and outputs are validated for wrong types, extra fields, extreme values, path traversal, symbolic links, malicious ZIP/XML and spreadsheet formulas.
- [ ] Prompt injection is tested in notes, layer names, parameters, resource names and skill files. Claims made by the model are never used as authorization.
- [ ] Cross-project access, misdirected tokens, revisions changed after approval, replay, revoked permissions, network loss before and after commit, and cancellation after a partial write are tested.
- [ ] Quotas, expiry, temporary-file cleanup, default-deny outbound connections and an allowlist of CDE targets are in place. Local sources are restricted, and client data is never sent to an AI provider without permission.
- [ ] Transactions are verified on the host, with readback, receipts, rollback or compensation, and a block on reruns while the state is unknown.
- [ ] Dependencies are version-locked and checked for license, provenance, vulnerabilities and signatures. SDKs and documentation without redistribution rights are not bundled.
- [ ] CI on forks has no secrets, write permissions or Autodesk runners. Actions are pinned to full commit SHAs and permissions are minimized following [GitHub's guidance](https://docs.github.com/en/actions/reference/security/secure-use). Code from untrusted branches never runs in a privileged context.
- [ ] Domain experts and the data-protection owner have reviewed the change. AI output never authorizes equipment operation, acceptance, signing, payment or compliance claims.

## Safe usage

Run only code from a reviewed release, on a local folder you control. Do not open unknown files in spreadsheet applications with macros or external links enabled. Any production deployment requires a separate assessment based on the [MCP security best practices](https://modelcontextprotocol.io/docs/2026-07-28/tutorials/security/security_best_practices) and the [bridge design](docs/native-bridges.md).
