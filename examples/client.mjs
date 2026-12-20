// Run with `node examples/client.mjs .venv/Scripts/python.exe` from the repository root.
import assert from "node:assert/strict";
import { execFileSync, spawn } from "node:child_process";
import { createHash } from "node:crypto";
import { mkdtempSync, readdirSync, realpathSync, rmdirSync, unlinkSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join } from "node:path";
import { createInterface } from "node:readline";
import { fileURLToPath } from "node:url";

const python = process.argv[2] ?? "python";
const cwd = fileURLToPath(new URL("../", import.meta.url));
const temp = realpathSync(tmpdir());
const root = mkdtempSync(join(temp, "construction-skills-node-"));
const project = ["--root", root, "--project", "nodetest"];
const ns = "io.modelcontextprotocol/";
const version = "2026-07-28";
const meta = {
  [ns + "protocolVersion"]: version,
  [ns + "clientInfo"]: {name: "construction-skills-node-example", version: "0.1.0"},
  [ns + "clientCapabilities"]: {extensions: {[ns + "skills"]: {}}},
};

async function smokeTest() {
  const server = spawn(python, ["-m", "servers.hub", ...project], {
    cwd, windowsHide: true, stdio: ["pipe", "pipe", "inherit"],
  });
  const exited = new Promise(resolve => server.once("close", resolve));
  const watchdog = setTimeout(() => server.kill(), 60000);
  const replies = createInterface({input: server.stdout, crlfDelay: Infinity})[Symbol.asyncIterator]();
  let id = 0;

  // This client issues one request at a time and advertises only synchronous tool calls.
  async function request(method, params = {}, expectedError = null) {
    const msg = {jsonrpc: "2.0", id: ++id, method, params: {...params, _meta: meta}};
    server.stdin.write(JSON.stringify(msg) + "\n");
    const line = await replies.next();
    assert(!line.done, "Hub closed before responding to " + method);
    const reply = JSON.parse(line.value);
    assert.equal(reply.jsonrpc, "2.0");
    assert.equal(reply.id, id);
    if (expectedError !== null) {
      assert.equal(reply.error?.code, expectedError, "Expected a JSON-RPC refusal");
      return reply.error;
    }
    assert(!reply.error, reply.error?.message);
    assert.equal(reply.result.resultType, "complete");
    assert(!reply.result.isError, reply.result.content?.[0]?.text);
    return reply.result;
  }

  async function list(method, field) {
    const items = [];
    let cursor;
    do {
      const page = await request(method, cursor ? {cursor} : {});
      items.push(...page[field]);
      cursor = page.nextCursor;
    } while (cursor);
    return items;
  }

  async function call(name, args) {
    const result = await request("tools/call", {name, arguments: args});
    return result.structuredContent;
  }

  try {
    const discovery = await request("server/discover");
    assert(discovery.supportedVersions.includes(version));
    assert(discovery.capabilities.extensions[ns + "skills"]);
    const skills = await list("skills/list", "skills");
    const role = "vn-quantity-surveyor";
    const skill = skills.find(s => s.frontmatter.name === role);
    assert(skill);
    const file = skill.resources.find(f => f.uri === skill.uri);
    assert(file);
    const {contents} = await request("resources/read", {uri: file.uri});
    assert.equal(contents[0].uri, file.uri);
    const raw = Buffer.from(contents[0].text, "utf8");
    assert.equal(raw.length, file.size);
    assert.equal("sha256:" + createHash("sha256").update(raw).digest("hex"), file.digest);
    const intro = await call("onboarding_start", {statement: "Tôi là QS"});
    assert.equal(intro.role_id, role);
    const tools = await list("tools/list", "tools");
    assert(!tools.some(t => t.name === "execute_plan"));
    const denied = await request("tools/call", {name: "execute_plan", arguments: {
      plan_id: "demo_plan", plan_hash: "0".repeat(64), idempotency_key: "node-demo",
    }}, -32602);
    assert.match(denied.message, /disabled/i);
    const audit = await call("records_check", {
      ledger_id: "log", role_id: "vn-site-qa-qc", as_of: "2026-12-18",
    });
    assert.deepEqual([audit.records, audit.incomplete, audit.overdue, audit.blocked], [3, 1, 1, 2]);
    const page = await call("read_report", {report_id: audit.report_id, cursor: null, limit: 1});
    assert.equal(page.rows.length, 1);
    assert(page.next_cursor);
    const rest = await call("read_report", {report_id: audit.report_id, cursor: page.next_cursor, limit: 1});
    assert.equal(rest.rows.length, 1);
    assert.notEqual(page.rows[0].subject, rest.rows[0].subject);
    assert.equal(rest.next_cursor, null);
    console.log(JSON.stringify({version, skills: skills.length, verified: file.uri,
      role: intro.role_id, records: audit.records, blocked: audit.blocked, execute_plan: "denied"}));
  } finally {
    server.stdin.end();
    const code = await exited;
    clearTimeout(watchdog);
    assert.equal(code, 0, "Unexpected hub exit");
  }
}

try {
  execFileSync(python, ["-m", "servers.local", ...project, "add", "log", "examples/site-handover.csv"],
    {cwd, windowsHide: true, timeout: 30000});
  await smokeTest();
} finally {
  // Only remove this invocation's known database files, never recurse into another directory.
  assert.equal(dirname(realpathSync(root)), temp);
  for (const name of readdirSync(root)) {
    assert.match(name, /^nodetest\.sqlite3(?:-shm|-wal|-journal)?$/);
    unlinkSync(join(root, name));
  }
  rmdirSync(root);
}
