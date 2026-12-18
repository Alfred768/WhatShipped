import { useState, useEffect, type ReactNode } from "react";
import {
  ArrowUpRight,
  CalendarDays,
  ChevronDown,
  ChevronLeft,
  ChevronRight,
  CircleHelp,
  FileText,
  GitCommitHorizontal,
  GitPullRequest,
  History,
  ListChecks,
  PanelLeft,
  RefreshCw,
  Server,
  Zap,
} from "lucide-react";
import { ContributorFilter } from "./ContributorFilter";
import { SignOut } from "./SignIn";
import { Logo } from "./Logo";
import { Dialog, DialogContent, DialogTitle } from "./components/ui/dialog";
import {
  clock,
  scopeLogins,
  dailyPeriod,
  plus,
  type Report,
  type Audience,
  audiences,
  type Status,
  type View,
} from "./data";

export type Page = "reports" | "plan" | "integration";
export const pages = {
  reports: "Reports",
  plan: "Planned vs shipped",
  integration: "Integrations",
};
type Open = (v: View) => void;
type ShellProps = {
  page: Page;
  go: (p: Page) => void;
  open: Open;
  r: Report;
  status: Status;
  onSync: () => void;
  children: ReactNode;
};

export function Workspace({
  page,
  go,
  open,
  r,
  status,
  onSync,
  children,
}: ShellProps) {
  const [collapsed, collapse] = useState(false);
  const [mobile, showMobile] = useState(false);
  const [account, showAccount] = useState(false);
  useEffect(() => {
    const media = window.matchMedia("(max-width: 900px)");
    function resize() {
      showMobile(false);
      showAccount(false);
    }
    media.addEventListener("change", resize);
    return () => media.removeEventListener("change", resize);
  }, []);
  const pending = r.prs
    .filter((p) => r.planIds.includes(p.id))
    .flatMap((p) => p.links)
    .filter((l) => l.decision === "suggested").length;
  const menu = [
    { icon: Zap, label: "Integration", page: "integration" as const },
    { icon: FileText, label: "Reports", page: "reports" as const },
    { icon: ListChecks, label: "Planned vs shipped", page: "plan" as const },
  ];
  function wrap(fn: () => void) {
    return () => {
      showAccount(false);
      showMobile(false);
      fn();
    };
  }
  const sidebar = (
    <div className="sideContent">
      <Logo />
      <nav aria-label="Workspace">
        {menu.map((m) => (
          <button
            key={m.page}
            aria-current={page === m.page ? "page" : undefined}
            onClick={wrap(() => go(m.page))}
          >
            <m.icon />
            {m.label}
            {m.page === "plan" && pending > 0 && <small>{pending}</small>}
          </button>
        ))}
        <button onClick={wrap(() => open({ kind: "history" }))}>
          <History />
          Report history
        </button>
        <button onClick={wrap(() => open({ kind: "guide" }))}>
          <CircleHelp />
          Help
        </button>
      </nav>
      <div className="sideBottom">
        <div className="usage">
          <button
            onClick={wrap(() => open({ kind: "sync" }))}
            className="usageTitle"
            title="View GitHub snapshot and AI receipts"
          >
            GitHub sync{" "}
            <span>
              {status.busy ? "Syncing" : status.error ? "Failed" : "Every 15m"}
            </span>
          </button>
          <button onClick={wrap(() => go("integration"))}>
            <Server />
            Repositories <b>{status.repos.length}</b>
          </button>
          <button onClick={wrap(() => open({ kind: "sync" }))}>
            <GitPullRequest />
            Imported PRs <b>{r.sync.totalPrs}</b>
          </button>
          <button onClick={wrap(() => open({ kind: "sync" }))}>
            <GitCommitHorizontal />
            Mainline commits <b>{r.sync.commits}</b>
          </button>
          <button className="action" disabled={status.busy} onClick={onSync}>
            <RefreshCw className={status.busy ? "spin" : ""} />
            {status.busy ? "Syncing…" : "Sync GitHub"}
          </button>
        </div>
      </div>
    </div>
  );
  return (
    <div className={"shell" + (collapsed ? " collapsed" : "")}>
      <aside className="sidebar">{sidebar}</aside>
      <Dialog open={mobile} onOpenChange={showMobile}>
        <DialogContent className="mobileNav" aria-describedby={undefined}>
          <DialogTitle className="sr-only">Navigation</DialogTitle>
          {sidebar}
        </DialogContent>
      </Dialog>
      <main>
        <header className="topbar">
          <button
            className="iconBtn"
            aria-label="Toggle sidebar"
            onClick={() =>
              window.matchMedia("(max-width: 900px)").matches
                ? showMobile(true)
                : collapse(!collapsed)
            }
          >
            <PanelLeft />
          </button>
          <strong>{pages[page]}</strong>
          <button className="syncStatus" onClick={() => open({ kind: "sync" })}>
            {status.busy ? (
              status.phase
            ) : status.error ? (
              "Sync failed"
            ) : (
              <span>
                <span className="syncLabel">
                  {r.version === status.version ? "Synced" : "Snapshot"}{" "}
                </span>
                {clock(r.sync.finished, r.zone)} ET
              </span>
            )}{" "}
            <ChevronDown />
          </button>
          <div
            className="accountWrap"
            onBlur={(e) => {
              if (!e.currentTarget.contains(e.relatedTarget))
                showAccount(false);
            }}
            onKeyDown={(e) => {
              if (e.key === "Escape") showAccount(false);
            }}
          >
            <button
              className="account"
              aria-label="Account menu"
              onClick={() => showAccount(!account)}
              aria-expanded={account}
            >
              <span>{(r.viewer || "L").slice(0, 2).toUpperCase()}</span>
              <ChevronDown size={14} />
            </button>
            {account && (
              <div className="accountMenu">
                <div className="sessionIdentity">
                  Signed in as <b>@{r.viewer}</b>
                </div>
                <a
                  href={"https://github.com/" + r.repo}
                  target="_blank"
                  rel="noreferrer"
                >
                  Open repository <ArrowUpRight />
                </a>
                <SignOut />
              </div>
            )}
          </div>
        </header>
        <div className="page">{children}</div>
      </main>
    </div>
  );
}

type ControlsProps = {
  audience: Audience;
  chooseAudience: (a: Audience) => void;
  r: Report;
  scope: string;
  setScope: (s: string) => void;
  status: Status;
  selectRepo: (s: string) => void;
  plan: boolean;
  setPeriod: (s: string) => void;
};
export function Controls({
  audience,
  chooseAudience,
  r,
  scope,
  setScope,
  status,
  selectRepo,
  plan,
  setPeriod,
}: ControlsProps) {
  const week = r.series[0].day,
    daily = r.period.startsWith("daily"),
    stamp = r.period.slice(r.period.indexOf("-") + 1);
  const step = daily ? 1 : 7;
  const people = scopeLogins(r);
  const [expanded, expand] = useState(false);
  const members = expanded ? people : people.slice(0, 6);
  const nav = (delta: number) =>
    setPeriod((daily ? "daily-" : "weekly-") + plus(stamp, step * delta));
  return (
    <div className="pageHead">
      <div className="periodTitle">
        <h1>
          {plan
            ? "Planned vs shipped"
            : daily
              ? "Daily Report"
              : "Weekly Report"}
        </h1>
        <div className="dateControl">
          <button
            className="iconBtn"
            disabled={plus(stamp, -step) < r.first}
            aria-label="Previous period"
            onClick={() => nav(-1)}
          >
            <ChevronLeft />
          </button>
          <span>
            <CalendarDays />
            {r.span} · ET
          </span>
          <button
            className="iconBtn"
            disabled={plus(stamp, step) > r.today}
            aria-label="Next period"
            onClick={() => nav(1)}
          >
            <ChevronRight />
          </button>
        </div>
      </div>
      <div className="filters">
        <label className="select repoSelect">
          <select
            aria-label="Select repository"
            value={r.repo}
            onChange={(e) => selectRepo(e.target.value)}
          >
            {status.repos.map((name) => (
              <option key={name} value={name}>
                {name}
              </option>
            ))}
          </select>
          <ChevronDown />
        </label>
        <div className="toggle">
          <button
            aria-pressed={!daily}
            onClick={() => setPeriod("weekly-" + week)}
          >
            Weekly
          </button>
          <button
            aria-pressed={daily}
            onClick={() => !daily && setPeriod(dailyPeriod(r))}
          >
            Daily
          </button>
        </div>
      </div>
      <section className="wsScope">
        <div className="wsScopeChoice">
          <h2>Reporting scope</h2>
          <div
            className="toggle scopeToggle"
            role="group"
            aria-label="Reporting scope"
          >
            <button
              aria-pressed={scope === "all"}
              onClick={() => setScope("all")}
            >
              All contributors (
              {r.scope === "all"
                ? people.length
                : (r.contributors ?? []).filter(
                    (c) =>
                      c.changes ||
                      c.commits ||
                      c.branchCommits ||
                      c.opened ||
                      c.reviews,
                  ).length}
              )
            </button>
            <button
              aria-pressed={scope === "mine"}
              disabled={!r.viewer}
              onClick={() => setScope("mine")}
            >
              My work
            </button>
            {r.contributors && <ContributorFilter r={r} select={setScope} />}
          </div>
        </div>
        {!plan && status.reportAgent && (
          <label
            className="wsAudience"
            title="Changes the report focus only. Access and attribution stay the same."
          >
            Write for
            <select
              value={audience}
              onChange={(e) => chooseAudience(e.target.value as Audience)}
            >
              {Object.entries(audiences).map(([id, label]) => (
                <option key={id} value={id}>
                  {label}
                </option>
              ))}
            </select>
          </label>
        )}
        <div className="wsRoster" role="status">
          {members.map((login) => (
            <button
              key={login}
              onClick={() =>
                setScope(login === r.viewer ? "mine" : "@" + login)
              }
            >
              @{login}
            </button>
          ))}
          {people.length > 6 && (
            <button onClick={() => expand(!expanded)}>
              {expanded ? "Show less" : "+" + (people.length - 6) + " more"}
            </button>
          )}
          {!people.length && <span>No linked contributors in this period</span>}
          {scope !== "all" && !r.events.length && (
            <span> · No activity in this period</span>
          )}
        </div>
      </section>
      {!status.reportAgent && (
        <div className="warn" role="status">
          This server predates the report agent. Open the address printed by the
          latest WhatShipped launcher.
        </div>
      )}
      {status.reportAgent && !r.edition?.agent && (
        <div className="warn" role="status">
          This copy predates the report agent. Select a more recent snapshot or
          sync to investigate the same period.
        </div>
      )}
    </div>
  );
}
