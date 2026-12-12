import test from "node:test";
import assert from "node:assert/strict";
import {
  clock,
  duration,
  plus,
  fmt,
  changes,
  refLabel,
  params,
  type Report,
} from "../src/data.ts";

test("date selection stays on a calendar day across time changes", () => {
  assert.equal(plus("2026-03-08", 1), "2026-03-09");
  assert.equal(plus("2026-12-28", 7), "2027-01-04");
  assert.equal(fmt("2026-12-07"), "Dec 7");
  assert.match(clock("2026-12-12T01:05:00Z", "America/New_York"), /Dec 11/);
});
test("durations preserve seconds and distinguish an empty period", () => {
  assert.equal(duration(6.5), "6.5s");
  assert.equal(duration(0), "0s");
  assert.equal(duration(null), "—");
  assert.equal(duration(7320), "2h");
});
test("the export pins repo, scope, period and snapshot", () => {
  const r = {
    repo: "abc/def",
    period: "daily-2026-12-11",
    scope: "mine",
    version: 15,
  } as Report;
  assert.deepEqual(Object.fromEntries(new URLSearchParams(params(r))), {
    ...r,
    version: "15",
  });
});
test("draft activity does not appear in mainline changes", () => {
  const events = [
    "branch",
    "opened",
    "review",
    "direct",
    "merged",
    "otherBase",
  ].map((kind) => ({ kind }));
  assert.deepEqual(
    changes({ events } as Report).map((e) => e.kind),
    ["direct", "merged"],
  );
  assert.equal(refLabel("p34"), "#34");
  assert.equal(refLabel("c123456789"), "1234567");
});
