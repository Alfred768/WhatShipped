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
  contributions,
  reportSummary,
  type Contributions,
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

function Metrics({
  r,
  open,
  activity,
}: {
  r: Report;
  open: Open;
  activity?: Contributions;
}) {
  const { stats } = r;
  const changesList = changes(r);
  const mainline = {
    title: "Mainline changes",
    value: stats.changes,
    line: stats.merged + " merged + " + stats.direct + " direct",
    view: {
      kind: "sources",
      title: "Mainline changes",
      ids: changesList.map((e) => e.id),
    },
  } as const;
  const merges = changesList
    .filter((e) => e.kind === "merged")
    .map((e) => e.id);
  const cards: {
    title: string;
    value: string | number;
    line: string;
    view: View;
  }[] = activity
    ? [
        {
          title: "Commits on PRs",
          value: activity.commits,
          line: "Unique commits by author",
          view: {
            kind: "events",
            name: "Commits on PRs",
            eventKind: "prCommit",
          },
        },
        {
          title: "PRs contributed to",
          value: activity.prs,
          line: "With commits or reviews",
          view: { kind: "brief" },
        },
        {
          title: "Reviews",
          value: stats.reviews,
          line: "Submitted on GitHub",
          view: { kind: "events", name: "Reviews", eventKind: "review" },
        },
        mainline,
      ]
    : [
        mainline,
        {
          title: "Merged PRs",
          value: stats.merged,
          line: "Merged into " + r.branch,
          view: { kind: "sources", title: "Merged PRs", ids: merges },
        },
        {
          title: "Open PRs",
          value: stats.open,
          line: "Including drafts at cutoff",
          view: { kind: "events", name: "Open PRs" },
        },
        {
          title: "Median time to merge",
          value: duration(stats.seconds),
          line: "From PR creation to merge",
          view: { kind: "sources", title: "Median time to merge", ids: merges },
        },
      ];
  return (
    <div className="metrics">
      {cards.map(({ title, value, line, view }) => (
        <button className="metric" key={title} onClick={() => open(view)}>
          <span>{title}</span>
          <strong>{value}</strong>
          <small>{line}</small>
        </button>
      ))}
    </div>
  );
}

function ContributionsByPR({
  activity,
  open,
}: {
  activity: Contributions;
  open: Open;
}) {
  const total = activity.groups.reduce((n, g) => n + g.entries.length, 0);
  return (
    <Card className="box">
      <div className="panelHeading">
        <h2>Contributions by PR</h2>
        <button className="plainLink" onClick={() => open({ kind: "brief" })}>
          View all <ArrowRight />
        </button>
      </div>
      <div className="prBars">
        {activity.groups.slice(0, 3).map(({ id, pull, label, entries }) => (
          <button
            key={id}
            onClick={() =>
              open({
                kind: "events",
                name: "Contributions to " + refLabel(id),
                pullId: id,
              })
            }
          >
            <span className="between">
              <span>
                {refLabel(id)}
                {pull && (
                  <>
                    {" "}
                    · {pull.state} · opened by @{pull.author}
                  </>
                )}
              </span>
              <b>{label}</b>
            </span>
            <strong>{pull?.title || entries[0].title}</strong>
            <span className="prTrack">
              <span style={{ width: (100 * entries.length) / total + "%" }} />
            </span>
          </button>
        ))}
      </div>
    </Card>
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
  const activity = contributions(r);
  const participationOnly = activity && !stats.changes;
  const technical =
    activity?.groups.flatMap((group) =>
      group.insights.map((insight) => ({ ...insight, id: group.id })),
    ) ?? [];
  const other = r.events.filter((e) => !["direct", "merged"].includes(e.kind));
  const byPR = activity && (
    <ContributionsByPR activity={activity} open={open} />
  );
  return (
    <div className="reportBody">
      <Metrics r={r} open={open} activity={activity} />
      <Card className="box highlights">
        <div className="panelHeading">
          <h2>
            {r.summary && <Sparkles size={17} className="accent" />}
            {technical.length > 0
              ? "AI Technical Summary"
              : r.summary
                ? "AI Summary"
                : "Activity Summary"}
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
        {technical.length > 0 ? (
          <div aria-live="polite">
            {technical.slice(0, 3).map((g) => (
              <p key={g.citations[0].sha}>
                <button
                  className="inlineRef"
                  onClick={() =>
                    open({
                      kind: "events",
                      name: "Contributions to " + refLabel(g.id),
                      pullId: g.id,
                    })
                  }
                >
                  {refLabel(g.id)}
                </button>
                {g.detail}
              </p>
            ))}
            {technical.length > 3 && (
              <p>
                <button
                  className="plainLink"
                  onClick={() => open({ kind: "brief" })}
                >
                  View all {technical.length} summaries <ArrowRight />
                </button>
              </p>
            )}
          </div>
        ) : (
          <p aria-live="polite">{reportSummary(r, activity)}</p>
        )}
        {activity &&
          activity.commits > 0 &&
          r.technicalContributions === undefined && (
            <p role="status">
              This server predates AI commit summaries. Restart WhatShipped to
              load the updated backend.
            </p>
          )}
        <div className="summaryMeta">
          {technical.length > 0 && (
            <button onClick={() => open({ kind: "sync" })}>
              DeepSeek · {activity?.commits} commit{" "}
              {activity?.commits === 1 ? "source" : "sources"} <ChevronRight />
            </button>
          )}
          {stats.imported > 0 && !participationOnly ? (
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
        {participationOnly ? (
          byPR
        ) : (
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
        )}
      </div>
      {!participationOnly && (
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
      )}
      <div className={participationOnly && !stats.open ? "" : "graphs lower"}>
        {(!participationOnly || stats.open > 0) && (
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
        )}
        {activity && !participationOnly ? (
          byPR
        ) : (
          <Card className="box">
            <div className="panelHeading">
              <h2>
                {participationOnly ? "Contribution timeline" : "Other activity"}
              </h2>
              <button
                className="plainLink"
                onClick={() => open({ kind: "events", name: "Activity log" })}
              >
                View all <ArrowRight />
              </button>
            </div>
            {other.slice(0, participationOnly ? 10 : 3).map((e, i) => (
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
        )}
      </div>
    </div>
  );
}
