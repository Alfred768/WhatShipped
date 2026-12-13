import { lazy, Suspense } from "react";
import {
  ArrowRight,
  ArrowUpRight,
  ChevronRight,
  GitMerge,
  Share2,
  Sparkles,
} from "lucide-react";
import { Card } from "./components/ui/card";
import { PullRow } from "./Plan";
import {
  fmt,
  changes,
  duration,
  labels,
  clock,
  refLabel,
  type Report,
  type View,
} from "./data";

const Activity = lazy(() =>
  import("./Activity").then((m) => ({ default: m.Activity })),
);
const Distribution = lazy(() =>
  import("./Activity").then((m) => ({ default: m.Distribution })),
);
type Open = (v: View) => void;

export function summary(r: Report) {
  if (r.needsBrief) return "Summarizing @" + r.contributor + "’s changes…";
  if (r.summary) return r.summary;
  if (r.stats.changes)
    return "The original GitHub entries for this period are listed below.";
  if (!r.events.length) return "No activity recorded for this period.";
  return (
    "No changes landed on " +
    r.branch +
    ". " +
    labels[r.events[0].kind] +
    " · " +
    r.events[0].title
  );
}

function Metrics({ r, open }: { r: Report; open: Open }) {
  const { stats } = r;
  const changesList = changes(r);
  const merges = changesList.filter((e) => e.kind === "merged");
  const cards = [
    {
      title: "Mainline changes",
      value: stats.changes,
      line: stats.merged + " merged + " + stats.direct + " direct",
      ids: changesList,
    },
    {
      title: "Merged PRs",
      value: stats.merged,
      line: "Merged into " + r.branch,
      ids: merges,
    },
    {
      title: "Open PRs",
      value: stats.open,
      line: "Including drafts at cutoff",
      ids: null,
    },
    {
      title: "Median time to merge",
      value: duration(stats.seconds),
      line: "From PR creation to merge",
      ids: merges,
    },
  ];
  return (
    <div className="metrics">
      {cards.map(({ title, value, line, ids }) => (
        <button
          className="metric"
          key={title}
          onClick={() =>
            open(
              ids
                ? { kind: "sources", title, ids: ids.map((e) => e.id) }
                : { kind: "events", name: "Open PRs" },
            )
          }
        >
          <span>{title}</span>
          <strong>{value}</strong>
          <small>{line}</small>
        </button>
      ))}
    </div>
  );
}

export function ReportPage({
  r,
  open,
  selectDay,
  showPlan,
}: {
  r: Report;
  open: Open;
  selectDay: (s: string) => void;
  showPlan: () => void;
}) {
  const { stats } = r;
  const other = r.events.filter((e) => !["direct", "merged"].includes(e.kind));
  return (
    <div className="reportBody">
      <Metrics r={r} open={open} />
      <Card className="box highlights">
        <div className="panelHeading">
          <h2>
            {r.summary && <Sparkles size={17} className="accent" />}
            {r.summary ? "AI Summary" : "Activity Summary"}
          </h2>
          <div className="actions">
            <button
              className="outlineBtn"
              onClick={() => open({ kind: "share" })}
            >
              <Share2 />
              Share
            </button>
            <button className="action" onClick={() => open({ kind: "brief" })}>
              View Report
            </button>
          </div>
        </div>
        <p aria-live="polite">{summary(r)}</p>
        <div className="summaryMeta">
          {stats.imported > 0 ? (
            <button onClick={() => open({ kind: "imports" })}>
              {stats.imported} imported{" "}
              {stats.imported === 1 ? "record" : "records"} · {stats.created}{" "}
              {stats.created === 1 ? "PR" : "PRs"} + {stats.commits}{" "}
              {stats.commits === 1 ? "commit" : "commits"}
              <ChevronRight />
            </button>
          ) : (
            <button
              onClick={() => open({ kind: "events", name: "Activity log" })}
            >
              View activity log
              <ChevronRight />
            </button>
          )}
          {r.openIds.length === 1 && (
            <button onClick={() => open({ kind: "pr", id: r.openIds[0] })}>
              Still open {refLabel(r.openIds[0])}
              <ChevronRight />
            </button>
          )}
        </div>
      </Card>
      <div className="graphs">
        <Card className="box">
          <div className="panelHeading">
            <h2>Activity by day</h2>
            <span className="subtle">
              {fmt(r.series[0].day)}–{fmt(r.series[6].day)} · ET
            </span>
          </div>
          <Suspense fallback={<div className="bars" />}>
            <Activity r={r} select={selectDay} />
          </Suspense>
        </Card>
        <Card className="box">
          <div className="panelHeading">
            <h2>Work distribution</h2>
            <span className="subtle">{r.branch}</span>
          </div>
          <Suspense fallback={<div className="bars" />}>
            <Distribution
              r={r}
              pick={(s) =>
                open({
                  kind: "sources",
                  title: s + " changes",
                  ids: r.categoryIds[s],
                })
              }
            />
          </Suspense>
        </Card>
      </div>
      <Card className="box landing">
        <div className="panelHeading">
          <h2>What landed</h2>
          <button className="plainLink" onClick={showPlan}>
            Planned vs shipped
            <ArrowRight />
          </button>
        </div>
        <a
          href={r.goal.source}
          className="briefGoal"
          target="_blank"
          rel="noreferrer"
        >
          <strong>
            {r.goal.file === "GitHub" ? "Repository context" : "Project goal"}{" "}
            <ArrowUpRight size={13} />
          </strong>{" "}
          {r.goal.objective}
        </a>
        <div className="outcomeLine columnNames">
          <span>Outcome</span>
          <span>Milestone</span>
          <span>Sources</span>
          <span />
        </div>
        {r.outcomes.map((g) => (
          <button
            key={g.ids.join()}
            className="outcomeLine"
            onClick={() =>
              open(
                g.milestone
                  ? { kind: "goal", id: g.milestone }
                  : { kind: "sources", title: g.title, ids: g.ids },
              )
            }
          >
            <span>
              <strong>{g.title}</strong>
              <small>
                {g.parts.length > 1
                  ? g.parts.map((p) => p.title).join(" · ")
                  : g.parts[0].detail}
              </small>
            </span>
            <span>
              {g.milestone ? (
                <span className="pill neutral">{g.milestone}</span>
              ) : (
                "—"
              )}
            </span>
            <span className="sourceList">
              {g.ids.map((id) => (
                <span key={id}>
                  {id[0] === "p" && <GitMerge />}
                  {refLabel(id)}
                </span>
              ))}
            </span>
            <ChevronRight />
          </button>
        ))}
        {!r.outcomes.length && (
          <p className="empty">No merges or direct commits in this period.</p>
        )}
      </Card>
      <div className="graphs lower">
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
        <Card className="box">
          <div className="panelHeading">
            <h2>Other activity</h2>
            <button
              className="plainLink"
              onClick={() => open({ kind: "events", name: "Activity log" })}
            >
              View all <ArrowRight />
            </button>
          </div>
          {other.slice(0, 3).map((e, i) => (
            <a
              key={i}
              className="event"
              href={e.url}
              target="_blank"
              rel="noreferrer"
            >
              <span>
                <span className="eventInfo">
                  {labels[e.kind]} · {clock(e.at, r.zone)}
                </span>
                {e.title}
              </span>
              <ArrowUpRight />
            </a>
          ))}
          {!other.length && (
            <p className="empty">No other activity in this period.</p>
          )}
        </Card>
      </div>
    </div>
  );
}
