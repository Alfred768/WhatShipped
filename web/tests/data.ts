import test from "node:test";
import assert from "node:assert/strict";
import {
  clock,
  eventsInBin,
  commitEvidence,
  scopeLogins,
  distributionRows,
  duration,
  dailyPeriod,
  plus,
  fmt,
  changes,
  contributions,
  reportSummary,
  activityColumns,
  exportText,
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

test("Daily opens the latest active day in the displayed week, including open work", () => {
  const series = Array.from({ length: 7 }, (_, i) => ({
    day: plus("2026-12-07", i),
    future: i > 5,
    merged: 0,
    direct: 0,
    other: 0,
  }));
  assert.equal(dailyPeriod({ series }), "daily-2026-12-12");
  series[4].merged = 6;
  assert.equal(dailyPeriod({ series }), "daily-2026-12-11");
  series[5].other = 2;
  assert.equal(dailyPeriod({ series }), "daily-2026-12-12");
  series.forEach((d) => {
    d.future = false;
    d.other = 0;
    d.merged = 0;
  });
  assert.equal(dailyPeriod({ series }), "daily-2026-12-13");
});

test("contributor export keeps the selected handle separate from the viewer", () => {
  const r = {
    repo: "abc/def",
    period: "weekly-2026-12-07",
    scope: "contributor",
    contributor: "helper[bot]",
    viewer: "alice",
    version: 29,
  } as Report;
  const query = new URLSearchParams(params(r));
  assert.equal(query.get("contributor"), "helper[bot]");
  assert.equal(query.get("scope"), "contributor");
  assert.equal(query.has("viewer"), false);
  assert.equal(query.get("version"), "29");
});

function weeklyParticipation() {
  return {
    scope: "contributor",
    viewer: "owner",
    contributor: "helper",
    period: "weekly-2026-12-07",
    summary: "",
    stats: { changes: 0, reviews: 0 },
    series: [2, 6].map((other, i) => ({
      day: "2026-12-1" + (i + 1),
      other,
      merged: 0,
      direct: 0,
    })),
    events: Array.from({ length: 8 }, (_, i) => ({
      kind: "prCommit",
      id: i < 5 ? "p13" : "p17",
      author: "helper",
      url: "/commit/" + i,
      day: i < 2 ? "2026-12-11" : "2026-12-12",
    })),
    prs: [
      {
        id: "p13",
        author: "owner",
        state: "merged",
        commits: [{ author: "someone-else" }],
      },
      { id: "p17", author: "owner", state: "draft" },
    ],
  } as unknown as Report;
}
test("contributor summary, chart and evidence count only the selected author's commits", () => {
  const r = weeklyParticipation();
  const a = contributions(r)!;
  assert.equal(a.commits, 8);
  assert.equal(a.prs, 2);
  assert.deepEqual(
    a.groups.map((g) => [g.id, g.entries.length]),
    [
      ["p13", 5],
      ["p17", 3],
    ],
  );
  assert.match(
    reportSummary(r),
    /@helper contributed 8 commits across 2 PRs.*5 commits on #13 \(merged\).*3 commits on #17 \(draft\)/,
  );
  assert.deepEqual(changes(r), []);
  assert.deepEqual(
    activityColumns(r).map((c) => [c.name, c.values]),
    [["Commits on PRs", [2, 6]]],
  );
  const md = exportText(
    r,
    "# Weekly\n\nNo mainline changes in this period.\n\n0 imported records (0 PR openings and 0 first-parent commits)\n\n- [source](/commit/0)",
  );
  assert.match(md, /@helper contributed 8 commits/);
  assert.ok(md.includes("[source](/commit/0)"));
  assert.equal(contributions({ ...r, scope: "all" }), undefined);
  assert.match(reportSummary({ ...r, events: [] }), /^No activity/);
});
test("a daily selection keeps the whole week's bars, without double counting reviews", () => {
  const r = weeklyParticipation();
  r.period = "daily-2026-12-12";
  r.events = r.events.slice(2);
  r.events.push({ ...r.events[0], kind: "review" });
  r.stats.reviews = 1;
  r.series[1].other++;
  r.series.forEach((d, i) => {
    d.prCommits = i ? 6 : 2;
    d.reviews = i;
  });
  r.activitySummary =
    "@helper contributed 6 commits and 1 review across 2 PRs.";
  assert.equal(contributions(r)?.commits, 6);
  assert.equal(contributions(r)?.prs, 2);
  assert.equal(contributions(r)?.summary, r.activitySummary);
  assert.deepEqual(
    activityColumns(r).map((c) => c.values),
    [
      [2, 6],
      [0, 1],
    ],
  );
  assert.equal(exportText(r, "server evidence"), "server evidence");
});

test("technical contributions cite only the selected PR's scoped commit links", () => {
  const r = weeklyParticipation();
  r.events.forEach((e, i) => (e.sha = "commit" + i));
  r.technicalContributions = [
    {
      id: "p13",
      detail: "Added report filters.",
      shas: ["commit0", "commit1"],
    },
    { id: "p17", detail: "Fixed warnings.", shas: ["commit5"] },
    { id: "p17", detail: "Cross-PR evidence.", shas: ["commit5", "commit1"] },
    { id: "p13", detail: "Nonexistent evidence.", shas: ["other"] },
  ];
  const groups = contributions(r)!.groups;
  assert.deepEqual(
    groups.map((g) => g.insights.map((i) => i.detail)),
    [["Added report filters."], ["Fixed warnings."]],
  );
  assert.deepEqual(
    groups[0].insights[0].citations.map((c) => c.url),
    ["/commit/0", "/commit/1"],
  );
  assert.equal(changes(r).length, 0);
  assert.equal(contributions({ ...r, scope: "all" }), undefined);
});
test("My work requests its own account's summary without impersonating a contributor", () => {
  const r = {
    ...weeklyParticipation(),
    scope: "mine",
    contributor: null,
    needsBrief: true,
  };
  assert.match(reportSummary(r), /@owner/);
  assert.equal(new URLSearchParams(params(r)).get("scope"), "mine");
  assert.equal(new URLSearchParams(params(r)).has("contributor"), false);
});

test("hour and day drilldowns use the same New York clock as the report", () => {
  const events = [
    { day: "2026-12-11", at: "2026-12-12T01:05:00Z" },
    { day: "2026-12-12", at: "2026-12-12T05:45:00Z" },
  ];
  const r = {
    zone: "America/New_York",
    period: "weekly-2026-12-07",
    events,
    series: events,
  } as unknown as Report;
  assert.deepEqual(eventsInBin(r, 0), [events[0]]);
  assert.deepEqual(
    eventsInBin(
      { ...r, period: "daily-2026-12-12", events: r.events.slice(1) },
      0,
    ),
    [events[1]],
  );
  assert.deepEqual(
    eventsInBin(
      { ...r, period: "daily-2026-12-11", events: r.events.slice(0, 1) },
      20,
    ),
    [events[0]],
  );
});

test("weekly shares stay consistent between charts and Markdown during an upgrade", () => {
  const r = {
    edition: {
      items: Array(8).fill({}),
      distribution: [
        { name: "Tests", count: 1, percent: 13 },
        { name: "Docs", count: 1, percent: 12 },
        { name: "Feature", count: 6, percent: 75 },
      ],
    },
  } as unknown as Report;
  assert.deepEqual(
    distributionRows(r.edition!).map((row) => row.percent),
    [12.5, 12.5, 75],
  );
  assert.equal(exportText(r, "| Tests | 1 | 13% |"), "| Tests | 1 | 12.5% |");
});

test("reporting scope tracks participants independently from sign-in", () => {
  const report = {
    viewer: "alice",
    scope: "all",
    events: [
      { author: "bob", kind: "branchCommit" },
      { author: "bob", kind: "prCommit" },
      { author: "alice", kind: "review" },
      { author: "[unlinked]", kind: "direct" },
    ],
  } as Report;
  assert.deepEqual(scopeLogins(report), ["bob", "alice"]);
  assert.deepEqual(scopeLogins({ ...report, scope: "mine" }), ["alice"]);
  assert.deepEqual(
    scopeLogins({ ...report, scope: "contributor", contributor: "bob" }),
    ["bob"],
  );
  assert.deepEqual(report.events.map(commitEvidence), [
    true,
    true,
    false,
    true,
  ]);
  assert.deepEqual(
    changes(report).map((e) => e.kind),
    ["direct"],
  );
});
