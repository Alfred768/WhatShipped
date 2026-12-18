export type RecordLink = {
  key: string;
  target: string;
  reason: string;
  decision: "linked" | "suggested" | "confirm" | "reject";
  note: string;
  suggested: boolean;
};
export type Pull = {
  id: string;
  number: number;
  title: string;
  author: string;
  state: string;
  branch: string;
  base: string;
  created: string;
  merged: string | null;
  result: string | null;
  url: string;
  links: RecordLink[];
  reviews: { id: number; author: string; url: string; state: string }[];
  commits: {
    at: string;
    title: string;
    sha: string;
    url: string;
    author: string;
  }[];
  tags: Record<string, string>;
};
export type Task = {
  state: string;
  number: number;
  url: string;
  title: string;
  status: string;
  goal: string;
  prs: string[];
  body: string;
};
export type Goal = {
  id: string;
  name: string;
  criterion: string;
  state: string;
  direct: string[];
  source: string;
  merged: string[];
  pending: string[];
};
export type Event = {
  day: string;
  id: string;
  sha?: string;
  branches?: string[];
  title: string;
  at: string;
  url: string;
  author: string;
  kind: string;
};
export type Group = {
  title: string;
  detail: string;
  category: string;
  ids: string[];
  raw?: boolean;
};
export type Outcome = {
  title: string;
  milestone: string;
  ids: string[];
  parts: Group[];
};
export type Integration = {
  repo: string;
  busy: boolean;
  error: string | null;
  finished: string | null;
  prs: number;
  commits: number;
};
export type Contributor = {
  login: string;
  changes: number;
  reviews: number;
  commits: number;
  branchCommits?: number;
  opened: number;
};
export const audiences = {
  engineer: "Engineer",
  "engineering-manager": "Engineering manager",
  "product-manager": "Product manager",
} as const;
export type Audience = keyof typeof audiences;
export const defaultAudience = (scope: string): Audience =>
  scope === "all" ? "engineering-manager" : "engineer";
export type Citation = { ref: string; label: string; url: string };
export type Correction = "attribution" | "period" | "unsupported" | "undo";
export type Story = {
  fingerprint?: string;
  dispute?: Correction;
  citations?: Citation[];
  checks?: { label: string; url: string; at: string }[];
  number: number;
  ids: string[];
  sources: {
    id: string;
    label: string;
    url: string;
    state: string;
    elapsed: string | null;
    openedBy?: string | null;
  }[];
  title: string;
  detail: string;
  category: string;
  stage: string;
  section: string;
  commits: number;
  people: string[];
  commitAuthors?: string[];
  milestones: string[];
};
export type Edition = {
  agent?: {
    runtime: string;
    skills: string[];
    skillVersion: string;
    excluded: number;
    coverage: Record<string, string>;
    trace: { tool: string; items: number[]; refs: string[] }[];
  };
  overviewCitations?: Citation[];
  closingCitations?: Citation[];
  bins: number[];
  labels: string[];
  peak: number | null;
  focus: string | null;
  people: string[];
  events: number;
  commits: number;
  prs: number;
  items: Story[];
  distribution: { name: string; count: number; percent: number }[];
  overview: string;
  closing: string;
  headings: Record<string, string>;
  ai: boolean;
  pending: boolean;
  feedback: boolean | null;
};
export type BranchWork = {
  branches: string[];
  pr: string | null;
  state: string;
  shas: string[];
};
export type Report = {
  audience?: Audience;
  branchWork?: BranchWork[];
  saved?: boolean;
  edition?: Edition;
  repo: string;
  viewer: string;
  contributor: string | null;
  contributors: Contributor[];
  needsBrief: boolean;
  branch: string;
  scope: string;
  version: number;
  zone: string;
  first: string;
  today: string;
  period: string;
  span: string;
  asOf: string;
  head: string;
  goal: { objective: string; file: string; source: string };
  milestones: Goal[];
  events: Event[];
  prs: Pull[];
  issues: Task[];
  groups: Group[];
  summary: string;
  technicalContributions?: { id: string; detail: string; shas: string[] }[];
  activitySummary?: string;
  alerts: string[];
  distribution: Record<string, number>;
  openIds: string[];
  planIds: string[];
  teamChanges: number;
  importedCommits: {
    sha: string;
    at: string;
    author: string;
    title: string;
    url: string;
    direct: boolean;
  }[];
  outcomes: Outcome[];
  categoryIds: Record<string, string[]>;
  stats: {
    imported: number;
    created: number;
    commits: number;
    changes: number;
    merged: number;
    direct: number;
    open: number;
    seconds: number | null;
    reviews: number;
    prCommits?: number;
    participatingPrs?: number;
  };
  series: {
    day: string;
    future: boolean;
    merged: number;
    direct: number;
    other: number;
    prCommits?: number;
    reviews?: number;
  }[];
  sync: {
    finished: string;
    model: string;
    branches: Record<string, string>;
    branchCoverage?: boolean;
    branchGaps?: string[];
    totalPrs: number;
    commits: number;
    calls: number;
    hits: number;
    tokens: number;
    updated: number[];
  };
  receipts: {
    mode: string;
    purpose?: string;
    receipt?: { id: string; model: string; tokens: number; status: number };
  }[];
};
export type Status = {
  reportAgent?: boolean;
  version: number;
  busy: boolean;
  error: string;
  phase: string;
  repo: string;
  repos: string[];
  configured: boolean;
  history: { id: number; at: string; kind: string }[];
};
export type View =
  | { kind: "sources"; ids: string[]; title: string }
  | { kind: "pr"; id: string }
  | {
      kind: "events";
      name: string;
      eventKind?: string;
      pullId?: string;
      bin?: number;
      shas?: string[];
    }
  | { kind: "goal"; id: string }
  | { kind: "task"; n: number }
  | {
      kind:
        | "brief"
        | "connected"
        | "imports"
        | "repos"
        | "addMilestone"
        | "guide"
        | "history"
        | "versions"
        | "sync"
        | "share";
    };
export const fmt = (
  d: string,
  opts: Intl.DateTimeFormatOptions = { month: "short", day: "numeric" },
) =>
  new Date(d + "T12:00:00Z").toLocaleDateString("en-US", {
    timeZone: "UTC",
    ...opts,
  });
export const plus = (d: string, offset: number) =>
  new Date(Date.parse(d + "T00:00:00Z") + offset * 86400000)
    .toISOString()
    .slice(0, 10);
export const clock = (ts: string, zone: string) =>
  new Date(ts).toLocaleString("en-US", {
    timeZone: zone,
    month: "short",
    day: "numeric",
    hour: "numeric",
    minute: "2-digit",
  });
// A week can have only reviews or open work. Keep Daily inside the
// selected week, even when there is no activity or Monday was quiet.
export function dailyPeriod({ series }: Pick<Report, "series">) {
  const days = series.filter((d) => !d.future).reverse();
  const latest = days.find((d) => d.merged || d.direct || d.other) ?? days[0];
  return "daily-" + latest.day;
}
export function duration(seconds: number | null) {
  if (seconds === null) return "—";
  if (seconds < 60) return seconds + "s";
  if (seconds < 3600) return Math.round(seconds / 60) + "m";
  if (seconds < 86400) return +(seconds / 3600).toFixed(1) + "h";
  return +(seconds / 86400).toFixed(1) + "d";
}
export const labels: Record<string, string> = {
  merged: "Merged PR",
  direct: "Direct commit",
  branch: "Open work",
  branchCommit: "Branch commit",
  prCommit: "PR commit",
  opened: "Opened PR",
  closed: "Closed PR",
  review: "Review",
  otherBase: "Other branch",
};
export const color: Record<string, string> = {
  DevOps: "#8075a6",
  Mixed: "#7f8079",
  Feature: "#b77647",
  Fix: "#d88d73",
  Refactor: "#d8b373",
  Tests: "#7f987c",
  Docs: "#83a0b2",
  Other: "#e4c5a3",
};
export const linked = (l: RecordLink) =>
  l.decision === "linked" || l.decision === "confirm";
export const refLabel = (id: string) =>
  id.startsWith("p") ? "#" + id.slice(1) : id.slice(1, 8);
export const changes = (r: Report) =>
  r.events.filter((e) => ["merged", "direct"].includes(e.kind));
export const count = (n: number, unit: string) =>
  n + " " + unit + (n === 1 ? "" : "s");

// The PR detail includes everyone and its entire history. Only use the API's
// scoped events for credit, dates and links, even for an already merged PR.
export function contributions(r: Report) {
  if (r.scope === "all") return;
  const byPR = new Map<string, Event[]>();
  let commitCount = 0;
  for (const e of r.events) {
    if (e.kind !== "prCommit" && e.kind !== "review") continue;
    if (e.kind === "prCommit") commitCount++;
    if (!byPR.has(e.id)) byPR.set(e.id, []);
    byPR.get(e.id)!.push(e);
  }
  if (!byPR.size) return;
  const pulls = new Map(r.prs.map((p) => [p.id, p]));
  const evidence = new Map(
    r.events
      .filter((e) => e.kind === "prCommit" && e.sha)
      .map((e) => [e.sha, e]),
  );
  const groups = Array.from(byPR, ([id, entries]) => {
    const commits = entries.filter((e) => e.kind === "prCommit").length;
    const reviews = entries.length - commits;
    return {
      id,
      pull: pulls.get(id),
      entries,
      insights: (r.technicalContributions ?? [])
        .filter(
          (g) =>
            g.id === id &&
            g.shas.length > 0 &&
            g.shas.every((sha) => evidence.get(sha)?.id === id),
        )
        .map((g) => ({
          detail: g.detail,
          citations: g.shas.map((sha) => ({
            sha,
            url: evidence.get(sha)!.url,
          })),
        })),
      label: activityLabel(commits, reviews),
    };
  }).sort((a, b) => b.entries.length - a.entries.length);
  // Existing local processes serve the same evidence without these counters.
  const commits = r.stats.prCommits ?? commitCount;
  const prs = r.stats.participatingPrs ?? groups.length;
  const summary =
    r.activitySummary ||
    `@${r.contributor || r.viewer} contributed ${activityLabel(commits, r.stats.reviews)} across ${count(prs, "PR")}.`;
  return { commits, prs, groups, summary };
}
function activityLabel(commits: number, reviews: number) {
  return [
    commits && count(commits, "commit"),
    reviews && count(reviews, "review"),
  ]
    .filter(Boolean)
    .join(" and ");
}
export type Contributions = NonNullable<ReturnType<typeof contributions>>;

export function reportSummary(r: Report, activity = contributions(r)) {
  if (r.needsBrief)
    return "Summarizing @" + (r.contributor || r.viewer) + "’s changes…";
  if (r.summary) return r.summary;
  if (activity) {
    const breakdown = activity.groups
      .slice(0, 3)
      .map(
        ({ id, pull, label }) =>
          `${label} on ${refLabel(id)}${pull ? " (" + pull.state + ")" : ""}`,
      );
    return activity.summary + " " + breakdown.join(" · ");
  }
  if (r.stats.changes)
    return "The original GitHub entries for this period are listed below.";
  if (!r.events.length) return "No activity recorded for this period.";
  return labels[r.events[0].kind] + " · " + r.events[0].title;
}

// A running server may still round to whole percentages. Derive the same
// precision for both the chart and its share preview during an upgrade.
export function distributionRows(d: Edition) {
  if (!d.items.length || d.items[0].commitAuthors) return d.distribution;
  return d.distribution.map((row) => ({
    ...row,
    percent: Math.round((row.count * 1000) / d.items.length) / 10,
  }));
}

// A server already running when the UI is updated may still send the old
// empty-delivery introduction. Preserve its scoped Markdown evidence.
export function exportText(r: Report, text: string) {
  if (r.edition?.items.length && !r.edition.items[0].commitAuthors) {
    const d = r.edition;
    distributionRows(d).forEach(({ name, count, percent }, i) => {
      const start = "| " + name + " | " + count + " | ";
      text = text.replace(
        start + d.distribution[i].percent + "% |",
        start + percent + "% |",
      );
    });
    return text;
  }
  if (r.activitySummary !== undefined || r.stats.changes) return text;
  const activity = contributions(r);
  if (!activity) return text;
  return text.replace(
    /\nNo mainline changes in this period\.\n\n0 imported records[^\n]*\n/,
    () => "\n" + reportSummary(r, activity) + "\n",
  );
}

export function activityColumns(r: Report) {
  const cols = [
    {
      name: "Merged PRs",
      color: "#b77647",
      values: r.series.map((d) => d.merged),
    },
    {
      name: "Direct commits",
      color: "#88a387",
      values: r.series.map((d) => d.direct),
    },
  ];
  const other = r.series.map((d) => d.other);
  const personal = r.scope !== "all";
  // With an older daily response only the selected day's events are known.
  // Never infer what happened on the other six days from that subset.
  const split =
    personal &&
    (r.period.startsWith("weekly-") ||
      r.series.every(
        (d) => d.prCommits !== undefined && d.reviews !== undefined,
      ));
  if (split) {
    for (const [kind, name, color] of [
      ["prCommit", "Commits on PRs", "#527eae"],
      ["review", "Reviews", "#8774a7"],
    ]) {
      const values = r.series.map((d, i) => {
        const n =
          (kind === "prCommit" ? d.prCommits : d.reviews) ??
          r.events.filter((e) => e.day === d.day && e.kind === kind).length;
        other[i] -= n;
        return n;
      });
      if (values.some(Boolean)) cols.push({ name, color, values });
    }
  }
  if (!split || other.some(Boolean))
    cols.push({
      name: personal && !split ? "PR activity" : "Other events",
      color: personal && !split ? "#527eae" : "#dfdcd7",
      values: other,
    });
  return personal && cols.some((c) => c.values.some(Boolean))
    ? cols.filter((c) => c.values.some(Boolean))
    : cols;
}
export function eventsInBin(r: Report, bin: number) {
  if (r.period.startsWith("weekly"))
    return r.events.filter((e) => e.day === r.series[bin]?.day);
  const hour = new Intl.DateTimeFormat("en-US", {
    hour: "2-digit",
    hourCycle: "h23",
    timeZone: r.zone,
  });
  return r.events.filter((e) => Number(hour.format(new Date(e.at))) === bin);
}

export const selectedScope = (r: Report) =>
  r.contributor ? "@" + r.contributor : r.scope;
export const scopeParams = (choice: string): Record<string, string> =>
  choice.startsWith("@")
    ? { scope: "contributor", contributor: choice.slice(1) }
    : { scope: choice };
export const params = (r: Report) =>
  new URLSearchParams({
    repo: r.repo,
    version: String(r.version),
    period: r.period,
    ...scopeParams(selectedScope(r)),
    ...(r.audience ? { audience: r.audience } : {}),
  }).toString();
let accountId: number | null = null;
export function bindAccount(id: number | null) {
  accountId = id;
}
export function identityHeaders(): Record<string, string> {
  return accountId === null ? {} : { "X-WS-Account": String(accountId) };
}
export async function api<T>(url: string, body?: unknown): Promise<T> {
  const res = await fetch("/api/" + url, {
    cache: "no-store",
    method: body === undefined ? "GET" : "POST",
    headers: {
      ...identityHeaders(),
      ...(body === undefined
        ? {}
        : { "Content-Type": "application/json", "X-WhatShipped": "1" }),
    },
    body: JSON.stringify(body),
  });
  if (res.status === 401 && url !== "session") {
    window.location.replace("/reports");
    throw Error("Sign in with GitHub.");
  }
  if (!res.ok) {
    const problem = (await res.json().catch(() => null))?.detail;
    throw Error(
      typeof problem === "string"
        ? problem
        : "Request failed. Check your selection.",
    );
  }
  return res.json();
}

// The count and handle list must use the same selection as the timeline.
export function scopeLogins(r: Report) {
  if (r.scope !== "all") return [r.contributor || r.viewer].filter(Boolean);
  return (
    r.edition?.people ??
    Array.from(
      new Set(
        r.events.map((e) => e.author).filter((a) => a && a !== "[unlinked]"),
      ),
    )
  );
}
export const commitEvidence = (event: Event) =>
  ["direct", "prCommit", "branchCommit"].includes(event.kind);
