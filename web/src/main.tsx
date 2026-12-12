import { createRoot } from "react-dom/client";
import { useState, useEffect, useRef, lazy, Suspense } from "react";
import {
  ArrowUpRight,
  ArrowRight,
  ChevronLeft,
  ChevronRight,
  RefreshCw,
  CalendarDays,
  History,
  GitPullRequest,
  GitMerge,
  GitCommitHorizontal,
  Activity as Pulse,
  Share2,
  Layers,
  Clock3,
  CircleHelp,
  Check,
  ChevronDown,
  BookOpen,
  TriangleAlert,
  Sparkles,
  ChartPie,
  Users,
  Flag,
  GitBranch,
  ExternalLink,
  FileText,
  Target,
} from "lucide-react";
import { Card } from "./components/ui/card";
import { Button } from "./components/ui/button";
import { Plan, PullRow, type Vote } from "./Plan";
import { Panel } from "./Panel";
import {
  api,
  fmt,
  plus,
  clock,
  duration,
  changes,
  refLabel,
  labels,
  color,
  type Status,
  type Report,
  type View,
  type Outcome,
} from "./data";
import "@fontsource-variable/inter";
import "./styles.css";
const Activity = lazy(() =>
  import("./Activity").then((m) => ({ default: m.Activity })),
);
const Distribution = lazy(() =>
  import("./Activity").then((m) => ({ default: m.Distribution })),
);

function Logo() {
  return (
    <div className="logo">
      <svg viewBox="0 0 36 36" width="32" height="32" aria-hidden>
        <rect width="36" height="36" rx="10" fill="#5b4de7" />
        <path d="m7 13 11-6 11 6-11 6z" fill="white" />
        <path
          d="m7 18 11 6 11-6M7 23l11 6 11-6"
          stroke="white"
          strokeWidth="2.4"
          strokeLinecap="round"
          strokeLinejoin="round"
          fill="none"
        />
      </svg>
      WhatShipped
    </div>
  );
}

function Landscape() {
  return (
    <svg
      className="scenery"
      aria-hidden
      viewBox="0 0 400 160"
      preserveAspectRatio="xMaxYMax slice"
    >
      <defs>
        <linearGradient id="mist">
          <stop stopColor="#f0efff" />
          <stop offset="1" stopColor="#e0dffc" />
        </linearGradient>
        <linearGradient id="veil">
          <stop stopColor="white" stopOpacity="0" />
          <stop offset=".6" stopColor="white" />
        </linearGradient>
        <mask id="fade">
          <path fill="url(#veil)" d="M0 0H400V160H0Z" />
        </mask>
      </defs>
      <g mask="url(#fade)">
        <path fill="url(#mist)" d="M0 0H400V160H0Z" />
        <circle cx="292" cy="64" r="35" fill="#ffddab" />
        <path
          fill="#cac7f6"
          d="M0 123 92 86 131 96 178 74 237 105 286 93 349 67 400 59V160H0Z"
        />
        <path
          fill="#ada8f4"
          d="M0 121Q60 85 128 115T238 107Q321 75 400 113V160H0Z"
        />
        <path
          fill="#8c84ed"
          d="M0 146Q78 107 163 129T306 106Q371 64 400 76V160H0Z"
        />
        <path fill="#6b60dc" d="M0 160Q90 104 221 138T400 109V160Z" />
        <path fill="#5146be" d="M168 160Q288 143 337 127T400 117V160Z" />
        <path
          d="M219 45q5-3 10 2 3-6 9-6m-46 20q4-2 7 1 3-4 7-4m44-33q4-1 7 2 2-4 7-4"
          fill="none"
          stroke="#6b63bd"
          strokeWidth="1.5"
          strokeLinecap="round"
        />
      </g>
    </svg>
  );
}
function GroupRow({ g, open }: { g: Outcome; open: (v: View) => void }) {
  const single = g.parts.length === 1 ? g.parts[0] : null;
  return (
    <button
      className="outcome"
      onClick={() =>
        open(
          g.milestone
            ? { kind: "goal", id: g.milestone }
            : { kind: "sources", title: g.title, ids: g.ids },
        )
      }
    >
      <span className="outcomeText">
        <strong>{g.title}</strong>
        {single ? (
          <span>{single.detail || single.title}</span>
        ) : (
          <span>{g.parts.map((p) => p.title).join(" · ")}</span>
        )}
        <span className="tags">
          {g.milestone ? (
            <span className="pill purple">
              <Flag size={12} />
              {g.milestone}
            </span>
          ) : (
            single && (
              <span className="pill neutral">
                <i style={{ background: color[single.category] }} />
                {single.raw ? "GitHub" : single.category}
              </span>
            )
          )}
          {g.ids.map((id) => (
            <span key={id}>
              {id.startsWith("p") ? (
                <GitMerge size={13} />
              ) : (
                <GitCommitHorizontal size={13} />
              )}
              {refLabel(id)}
            </span>
          ))}
        </span>
      </span>
      <ChevronRight size={17} />
    </button>
  );
}

function App() {
  const [repo, setRepo] = useState(localStorage.getItem("ws-repo") || "");
  const [status, setStatus] = useState<Status>();
  const [r, setReport] = useState<Report>();
  const [fixed, setFixed] = useState<number>();
  const [period, setPeriod] = useState("");
  const [scope, setScope] = useState("all");
  const [plan, showPlan] = useState(false);
  const [view, open] = useState<View>();
  const [error, fail] = useState("");
  const [notice, tell] = useState("");
  const [saving, setSaving] = useState(false);
  const [tick, bump] = useState(0);
  const busy = useRef(false);
  const refresh = () => bump((v) => v + 1);
  const qs = repo ? "?repo=" + encodeURIComponent(repo) : "";
  useEffect(() => {
    let stop = false,
      timer: number;
    async function poll() {
      try {
        const st = await api<Status>("status" + qs);
        if (stop) return;
        setStatus(st);
        if (busy.current && !st.busy && !st.error) tell("GitHub sync complete");
        busy.current = st.busy;
        timer = window.setTimeout(poll, st.busy ? 1400 : 8000);
      } catch (e) {
        if (!stop) {
          fail(String(e));
          timer = window.setTimeout(poll, 8000);
        }
      }
    }
    poll();
    return () => {
      stop = true;
      clearTimeout(timer);
    };
  }, [repo, tick]);
  const version = fixed || status?.version;
  useEffect(() => {
    if (!status || !version || (repo && status.repo !== repo)) return;
    let stop = false;
    const args = new URLSearchParams({
      repo: status.repo,
      version: String(version),
      scope,
    });
    if (period) args.set("period", period);
    api<Report>("report?" + args)
      .then((result) => {
        if (!stop) {
          setReport(result);
          fail("");
        }
      })
      .catch((e) => {
        if (!stop) fail(String(e));
      });
    return () => {
      stop = true;
    };
  }, [version, scope, period, repo, status?.repo, tick]);
  useEffect(() => {
    if (notice) {
      const t = setTimeout(() => tell(""), 3000);
      return () => clearTimeout(t);
    }
  }, [notice]);
  function selectRepo(name: string) {
    open(undefined);
    busy.current = false;
    if (name !== status?.repo) {
      setStatus(undefined);
      setReport(undefined);
    }
    setRepo(name);
    setPeriod("");
    setFixed(undefined);
    setScope("all");
    showPlan(false);
    fail("");
    refresh();
    localStorage.setItem("ws-repo", name);
  }
  async function sync() {
    setSaving(true);
    try {
      await api("sync" + qs, {});
      setFixed(undefined);
      refresh();
    } catch (e) {
      fail(String(e));
    } finally {
      setSaving(false);
    }
  }
  const vote: Vote = async (link, action) => {
    if (!r || saving) return;
    setSaving(true);
    try {
      await api("review" + qs, { key: link.key, version: r.version, action });
      refresh();
      tell(
        action === "undo"
          ? "Original link restored"
          : action === "confirm"
            ? "Link confirmed"
            : "Link removed from the plan",
      );
    } catch (e) {
      tell(String(e));
      refresh();
    } finally {
      setSaving(false);
    }
  };
  async function match(pr: number, target: string) {
    if (!r || saving) return;
    setSaving(true);
    try {
      await api("match" + qs, { version: r.version, pr, target });
      refresh();
      tell("Link saved locally");
    } catch (e) {
      tell(String(e));
      refresh();
    } finally {
      setSaving(false);
    }
  }
  const loading = status?.busy || saving;
  const syncBtn = (
    <Button className="action" disabled={loading} onClick={sync}>
      <RefreshCw size={15} className={loading ? "spin" : ""} />
      {status?.busy ? "Syncing…" : "Sync GitHub"}
    </Button>
  );
  if (!r || !status)
    return (
      <main className="initial">
        <Logo />
        <h1>
          {error || status?.error
            ? "Could not load the report"
            : "Preparing your report"}
        </h1>
        <p>
          {error || status?.error || status?.phase || "Connecting to GitHub"}
        </p>
        {syncBtn}
        {(error || status?.error) && (
          <button onClick={() => selectRepo(status?.repos[0] || "")}>
            Return to the default repository
          </button>
        )}
      </main>
    );
  const week = r.series[0].day,
    daily = r.period.startsWith("daily"),
    stamp = r.period.slice(r.period.indexOf("-") + 1);
  const step = daily ? 1 : 7;
  const selectDay = (d: string) => setPeriod("daily-" + d);
  const pickDaily = () => selectDay(r.events[0]?.day || week);
  const hintCount = r.prs
    .filter((p) => r.planIds.includes(p.id))
    .flatMap((p) => p.links)
    .filter((l) => l.decision === "suggested").length;
  const nav = (delta: number) =>
    setPeriod((daily ? "daily-" : "weekly-") + plus(stamp, step * delta));
  const { stats } = r;
  const all = changes(r);
  const metrics = [
    {
      title: "Mainline changes",
      value: stats.changes,
      icon: Layers,
      tone: "purple",
      caption: stats.merged + " merged + " + stats.direct + " direct",
    },
    {
      title: "Merged PRs",
      value: stats.merged,
      icon: GitMerge,
      tone: "teal",
      caption: "Into " + r.branch,
    },
    {
      title: "Median time to merge",
      value: duration(stats.seconds),
      icon: Clock3,
      tone: "blue",
      caption: "PR opened → merged",
    },
    {
      title: "Open PRs",
      value: stats.open,
      icon: GitPullRequest,
      tone: "amber",
      caption: "Including drafts at cutoff",
    },
  ];
  const gotoSources = (ids: string[], title: string) =>
    open({ kind: "sources", ids, title });
  const other = r.events.filter((e) => !["merged", "direct"].includes(e.kind));
  const fixedView =
    !!fixed || r.version !== status.version || saving || r.scope !== scope;
  return (
    <>
      <header>
        <div className="wrap top">
          <Logo />
          <div className="navrule" />
          <button
            className="repo"
            aria-label="Select repository"
            onClick={() => open({ kind: "repos" })}
          >
            <GitBranch size={16} />
            <span>{r.repo}</span>
            <ChevronDown size={14} />
          </button>
          <a
            className="tool repoLink"
            href={"https://github.com/" + r.repo}
            target="_blank"
            rel="noreferrer"
            aria-label="Open GitHub repository"
          >
            <ExternalLink size={15} />
          </a>
          <div className="grow" />
          <button
            className="tool"
            aria-label="How to use WhatShipped"
            onClick={() => open({ kind: "guide" })}
          >
            <CircleHelp size={18} />
          </button>
          <button
            className="tool"
            aria-label="Report history"
            onClick={() => open({ kind: "history" })}
          >
            <History size={18} />
          </button>
          <button className="syncTime" onClick={() => open({ kind: "sync" })}>
            <i className={status.error ? "dot red" : "dot"} />
            {status.busy
              ? status.phase
              : status.error
                ? "Sync failed"
                : "Synced " + clock(r.sync.finished, r.zone)}
            <ChevronDown size={12} />
          </button>
          {syncBtn}
        </div>
      </header>
      <main className="wrap page">
        {(error || status.error) && (
          <div role="alert" className="warn">
            <TriangleAlert />
            {error || status.error} · Last successful snapshot shown.
            <button
              onClick={() => {
                setPeriod("");
                setScope("all");
                refresh();
              }}
            >
              Reset
            </button>
          </div>
        )}
        {fixed && (
          <div className="warn">
            Historical snapshot #{fixed}
            <button
              onClick={() => {
                setFixed(undefined);
                setPeriod("");
              }}
            >
              Return to latest
            </button>
          </div>
        )}
        {(r.alerts.length > 0 || !status.configured) && (
          <button className="warn" onClick={() => open({ kind: "sync" })}>
            <TriangleAlert size={16} />
            {r.alerts[0] || "DeepSeek key missing"} · GitHub records remain
            available.
          </button>
        )}
        <nav>
          <button onClick={() => open({ kind: "repos" })}>
            <GitBranch size={16} />
            Repositories
          </button>
          <button aria-pressed={!plan} onClick={() => showPlan(false)}>
            <FileText size={16} />
            Reports
          </button>
          <button aria-pressed={plan} onClick={() => showPlan(true)}>
            <Target size={16} />
            Planned vs shipped{hintCount > 0 && <b>{hintCount}</b>}
          </button>
        </nav>
        <div className="titleRow">
          <h1>
            {plan
              ? "Planned vs shipped"
              : daily
                ? "Daily report"
                : "Weekly report"}
          </h1>
          <div className="titleActions">
            <div className="toggle">
              <button
                aria-pressed={!daily}
                onClick={() => setPeriod("weekly-" + week)}
              >
                Weekly
              </button>
              <button
                aria-pressed={daily}
                onClick={() => !daily && pickDaily()}
              >
                Daily
              </button>
            </div>
            <div className="weekPick">
              <button
                disabled={plus(stamp, -step) < r.first}
                aria-label="Previous period"
                onClick={() => nav(-1)}
              >
                <ChevronLeft />
              </button>
              <span>
                <CalendarDays size={16} />
                {r.span}
              </span>
              <button
                disabled={plus(stamp, step) > r.today}
                aria-label="Next period"
                onClick={() => nav(1)}
              >
                <ChevronRight />
              </button>
            </div>
            <label className="select">
              <Users size={15} />
              <select
                aria-label="Report scope"
                value={scope}
                onChange={(e) => setScope(e.target.value)}
              >
                <option value="all">All contributors</option>
                <option value="mine" disabled={!r.viewer}>
                  My work
                </option>
              </select>
              <ChevronDown size={14} />
            </label>
            <Button
              variant="outline"
              className="outlineBtn"
              onClick={() => open({ kind: "share" })}
            >
              <Share2 size={14} />
              Share
            </Button>
          </div>
        </div>
        {plan ? (
          <Plan r={r} open={open} vote={fixedView ? undefined : vote} />
        ) : (
          <div className="reportBody" key={r.period + r.scope}>
            <section className="hero">
              <Landscape />
              <div>
                <div className="heading">
                  <Sparkles size={17} />{" "}
                  {r.summary ? "AI summary" : "Activity summary"}
                </div>
                <p>
                  {r.summary ||
                    (stats.changes
                      ? "GitHub recorded " +
                        stats.changes +
                        " changes. Read the original entries below."
                      : other.length
                        ? "No changes landed on " +
                          r.branch +
                          ". " +
                          (other.length === 1
                            ? "One activity recorded"
                            : other.length + " activities recorded") +
                          " · " +
                          other[0].title
                        : "No activity recorded for this period.")}
                </p>
                <div className="summaryLinks">
                  {stats.imported > 0 ? (
                    <button onClick={() => open({ kind: "imports" })}>
                      {stats.imported} imported{" "}
                      {stats.imported === 1 ? "record" : "records"} ·{" "}
                      {stats.created} {stats.created === 1 ? "PR" : "PRs"} +{" "}
                      {stats.commits}{" "}
                      {stats.commits === 1 ? "commit" : "commits"}{" "}
                      <ArrowRight size={14} />
                    </button>
                  ) : other.length > 0 ? (
                    <button
                      onClick={() =>
                        open({ kind: "events", name: "Activity log" })
                      }
                    >
                      View open work and activity <ArrowRight size={14} />
                    </button>
                  ) : null}
                  {stats.open > 0 && (
                    <button
                      onClick={() => open({ kind: "events", name: "Open PRs" })}
                    >
                      {r.openIds.length === 1
                        ? "Still open " + refLabel(r.openIds[0])
                        : stats.open + " PRs still open"}{" "}
                      <ArrowRight size={14} />
                    </button>
                  )}
                </div>
              </div>
            </section>
            <div className="metrics">
              {metrics.map(({ title, value, icon: Icon, tone, caption }, i) => (
                <button
                  key={title}
                  onClick={() =>
                    i === 3
                      ? open({ kind: "events", name: "Open PRs" })
                      : gotoSources(
                          all
                            .filter((e) => !i || e.kind === "merged")
                            .map((e) => e.id),
                          title,
                        )
                  }
                >
                  <span className={"symbol " + tone}>
                    <Icon size={18} />
                  </span>
                  <span>{title}</span>
                  <strong>{value}</strong>
                  <small>{caption}</small>
                </button>
              ))}
            </div>
            <div className="graphs">
              <Card className="box">
                <div className="panelHeading">
                  <div className="heading">
                    <Pulse size={18} />
                    <h2>Activity by day</h2>
                  </div>
                  <span className="subtle">
                    {fmt(week)}–{fmt(plus(week, 6))} · ET
                  </span>
                </div>
                <Suspense fallback={<div className="bars" />}>
                  <Activity r={r} select={selectDay} />
                </Suspense>
              </Card>
              <Card className="box">
                <div className="panelHeading">
                  <div className="heading">
                    <ChartPie size={17} />
                    <h2>Work distribution</h2>
                  </div>
                </div>
                <Suspense fallback={null}>
                  <Distribution
                    r={r}
                    pick={(s) => gotoSources(r.categoryIds[s], s + " changes")}
                  />
                </Suspense>
              </Card>
            </div>
            <div className="layout">
              <Card className="box">
                <div className="panelHeading">
                  <h2>What landed</h2>
                  <span className="subtle">
                    {r.branch} · {stats.changes} changes
                  </span>
                </div>
                {r.outcomes.map((g) => (
                  <GroupRow key={g.ids.join()} g={g} open={open} />
                ))}
                {!r.groups.length && (
                  <p className="empty">
                    No merges or direct commits in this period.
                  </p>
                )}
                <button
                  className="footLink"
                  onClick={() => open({ kind: "sync" })}
                >
                  View model receipts <ArrowRight size={15} />
                </button>
              </Card>
              <aside>
                <Card className="box">
                  <div className="panelHeading">
                    <div className="heading">
                      <Flag size={16} />
                      <h2>Milestone progress</h2>
                    </div>
                  </div>
                  <a
                    className="briefGoal"
                    href={r.goal.source}
                    target="_blank"
                    rel="noreferrer"
                  >
                    <b>
                      Project goal <ArrowUpRight size={13} />
                    </b>
                    {r.goal.objective}
                  </a>
                  {r.milestones.map((m) => (
                    <button
                      key={m.id}
                      className="taskRow"
                      onClick={() => open({ kind: "goal", id: m.id })}
                    >
                      <span>
                        <strong>{m.name}</strong>
                        <span className="tags">
                          {m.id} ·{" "}
                          {m.merged.map(refLabel).join(", ") || "No merged PRs"}
                        </span>
                      </span>
                      <span className="pill purple">
                        {m.merged.length} merged
                      </span>
                      <ChevronRight size={14} />
                    </button>
                  ))}
                  <button className="footLink" onClick={() => showPlan(true)}>
                    See planned vs shipped <ArrowRight size={14} />
                  </button>
                </Card>
                <Card className="box">
                  <div className="panelHeading">
                    <h2>Open pull requests</h2>
                    <span className="pill neutral">{stats.open}</span>
                  </div>
                  {r.prs
                    .filter((p) => r.openIds.includes(p.id))
                    .map((p) => (
                      <PullRow key={p.id} p={p} open={open} />
                    ))}
                  {!stats.open && (
                    <p className="empty">No open pull requests at cutoff.</p>
                  )}
                </Card>
                {!!other.length && (
                  <Card className="box">
                    <div className="panelHeading">
                      <h2>Other activity</h2>
                    </div>
                    {other.slice(0, 3).map((e, i) => (
                      <a
                        key={i}
                        href={e.url}
                        target="_blank"
                        rel="noreferrer"
                        className="event"
                      >
                        <BookOpen size={16} />
                        <span>
                          <span className="eventInfo">
                            {labels[e.kind]} · {clock(e.at, r.zone)}
                          </span>
                          {e.title}
                        </span>
                        <ArrowUpRight size={14} />
                      </a>
                    ))}
                    <button
                      className="footLink"
                      onClick={() =>
                        open({ kind: "events", name: "Activity log" })
                      }
                    >
                      View all activity <ArrowRight size={14} />
                    </button>
                  </Card>
                )}
              </aside>
            </div>
          </div>
        )}
        <footer>
          Snapshot #{r.version} · {r.zone} · Merged work may still await
          release.
          <button onClick={() => open({ kind: "sync" })}>
            Data & model activity <ArrowUpRight size={14} />
          </button>
        </footer>
      </main>
      {view && (
        <Panel
          key={JSON.stringify(view)}
          {...{ view, open, r, status, tell, selectRepo, match }}
          vote={fixedView ? undefined : vote}
          restore={(v) => {
            setFixed(v);
            setPeriod("");
            setScope("all");
            open(undefined);
          }}
        />
      )}
      {notice && (
        <div role="status" className="toast">
          <Check size={16} />
          {notice}
        </div>
      )}
    </>
  );
}
createRoot(document.getElementById("root")!).render(<App />);
