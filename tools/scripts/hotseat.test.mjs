import assert from "node:assert/strict";
import { mkdtempSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { after, before, test } from "node:test";
import { pathToFileURL } from "node:url";
import { build } from "./build.mjs";

let directory, policy;
before(async () => {
  directory = mkdtempSync(join(tmpdir(), "glsmac-hotseat-"));
  const { manifest } = await build({ output: directory });
  policy = await import(
    pathToFileURL(join(directory, manifest.root, "ui/hotseat.js"))
  );
});
after(() => rmSync(directory, { recursive: true, force: true }));

test("a new seat may leave its password empty or confirm a new entry", () => {
  const input = {
    schema: 1n,
    passwordSet: false,
    entered: false,
    verifying: false,
    matches: false,
  };
  const submit = (changes) => policy.submitPassword({ ...input, ...changes });
  assert.equal(submit({}).action, "authenticate");
  assert.equal(submit({ entered: true }).action, "confirm");
  assert.equal(submit({ entered: true, verifying: true }).action, "reselect");
  assert.equal(submit({ verifying: true }).action, "reselect");
  assert.equal(
    submit({ entered: true, verifying: true, matches: true }).action,
    "authenticate",
  );
});

test("protected seats submit only to the native verifier", () => {
  for (const entered of [false, true]) {
    const input = {
      schema: 1n,
      passwordSet: true,
      entered,
      verifying: false,
      matches: false,
    };
    assert.deepEqual(policy.submitPassword(input), { action: "authenticate" });
    assert.throws(() => policy.submitPassword({ ...input, entered: "yes" }));
  }
});
