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
  opened: number;
};
export type Report = {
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
  };
  series: {
    day: string;
    future: boolean;
    merged: number;
    direct: number;
    other: number;
  }[];
  sync: {
    finished: string;
    model: string;
    branches: Record<string, string>;
    totalPrs: number;
    commits: number;
    calls: number;
    hits: number;
    tokens: number;
    updated: number[];
  };
  receipts: {
    mode: string;
    receipt?: { id: string; model: string; tokens: number; status: number };
  }[];
};
export type Status = {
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
  | { kind: "events"; name: string }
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
  prCommit: "PR commit",
  opened: "Opened PR",
  closed: "Closed PR",
  review: "Review",
  otherBase: "Other branch",
};
export const color: Record<string, string> = {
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
