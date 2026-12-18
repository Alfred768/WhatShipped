import { lazy, Suspense, useState } from "react";
import {
  Activity,
  ArrowRight,
  ArrowUpRight,
  Bug,
  CalendarClock,
  ChevronRight,
  GitCommitHorizontal,
  GitBranch,
  History,
  GitPullRequest,
  Layers,
  ListChecks,
  Plus,
  Share2,
  Sparkles,
  Sun,
  ThumbsDown,
  ThumbsUp,
  Users,
  Wrench,
} from "lucide-react";
import {
  clock,
  contributions,
  commitEvidence,
  count,
  duration,
  labels,
  params,
  refLabel,
  reportSummary,
  audiences,
  type Correction,
  type Citation,
  type Edition,
  type Report,
  type Story,
  type View,
} from "./data";

const Distribution = lazy(() =>
  import("./Activity").then((m) => ({ default: m.Distribution })),
);
type Open = (v: View) => void;
type Props = {
  r: Report;
  open: Open;
  rate?: (rating: boolean | null) => Promise<void>;
  correct?: (
    fingerprint: string,
    reason: Correction,
    note: string,
  ) => Promise<void>;
  full?: boolean;
  close?: () => void;
  selectDay?: (day: string) => void;
  showPlan?: () => void;
};

function Timeline({
  r,
  d,
  selectDay,
  open,
}: {
  r: Report;
  d: Edition;
  selectDay?: Props["selectDay"];
  open: Open;
}) {
  const daily = d.bins.length === 24;
  const max = Math.max(...d.bins, 1);
  const [hover, setHover] = useState<number | null>(null);
  const index = hover ?? d.peak;
  return (
    <section className="box rdChart">
      <div className="rdRow">
        <h3>Activity · {daily ? "24h" : "7 days"}</h3>
        <span className="rdPeak">
          {index === null
            ? "No events"
            : (hover === null ? "Peak · " : "") +
              d.labels[index] +
              " · " +
              count(d.bins[index], "event")}
        </span>
      </div>
      <div
        className={"rdBars " + (daily ? "rdHours" : "rdWeek")}
        onMouseLeave={() => setHover(null)}
      >
        {d.bins.map((n, i) => {
          const name = d.labels[i] + " · " + count(n, "event");
          const drill = !daily && selectDay;
          const future = !daily && r.series[i].future;
          return (
            <button
              key={i}
              className={i === d.peak ? "rdHot" : ""}
              disabled={future}
              aria-label={
                (drill ? "Open daily report for " : "View activity at ") + name
              }
              onMouseEnter={() => setHover(i)}
              onFocus={() => setHover(i)}
              onBlur={() => setHover(null)}
              onClick={() =>
                drill
                  ? drill(r.series[i].day)
                  : open({
                      kind: "events",
                      bin: i,
                      name: d.labels[i] + " activity",
                    })
              }
            >
              <i
                style={{ height: Math.max(2, (n / max) * 100) + "%" }}
                data-empty={!n}
              >
                <b>{n > 0 ? n : ""}</b>
              </i>
              {!daily && <span>{d.labels[i]}</span>}
            </button>
          );
        })}
      </div>
      {daily && (
        <div className="rdTicks">
          {["00:00", "06:00", "12:00", "18:00", "23:59"].map((t) => (
            <span key={t}>{t}</span>
          ))}
        </div>
      )}
      <div className="rdHint">
        {!daily && selectDay
          ? "Select a day for its report"
          : "Select a bar to see events"}{" "}
        · {r.zone}
      </div>
    </section>
  );
}

function Sources({ links }: { links?: Citation[] }) {
  const [expanded, expand] = useState(false);
  if (!links?.length) return null;
  const unique = links.filter(
    (link, i) => links.findIndex((row) => row.url === link.url) === i,
  );
  return (
    <div className="rdLinks" aria-label="Supporting evidence">
      {(expanded ? unique : unique.slice(0, 2)).map(({ ref, label, url }) => (
        <a key={ref + url} href={url} target="_blank" rel="noreferrer">
          {label} <ArrowUpRight size={12} />
        </a>
      ))}
      {unique.length > 2 && (
        <button
          className="plainLink"
          aria-expanded={expanded}
          onClick={() => expand(!expanded)}
        >
          {expanded ? "Show fewer" : "+" + count(unique.length - 2, "source")}
        </button>
      )}
    </div>
  );
}

const reasons = {
  attribution: "Wrong contributor",
  period: "Wrong reporting period",
  unsupported: "Not supported by the source",
};
function CorrectionForm({
  item,
  correct,
}: {
  item: Story;
  correct?: Props["correct"];
}) {
  const [reason, setReason] = useState<Correction>("attribution");
  const [note, setNote] = useState("");
  if (!item.fingerprint) return null;
  if (item.dispute && item.dispute !== "undo")
    return (
      <p className="rdHeld">
        {reasons[item.dispute]} · Excluded from the summary.{" "}
        {correct && (
          <button
            className="plainLink"
            onClick={() => correct(item.fingerprint!, "undo", "")}
          >
            Undo
          </button>
        )}
      </p>
    );
  if (!correct) return null;
  return (
    <details className="rdCorrect">
      <summary>Flag this finding</summary>
      <form
        onSubmit={(e) => {
          e.preventDefault();
          correct(item.fingerprint!, reason, note);
        }}
      >
        <select
          aria-label="Reason"
          value={reason}
          onChange={(e) => setReason(e.target.value as Correction)}
        >
          {Object.entries(reasons).map(([id, name]) => (
            <option value={id} key={id}>
              {name}
            </option>
          ))}
        </select>
        <input
          aria-label="Private correction note"
          value={note}
          onChange={(e) => setNote(e.target.value)}
          maxLength={280}
          placeholder="Private note (optional)"
        />
        <button className="action">Exclude &amp; rebuild</button>
        <small>
          Keeps GitHub records and counts. A new version excludes this finding
          from the summary. Notes stay local.
        </small>
      </form>
    </details>
  );
}

function StoryRow({
  r,
  item,
  open,
  correct,
}: {
  r: Report;
  item: Story;
  open: Open;
  correct?: Props["correct"];
}) {
  const evidence = r.events.filter(
    (e) => item.ids.includes(e.id) && commitEvidence(e),
  );
  const commitAuthors = item.commitAuthors ?? [
    ...new Set(
      evidence.map((e) => e.author).filter((a) => a && a !== "[unlinked]"),
    ),
  ];
  const insights = (r.technicalContributions ?? []).filter(
    (g) =>
      item.ids.includes(g.id) &&
      g.shas.every((sha) =>
        evidence.some((e) => e.sha === sha && e.id === g.id),
      ),
  );
  return (
    <li>
      <div className="rdCopy">
        <h4>{item.title}</h4>
        {item.detail && item.detail !== item.title && <p>{item.detail}</p>}
        <Sources links={item.citations} />
        {!!item.checks?.length && (
          <div className="rdLinks">
            {item.checks.map((c) => (
              <a
                key={c.url}
                href={c.url}
                target="_blank"
                rel="noreferrer"
                title={clock(c.at, r.zone)}
              >
                {c.label} <ArrowUpRight size={12} />
              </a>
            ))}
          </div>
        )}
        <div className="rdFacts">
          {commitAuthors.length > 0 && <span>Commits by</span>}
          {commitAuthors.map((login) => (
            <a
              key={login}
              href={"https://github.com/" + login}
              target="_blank"
              rel="noreferrer"
            >
              @{login}
            </a>
          ))}
          {item.sources
            .filter((ref) => !ref.id.startsWith("b"))
            .map((ref) => {
              const pull =
                ref.state === "review only"
                  ? undefined
                  : r.prs.find((p) => p.id === ref.id);
              const openedBy = ref.openedBy ?? pull?.author;
              const caption = (
                <>
                  {ref.label} · {ref.state}
                  {openedBy && <span> · opened by @{openedBy}</span>}
                  {ref.elapsed && (
                    <span title="Time from opening to merge">
                      {" "}
                      · {ref.elapsed} to merge
                    </span>
                  )}
                </>
              );
              return pull ? (
                <button
                  key={ref.id}
                  onClick={() => open({ kind: "pr", id: ref.id })}
                >
                  {caption}
                </button>
              ) : (
                <a target="_blank" rel="noreferrer" key={ref.id} href={ref.url}>
                  {caption} ↗
                </a>
              );
            })}
          {item.milestones.map((id) => (
            <button
              key={id}
              className="rdGoal"
              onClick={() => open({ kind: "goal", id })}
            >
              <ListChecks size={14} />
              {r.milestones.find((m) => m.id === id)?.name}
            </button>
          ))}
        </div>
        <CorrectionForm item={item} correct={correct} />
        {evidence.length > 0 && (
          <details className="rdCites">
            <summary>{count(evidence.length, "commit")} in this period</summary>
            {insights.map((g) => (
              <p key={g.shas.join()}>
                <strong>DeepSeek</strong> · {g.detail}{" "}
                {g.shas.map((sha) => (
                  <a
                    key={sha}
                    target="_blank"
                    rel="noreferrer"
                    href={evidence.find((e) => e.sha === sha)?.url}
                  >
                    {sha.slice(0, 8)}{" "}
                  </a>
                ))}
              </p>
            ))}
            {evidence.map((e) => (
              <a
                className="rdEvidence"
                key={e.sha || e.id}
                href={e.url}
                target="_blank"
                rel="noreferrer"
              >
                <code>{e.sha?.slice(0, 8) ?? refLabel(e.id)}</code>
                <span>
                  {e.title} · {e.author} · {clock(e.at, r.zone)}
                </span>
                <ArrowUpRight size={14} />
              </a>
            ))}
          </details>
        )}
      </div>
    </li>
  );
}

function Rating({ d, rate }: { d: Edition; rate: NonNullable<Props["rate"]> }) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(false);
  async function choose(value: boolean) {
    setBusy(true);
    setError(false);
    try {
      await rate(d.feedback === value ? null : value);
    } catch {
      setError(true);
    } finally {
      setBusy(false);
    }
  }
  return (
    <div className="rdFeedback">
      <strong>Was this report useful?</strong>
      {([true, false] as const).map((v) => (
        <button
          key={String(v)}
          className="outlineBtn"
          disabled={busy}
          aria-pressed={d.feedback === v}
          onClick={() => choose(v)}
        >
          {v ? <ThumbsUp size={15} /> : <ThumbsDown size={15} />}
          {v ? "Yes" : "No"}
        </button>
      ))}
      <span role="status">
        {error
          ? "Could not save. Try again."
          : busy
            ? "Saving…"
            : d.feedback === null
              ? ""
              : "Saved privately · click again to undo"}
      </span>
    </div>
  );
}

const icons: Record<string, typeof Plus> = {
  built: Plus,
  fixed: Bug,
  progress: GitPullRequest,
  maintenance: Wrench,
  participation: GitCommitHorizontal,
};
function Stories({
  r,
  d,
  open,
  correct,
}: {
  r: Report;
  d: Edition;
  open: Open;
  correct?: Props["correct"];
}) {
  const [category, setCategory] = useState("");
  const active = d.distribution.some((row) => row.name === category)
    ? category
    : "";
  const items = d.items.filter((i) => !active || i.category === active);
  const activity = contributions(r);
  return (
    <>
      <section className="box rdChart rdMix">
        <div className="rdRow">
          <h3>Work distribution</h3>
          <span>{d.ai ? "DeepSeek" : "Source categories"}</span>
        </div>
        <Suspense fallback={<div className="bars" />}>
          <Distribution
            r={d}
            pick={(name) => setCategory((old) => (old === name ? "" : name))}
          />
        </Suspense>
        <div className="rdHint">
          {active ? (
            <button onClick={() => setCategory("")}>
              Showing {active} · Clear filter ×
            </button>
          ) : (
            "Grouped outcomes, PRs and branch work"
          )}
        </div>
      </section>
      <div className="rdStories">
        {Object.entries(d.headings).map(([section, heading]) => {
          const rows = items.filter((item) => item.section === section);
          if (!rows.length) return null;
          const Icon = icons[section] || Layers;
          return (
            <section className="box rdGroup" key={section}>
              <div className="rdRow">
                <h3>
                  <span className={"rdIcon " + section}>
                    <Icon size={16} />
                  </span>
                  {heading}
                  <small>{rows.length}</small>
                </h3>
                <span>
                  {section === "progress"
                    ? "Branch work and open PRs"
                    : section === "participation"
                      ? "Participation only"
                      : "On " + r.branch}
                </span>
              </div>
              <ol>
                {rows.map((item) => (
                  <StoryRow key={item.number} {...{ r, item, open, correct }} />
                ))}
              </ol>
            </section>
          );
        })}
        {(!d.items.length || r.stats.reviews > 0) && (
          <section className="box rdGroup">
            <div className="rdRow">
              <h3>{r.stats.reviews ? "Reviews" : "Activity log"}</h3>
              <button
                onClick={() => open({ kind: "events", name: "Activity log" })}
              >
                All events <ChevronRight size={14} />
              </button>
            </div>
            {r.events
              .filter((e) => !d.items.length || e.kind === "review")
              .map((e, i) => (
                <a
                  className="rdEvidence"
                  key={i}
                  target="_blank"
                  rel="noreferrer"
                  href={e.url}
                >
                  {labels[e.kind]} · {e.title} · {e.author} ·{" "}
                  {clock(e.at, r.zone)} <ArrowUpRight size={14} />
                </a>
              ))}
            {!r.events.length && (
              <p>
                No events in this selection. Try a different date or
                contributor.
              </p>
            )}
          </section>
        )}
        <details className="box rdTrace">
          <summary>
            GitHub records · {r.stats.merged} merged · {r.stats.open} open ·{" "}
            {r.stats.reviews} reviews
          </summary>
          <div className="rdFacts">
            <button
              onClick={() => open({ kind: "events", name: "Activity log" })}
            >
              All {d.events} events
            </button>
            <button
              onClick={() =>
                open({
                  kind: "events",
                  name: "Merged PRs",
                  eventKind: "merged",
                })
              }
            >
              Median time to merge · {duration(r.stats.seconds)}
            </button>
            <button onClick={() => open({ kind: "events", name: "Open PRs" })}>
              Open PRs · {r.stats.open}
            </button>
            <button onClick={() => open({ kind: "imports" })}>
              Imported records · {r.stats.imported}
            </button>
          </div>
          {activity?.groups.map((g) => (
            <button
              className="rdEvidence"
              key={g.id}
              onClick={() =>
                open({
                  kind: "events",
                  name: "Contributions to " + refLabel(g.id),
                  pullId: g.id,
                })
              }
            >
              {refLabel(g.id)} · {g.label} ·{" "}
              {g.pull?.title || g.entries[0].title}
              <ChevronRight size={14} />
            </button>
          ))}
        </details>
      </div>
    </>
  );
}

export function ReportPage({
  r,
  open,
  selectDay,
  showPlan,
  rate,
  correct,
  full,
  close,
}: Props) {
  const d = r.edition;
  if (!d)
    return (
      <div className="box rdGroup">
        <h3>Update the WhatShipped server to view the new report</h3>
        <p>{reportSummary(r)}</p>
        <button
          className="plainLink"
          onClick={() => open({ kind: "events", name: "Activity log" })}
        >
          View GitHub activity
        </button>
      </div>
    );
  const daily = r.period.startsWith("daily");
  const who = r.contributor || (r.scope === "mine" ? r.viewer : null);
  const name = r.repo.split("/").at(-1);
  const peak = d.peak === null ? "—" : d.labels[d.peak];
  const metrics = [
    {
      label: daily ? "Peak hour" : "Peak day",
      value: peak,
      Icon: CalendarClock,
    },
    { label: "Focus", value: d.focus || "—", Icon: Sun },
    { label: "Events", value: d.events, Icon: Activity },
    { label: "Contributors", value: d.people.length, Icon: Users },
  ];
  return (
    <article className="reportDoc" key={params(r)} aria-label="Report contents">
      <section className="box rdOverview">
        <div className="rdRow">
          <a
            href={"https://github.com/" + r.repo}
            target="_blank"
            rel="noreferrer"
          >
            {r.repo}
            <ArrowUpRight size={13} />
          </a>
          {full && r.branchWork && (
            <button
              className="plainLink"
              onClick={() => open({ kind: "versions" })}
            >
              <History size={15} />
              Version history
            </button>
          )}
          {!full && (
            <div className="actions">
              <button
                className="outlineBtn"
                onClick={() => open({ kind: "share" })}
              >
                <Share2 />
                Share
              </button>
              <button
                className="action"
                onClick={() => open({ kind: "brief" })}
              >
                View Report
              </button>
            </div>
          )}
        </div>
        <h2>
          {who ? "@" + who : name} {daily ? "Daily" : "Weekly"} Update
        </h2>
        <div className="rdByline">
          {r.span} · {who ? r.repo : "All contributors"}
          {r.audience && " · " + audiences[r.audience]}
        </div>
        <p aria-live="polite" className="rdLead">
          {d.overview}
        </p>
        <Sources links={d.overviewCitations} />
        {!!d.agent?.excluded && (
          <div className="rdHeld">
            {count(d.agent.excluded, "flagged finding")} excluded from the
            summary. Activity totals are unchanged.
          </div>
        )}
        <div className="rdMeta">
          <button onClick={() => open({ kind: "sync" })}>
            {(d.ai || r.needsBrief) && <Sparkles size={14} />}
            {r.needsBrief
              ? "Writing the summary…"
              : d.ai
                ? d.agent
                  ? "DeepSeek · " + count(d.agent.trace.length, "tool call")
                  : "DeepSeek summary"
                : "Activity summary"}
            <ChevronRight size={13} />
          </button>
          <button
            onClick={() => open({ kind: "events", name: "Activity log" })}
          >
            {(r.activitySummary &&
            !r.branchWork?.some((b) => !b.pr) &&
            r.stats.direct === 0
              ? r.activitySummary
              : "") ||
              count(d.commits, "commit") +
                " · " +
                count(d.prs, "PR") +
                " with activity"}
            <ChevronRight size={13} />
          </button>
          <span>
            {who
              ? "Authored PRs · " + r.stats.merged + " merged"
              : count(r.stats.merged, "merged PR")}{" "}
            · {r.stats.created} opened · {r.stats.open} open at cutoff
          </span>
        </div>
        <dl>
          {metrics.map(({ Icon, label, value }) => (
            <div key={label}>
              {label === "Events" ? (
                <dt>
                  <button
                    className="wsLog"
                    onClick={() =>
                      open({ kind: "events", name: "Activity log" })
                    }
                    aria-label={"Activity log · " + d.events + " events"}
                  >
                    <Icon size={15} /> Events <ChevronRight size={12} />
                  </button>
                </dt>
              ) : (
                <dt>
                  <Icon size={15} />
                  {label}
                </dt>
              )}
              <dd>{value}</dd>
            </div>
          ))}
        </dl>
      </section>
      {!r.branchWork && (
        <p className="warn" role="alert">
          This server is running an older version. Open the current WhatShipped
          server for branch commits, history and sharing.
        </p>
      )}
      {r.sync.branchGaps?.length ? (
        <div className="warn" role="alert">
          Incomplete branch coverage · {r.sync.branchGaps.join(", ")}
        </div>
      ) : null}
      {r.sync.branchCoverage === false && (
        <p className="warn">
          This snapshot predates branch collection. Only PR and mainline records
          are available.
        </p>
      )}
      {!!r.branchWork?.length && (
        <section className="box wsWork">
          <div className="rdRow">
            <h3>
              <GitBranch size={16} /> Active branches
            </h3>
            <span>
              {count(
                r.branchWork.reduce((n, b) => n + b.shas.length, 0),
                "commit",
              )}{" "}
              in progress · excluded from merge totals
            </span>
          </div>
          <div className="wsBranches">
            {r.branchWork.map((b) => (
              <button
                key={JSON.stringify([b.branches, b.pr])}
                onClick={() =>
                  open(
                    b.shas.length
                      ? {
                          kind: "events",
                          name: b.branches.join(", "),
                          shas: b.shas,
                        }
                      : { kind: "pr", id: b.pr! },
                  )
                }
              >
                <span className={"wsStage " + (b.pr ? "" : "unopened")}>
                  {b.pr ? refLabel(b.pr) + " · " : ""}
                  {b.state}
                </span>
                <span>{b.branches.join(" · ")}</span>
                <strong>{count(b.shas.length, "commit")}</strong>
                <ChevronRight size={14} />
              </button>
            ))}
          </div>
        </section>
      )}
      <div className="rdGrid">
        <Timeline {...{ r, d, open, selectDay }} />
        <Stories {...{ r, d, open, correct }} />
      </div>
      <section className="box rdEnd">
        <div className="rdRow">
          <h3>Summary</h3>
          {showPlan && (
            <button onClick={showPlan}>
              Planned vs shipped <ArrowRight size={15} />
            </button>
          )}
        </div>
        <p>{d.closing}</p>
        <Sources links={d.closingCitations} />
        {r.goal.objective && (
          <a
            className="rdObjective"
            href={r.goal.source}
            target="_blank"
            rel="noreferrer"
          >
            <strong>
              {r.goal.file === "GitHub" ? "Repository" : "Project goal"}
            </strong>{" "}
            · {r.goal.objective} ↗
          </a>
        )}
        <div className="rdPeople">
          <strong>Contributors</strong>
          {d.people.map((person) => (
            <a
              key={person}
              href={"https://github.com/" + person}
              target="_blank"
              rel="noreferrer"
            >
              <i>{person.slice(0, 2).toUpperCase()}</i>@{person}
            </a>
          ))}
          {!d.people.length && "No linked contributors"}
        </div>
        {rate && <Rating {...{ d, rate }} />}
      </section>
      {full && (
        <div className="dialogFoot">
          <button className="outlineBtn" onClick={close}>
            Close Report
          </button>
          <button className="action" onClick={() => open({ kind: "share" })}>
            <Share2 /> Share Report
          </button>
        </div>
      )}
    </article>
  );
}
