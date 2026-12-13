import { useEffect, useState, type ReactNode } from "react";
import {
  ArrowUpRight,
  ChevronLeft,
  Sparkles,
  Share2,
  Check,
  Copy,
  Download,
  Plus,
  GitBranch,
  ChevronRight,
} from "lucide-react";
import {
  Dialog,
  DialogContent,
  DialogTitle,
  DialogDescription,
} from "./components/ui/dialog";
import { Button } from "./components/ui/button";
import {
  api,
  params,
  identityHeaders,
  clock,
  labels,
  changes,
  contributions,
  reportSummary,
  exportText,
  count,
  refLabel,
  duration,
  type View,
  type Status,
  type Report,
} from "./data";
import { LocalMilestone, RemoveMilestone } from "./LocalMilestone";
import { LinkDecision, PullRow, targetName, type Vote } from "./Plan";

type Props = {
  view: View;
  open: (v?: View) => void;
  r: Report;
  status: Status;
  vote?: Vote;
  tell: (text: string) => void;
  restore: (v?: number) => void;
  match: (n: number, target: string) => void;
  selectRepo: (name: string, connected?: boolean) => void;
  back?: () => void;
  planChanged: (message: string) => void;
  showReport: (daily: boolean, brief: boolean) => void;
};
function Link({ href, children }: { href: string; children: ReactNode }) {
  return (
    <a href={href} className="link" rel="noreferrer" target="_blank">
      {children}
      <ArrowUpRight size={14} />
    </a>
  );
}
function Repositories({ selectRepo, open, r }: Props) {
  const [owned, setOwned] = useState<string[]>();
  useEffect(() => {
    let active = true;
    api<string[]>("github/repositories")
      .then((names) => {
        if (active) setOwned(names);
      })
      .catch(() => {
        if (active) setOwned([]);
      });
    return () => {
      active = false;
    };
  }, []);
  const [name, set] = useState(""),
    [busy, wait] = useState(false),
    [error, fail] = useState("");
  return (
    <form
      onSubmit={async (e) => {
        e.preventDefault();
        wait(true);
        fail("");
        try {
          selectRepo(
            (await api<{ repo: string }>("repositories", { name })).repo,
            true,
          );
        } catch (err) {
          fail(String(err));
        } finally {
          wait(false);
        }
      }}
    >
      <label>
        Public repositories owned by @{r.viewer}
        <select
          className="ownedRepo"
          aria-label="Your public repositories"
          disabled={!owned?.length}
          value={owned?.includes(name) ? name : ""}
          onChange={(event) => set(event.target.value)}
        >
          <option value="">
            {!owned
              ? "Loading from GitHub…"
              : owned.length
                ? "Choose a repository"
                : "No repositories listed. Enter a URL below."}
          </option>
          {owned?.map((repo) => (
            <option key={repo} value={repo}>
              {repo}
            </option>
          ))}
        </select>
      </label>
      <label>
        Repository URL or owner/name
        <input
          aria-label="Repository URL or owner/name"
          value={name}
          required
          maxLength={160}
          placeholder="owner/repository"
          onChange={(e) => set(e.target.value)}
        />
      </label>
      <p>
        Your GitHub identity stays the same when you add a public project.
        Import the current week and four previous weeks. Selected public PR,
        issue and commit metadata goes to DeepSeek for summaries. No source
        files or write access required.
      </p>
      {error && <p role="alert">{error}</p>}
      <div className="dialogFoot">
        <button type="button" className="outlineBtn" onClick={() => open()}>
          Cancel
        </button>
        <Button className="action" disabled={!name.trim() || busy}>
          <Plus size={15} />
          {busy ? "Checking GitHub…" : "Add repository"}
        </Button>
      </div>
    </form>
  );
}
function Connected({ r, open, showReport }: Props) {
  const [daily, choose] = useState(false);
  return (
    <>
      <section className="connected">
        <h3>
          <Sparkles size={16} className="accent" />
          See your first report
        </h3>
        <p>
          Imported {r.sync.totalPrs} PRs and {r.sync.commits} commits from
          GitHub.
        </p>
        <div className="dialogFoot">
          <div className="toggle">
            <button aria-pressed={!daily} onClick={() => choose(false)}>
              Weekly
            </button>
            <button aria-pressed={daily} onClick={() => choose(true)}>
              Daily
            </button>
          </div>
          <button className="action" onClick={() => showReport(daily, true)}>
            View Report
          </button>
        </div>
      </section>
      <div className="dialogFoot">
        <button className="outlineBtn" onClick={() => open()}>
          Maybe Later
        </button>
        <button className="action" onClick={() => showReport(daily, false)}>
          Open Dashboard
        </button>
      </div>
    </>
  );
}
function Brief({ r, open }: Props) {
  const activity = contributions(r);
  return (
    <>
      <section className="briefText" tabIndex={0} aria-label="Report contents">
        <h3>Summary</h3>
        <p>
          {activity && !r.stats.changes && r.technicalContributions?.length
            ? activity.summary
            : reportSummary(r, activity)}
        </p>
        {activity && (
          <>
            <h3>Contributions by PR</h3>
            {r.summary && r.stats.changes > 0 && <p>{activity.summary}</p>}
            {activity.groups.map(({ id, pull, label, entries, insights }) => (
              <div key={id}>
                <h4>
                  {pull ? (
                    <button
                      className="inlineRef"
                      onClick={() => open({ kind: "pr", id })}
                    >
                      {refLabel(id)}
                    </button>
                  ) : (
                    refLabel(id) + " "
                  )}
                  {pull?.title} · {label}
                </h4>
                {pull && (
                  <small>
                    {pull.state} · opened by @{pull.author}
                  </small>
                )}
                {insights.map(({ detail, citations }, i) => (
                  <p key={i} className="commitInsight">
                    <strong>AI · </strong>
                    {detail}{" "}
                    {citations.map(({ sha, url }) => (
                      <a
                        className="inlineRef"
                        key={sha}
                        href={url}
                        target="_blank"
                        rel="noreferrer"
                      >
                        {sha.slice(0, 8)}
                      </a>
                    ))}
                  </p>
                ))}
                <ul>
                  {entries.map((e, i) => (
                    <li key={i}>
                      <Link href={e.url}>
                        {e.title.replace(refLabel(id) + " · ", "")}
                      </Link>
                      <small>
                        {labels[e.kind]} · {clock(e.at, r.zone)} ET
                      </small>
                    </li>
                  ))}
                </ul>
              </div>
            ))}
          </>
        )}
        {r.outcomes.length > 0 && (
          <>
            <h3>Shipped to {r.branch}</h3>
            <ul>
              {r.outcomes.map((g) => (
                <li key={g.ids.join()}>
                  <strong>{g.title}</strong>{" "}
                  {g.parts.map((part) => (
                    <span key={part.ids.join()}>
                      {part.ids.map((id) => (
                        <button
                          key={id}
                          className="inlineRef"
                          onClick={() =>
                            open(
                              id.startsWith("p")
                                ? { kind: "pr", id }
                                : {
                                    kind: "sources",
                                    title: part.title,
                                    ids: [id],
                                  },
                            )
                          }
                        >
                          {refLabel(id)}
                        </button>
                      ))}
                      {part.detail ||
                        (g.parts.length > 1 ? part.title : "")}{" "}
                    </span>
                  ))}
                </li>
              ))}
            </ul>
          </>
        )}
        {r.openIds.length > 0 && (
          <>
            <h3>Still open</h3>
            <ul>
              {r.prs
                .filter((p) => r.openIds.includes(p.id))
                .map((p) => (
                  <li key={p.id}>
                    <button
                      className="inlineRef"
                      onClick={() => open({ kind: "pr", id: p.id })}
                    >
                      #{p.number}
                    </button>
                    {p.title} · {p.state}
                  </li>
                ))}
            </ul>
          </>
        )}
        {!activity &&
          r.events.some((e) =>
            ["branch", "prCommit", "review"].includes(e.kind),
          ) && (
            <>
              <h3>Commits and reviews</h3>
              <ul>
                {r.events
                  .filter((e) =>
                    ["branch", "prCommit", "review"].includes(e.kind),
                  )
                  .map((e, i) => (
                    <li key={i}>
                      {labels[e.kind]} · <Link href={e.url}>{e.title}</Link> ·{" "}
                      {e.author}
                    </li>
                  ))}
              </ul>
            </>
          )}
      </section>
      {activity ? (
        <button
          className="briefNote"
          onClick={() => open({ kind: "events", name: "Activity log" })}
        >
          Open activity log · {count(r.stats.changes, "mainline change")}{" "}
          credited to @{r.contributor || r.viewer}
        </button>
      ) : (
        <button className="briefNote" onClick={() => open({ kind: "imports" })}>
          Based on {r.stats.imported} imported records · {r.stats.merged} merged
          PRs · {r.stats.direct} direct commits
        </button>
      )}
      <div className="dialogFoot">
        <button className="outlineBtn" onClick={() => open()}>
          Close Report
        </button>
        <button className="action" onClick={() => open({ kind: "share" })}>
          <Share2 />
          Share Report
        </button>
      </div>
    </>
  );
}
function Share({ r, tell }: Props) {
  const [md, set] = useState("");
  const url = "/api/export?" + params(r);
  useEffect(() => {
    const controller = new AbortController();
    set("");
    if (r.needsBrief) return;
    fetch(url, { headers: identityHeaders(), signal: controller.signal })
      .then((res) => (res.ok ? res.text() : Promise.reject()))
      .then((text) => {
        if (!controller.signal.aborted) set(exportText(r, text));
      })
      .catch(() => {
        if (!controller.signal.aborted) tell("Could not export the report.");
      });
    return () => controller.abort();
  }, [url, r.needsBrief]);
  return (
    <>
      <div className="buttons">
        <Button
          className="action"
          disabled={!md}
          onClick={async () => {
            try {
              await navigator.clipboard.writeText(md);
              tell("Report copied");
            } catch {
              tell("Use the download button to save Markdown.");
            }
          }}
        >
          <Copy />
          {r.needsBrief ? "Preparing report…" : "Copy report"}
        </Button>
        <a
          className="outlineBtn"
          href={
            md
              ? "data:text/markdown;charset=utf-8," + encodeURIComponent(md)
              : undefined
          }
          aria-disabled={!md}
          download={
            [r.repo.split("/")[1], r.contributor, r.period]
              .filter(Boolean)
              .join("-") + ".md"
          }
        >
          <Download size={16} />
          Download .md
        </a>
      </div>
      <textarea aria-label="Markdown preview" readOnly value={md} />
    </>
  );
}
export function Panel(props: Props) {
  const { r, status, open, view, vote, restore } = props;
  const pull = (id: string) => r.prs.find((p) => p.id === id);
  function sources(ids: string[]) {
    return ids.map((id) => {
      const p = pull(id);
      if (p) return <PullRow key={id} p={p} open={open} />;
      const c = changes(r).find((e) => e.id === id);
      return c ? (
        <div className="stackRow" key={id}>
          <Link href={c.url}>{c.title}</Link>
          <small>
            {refLabel(id)} · {c.author} · {clock(c.at, r.zone)}
          </small>
        </div>
      ) : null;
    });
  }
  const titles = {
    imports: "Imported records",
    repos: "Add Integration",
    brief: r.period.startsWith("daily") ? "Daily Report" : "Weekly Report",
    connected: "Repository Connected!",
    sync: "Data & model activity",
    history: "Report history",
    share: "Share report",
    guide: "Reading your report",
    addMilestone: "Add a local milestone",
    pr: "Pull request",
    task: "Planned work",
    goal: "Milestone",
    events: "Activity",
    sources: "Sources",
  };
  const title =
    view.kind === "events"
      ? view.name
      : view.kind === "sources"
        ? view.title
        : titles[view.kind];
  const p = view.kind === "pr" ? pull(view.id) : null;
  const selectedEvents =
    view.kind === "events"
      ? r.events.filter(
          (e) =>
            (!view.eventKind || e.kind === view.eventKind) &&
            (!view.pullId ||
              (e.id === view.pullId &&
                ["prCommit", "review"].includes(e.kind))),
        )
      : [];
  const t =
    view.kind === "task" ? r.issues.find((i) => i.number === view.n) : null;
  const m =
    view.kind === "goal" ? r.milestones.find((i) => i.id === view.id) : null;
  const github = "https://github.com/" + r.repo;
  return (
    <Dialog
      open
      onOpenChange={(v) => {
        if (!v) open();
      }}
    >
      <DialogContent className={"drawer " + view.kind + "Dialog"}>
        {props.back && (
          <button className="back" onClick={props.back}>
            <ChevronLeft size={14} />
            Back
          </button>
        )}
        <DialogTitle className="drawerTitle">{title}</DialogTitle>
        <DialogDescription className="drawerDesc">
          {view.kind === "repos" ? (
            "Connect a public GitHub repository to WhatShipped."
          ) : view.kind === "connected" ? (
            <>
              <strong>{r.repo}</strong> is now connected and tracking activity.
            </>
          ) : (
            <>
              {r.repo} · {r.span}
              {r.contributor
                ? " · @" + r.contributor
                : r.scope === "mine"
                  ? " · @" + r.viewer
                  : ""}
            </>
          )}
        </DialogDescription>
        <div className="drawerBody">
          {view.kind === "addMilestone" && (
            <LocalMilestone
              r={r}
              done={props.planChanged}
              cancel={() => open()}
            />
          )}
          {view.kind === "connected" && <Connected {...props} />}
          {view.kind === "brief" && <Brief {...props} />}
          {view.kind === "repos" && <Repositories {...props} />}
          {view.kind === "share" && <Share {...props} />}
          {view.kind === "sources" &&
            (view.ids.length ? (
              sources(view.ids)
            ) : (
              <p>No changes in this period.</p>
            ))}
          {view.kind === "imports" && (
            <>
              <h3>
                {r.stats.created} PRs opened + {r.stats.commits} first-parent
                commits
              </h3>
              <p>
                These {r.stats.imported} records count PRs and Git commits
                separately. The activity chart also tracks reviews, branch work
                and status changes.
              </p>
              <div className="info">
                <b>{r.stats.changes} mainline changes</b>
                <p>
                  {r.stats.merged} PRs merged into {r.branch} + {r.stats.direct}{" "}
                  direct commits. Each merged PR counts once, even when its
                  commits also appear below.
                </p>
              </div>
              <h4>Pull requests opened</h4>
              {sources(
                r.events.filter((e) => e.kind === "opened").map((e) => e.id),
              )}
              <h4>Commits on {r.branch}</h4>
              {r.importedCommits.map((c) => (
                <div className="stackRow" key={c.sha}>
                  <small>
                    {c.direct ? "Direct" : "PR-associated"} ·{" "}
                    {clock(c.at, r.zone)} · {c.author}
                  </small>
                  <Link href={c.url}>
                    {c.sha.slice(0, 8)} · {c.title}
                  </Link>
                </div>
              ))}
              <button
                className="footLink"
                onClick={() => open({ kind: "events", name: "Activity log" })}
              >
                Full activity log <ChevronRight size={14} />
              </button>
            </>
          )}
          {view.kind === "events" && (
            <>
              {view.pullId && pull(view.pullId) && sources([view.pullId])}
              {view.name === "Open PRs"
                ? sources(r.openIds)
                : selectedEvents.map((e, i) => (
                    <div className="stackRow" key={i}>
                      <small>
                        {labels[e.kind]} · {clock(e.at, r.zone)} · {e.author}
                      </small>
                      <Link href={e.url}>{e.title}</Link>
                    </div>
                  ))}
              {!(view.name === "Open PRs" ? r.openIds : selectedEvents)
                .length && <p>No records in this period.</p>}
            </>
          )}
          {p && (
            <>
              <Link href={p.url}>
                PR #{p.number} · {p.author}
              </Link>
              <h3>{p.title}</h3>
              <p>
                {p.branch} → {p.base}
              </p>
              <div className="info">
                <b>
                  {p.state === "merged"
                    ? "Merged to " + p.base
                    : p.state.toUpperCase()}
                </b>
                <p>
                  Opened {clock(p.created, r.zone)}
                  {p.merged
                    ? " · Merged " +
                      clock(p.merged, r.zone) +
                      " · " +
                      duration(
                        (Date.parse(p.merged) - Date.parse(p.created)) / 1000,
                      )
                    : ""}
                </p>
                <Link href={p.url + "/files"}>View changed files</Link>
                {p.result && (
                  <Link href={github + "/commit/" + p.result}>
                    Merge revision · {p.result.slice(0, 8)}
                  </Link>
                )}
              </div>
              {p.tags?.work && (
                <p>
                  Work item {p.tags.work} · {p.tags.capability}
                </p>
              )}
              <h4>Issue & milestone links</h4>
              {!p.links.length && <p>No task or milestone matched.</p>}
              {p.links.map((l) => (
                <div className="stackRow" key={l.key}>
                  <strong>
                    {l.target} · {targetName(r, l.target)}
                  </strong>
                  <p>{l.reason}</p>
                  {l.target.startsWith("local:") ? (
                    <button
                      className="plainLink"
                      onClick={() => open({ kind: "goal", id: l.target })}
                    >
                      View local milestone
                    </button>
                  ) : (
                    <Link
                      href={
                        l.target.startsWith("#")
                          ? github + "/issues/" + l.target.slice(1)
                          : r.milestones.find((m) => m.id === l.target)
                              ?.source || github
                      }
                    >
                      Open source
                    </Link>
                  )}
                  <LinkDecision l={l} vote={vote} />
                </div>
              ))}
              {vote &&
                [
                  ...r.milestones.map((m) => m.id),
                  ...r.issues.map((i) => "#" + i.number),
                ].some((id) => !p.links.some((l) => l.target === id)) && (
                  <form
                    className="matchForm"
                    key={r.version}
                    onSubmit={(e) => {
                      e.preventDefault();
                      const target = String(
                        new FormData(e.currentTarget).get("target") || "",
                      );
                      if (target) props.match(p.number, target);
                    }}
                  >
                    <select
                      aria-label="Link PR to an issue or milestone"
                      name="target"
                      required
                      defaultValue=""
                    >
                      <option value="" disabled>
                        Choose an issue or milestone
                      </option>
                      {[
                        ...r.milestones.map((m) => [m.id, m.name]),
                        ...r.issues.map((i) => ["#" + i.number, i.title]),
                      ]
                        .filter(([id]) => !p.links.some((l) => l.target === id))
                        .map(([id, name]) => (
                          <option key={id} value={id}>
                            {id} · {name}
                          </option>
                        ))}
                    </select>
                    <Button className="action">Link PR</Button>
                  </form>
                )}
              <h4>Commits ({p.commits.length})</h4>
              {p.commits.map((c) => (
                <div className="stackRow" key={c.sha}>
                  <Link href={c.url}>{c.title}</Link>
                  <small>
                    {c.author} · {clock(c.at, r.zone)} · {c.sha.slice(0, 9)}
                  </small>
                </div>
              ))}
              {p.reviews.map((v) => (
                <Link key={v.id} href={v.url}>
                  {v.author} · {v.state}
                </Link>
              ))}
            </>
          )}
          {t && (
            <>
              <Link href={t.url}>
                Issue #{t.number} · {t.state}
              </Link>
              <h3>{t.title}</h3>
              <p>{t.body}</p>
              <h4>{t.status}</h4>
              {sources(t.prs)}
              {t.prs.length === 0 && <p>No accepted PR link in this report.</p>}
            </>
          )}
          {m && (
            <>
              {m.state === "local" ? (
                <span className="pill neutral">Local milestone</span>
              ) : (
                <Link href={m.source}>{m.id} · View goal</Link>
              )}
              <h3>{m.name}</h3>
              <p>{m.criterion}</p>
              <h4>
                {m.merged.length} merged · {m.pending.length} open
                {m.direct?.length ? " · " + m.direct.length + " direct" : ""}
              </h4>
              {r.groups
                .filter((g) => g.ids.some((k) => m.merged.includes(k)))
                .map((g) => (
                  <p key={g.ids.join()}>
                    <b>{g.ids.map(refLabel).join(", ")}</b> ·{" "}
                    {g.detail || g.title}
                  </p>
                ))}
              {sources([...m.merged, ...m.pending, ...(m.direct || [])])}
              <p>
                A merge records progress. Verification and rollout need separate
                evidence.
              </p>
              {vote && m.state === "local" && (
                <RemoveMilestone r={r} id={m.id} done={props.planChanged} />
              )}
            </>
          )}
          {view.kind === "history" && (
            <>
              {status.history.map((h, i) => (
                <button
                  key={h.id}
                  className="listRow"
                  onClick={() => restore(i ? h.id : undefined)}
                >
                  <span>
                    #{h.id} · {h.kind}
                    {!i ? " · Latest" : ""}
                    <small>{clock(h.at, r.zone)} ET</small>
                  </span>
                  {h.id === r.version ? (
                    <Check size={15} />
                  ) : (
                    <ChevronRight size={15} />
                  )}
                </button>
              ))}
            </>
          )}
          {view.kind === "sync" && (
            <>
              <Link href={github}>{r.repo}</Link>
              <h3>GitHub snapshot #{r.version}</h3>
              <p>
                {clock(r.sync.finished, r.zone)} ET · {r.branch} @{" "}
                {r.head.slice(0, 8) || "empty"}
              </p>
              <p>
                {Object.keys(r.sync.branches).length} branches ·{" "}
                {r.sync.totalPrs} imported PRs · {r.sync.commits} first-parent
                commits
              </p>
              <p>
                Refresh every 15 minutes while running. Import begins {r.first}.{" "}
                {r.sync.updated.length
                  ? "Updated PRs " +
                    r.sync.updated.map((n) => "#" + n).join(", ")
                  : "No updated PRs on this sync."}
              </p>
              <details>
                <summary>Branches</summary>
                {Object.entries(r.sync.branches).map(([name, sha]) => (
                  <Link key={name} href={github + "/tree/" + sha}>
                    <GitBranch size={14} />
                    {name} · {sha.slice(0, 7)}
                  </Link>
                ))}
              </details>
              <h4>DeepSeek · last sync</h4>
              <p>
                {r.sync.calls} requests · {r.sync.tokens.toLocaleString()}{" "}
                tokens · {r.sync.hits} cache hits
              </p>
              <h4>Selected report</h4>
              {!r.receipts.length && (
                <p>No model receipt for this selection.</p>
              )}
              {r.receipts.map((x, i) => (
                <div className="receipt" key={i}>
                  <strong>
                    {x.purpose && x.purpose + " · "}
                    {x.mode} · {x.receipt?.model}
                  </strong>
                  <p>
                    HTTP {x.receipt?.status} · {x.receipt?.tokens} tokens
                  </p>
                  <code>{x.receipt?.id}</code>
                </div>
              ))}
            </>
          )}
          {view.kind === "guide" && (
            <>
              <h3>Read the week, then pick a day</h3>
              <p>
                Add a repository under Integration. In Reports, Daily opens the
                latest active day of the selected week. Pick any date in the
                chart to see only that day in New York time. Open View Report
                and select a PR number to inspect its source. My work uses the
                GitHub login {r.viewer || "(not signed in)"} for PR authorship,
                direct commits, PR commits and reviews. Reviews and
                contributions to other people's PRs do not count as your merges.
                Use Contributor to search GitHub handles in the imported
                snapshot. Selecting one filters public activity and keeps your
                signed-in account and permissions unchanged.
              </p>
              <h4>How counts work</h4>
              <p>
                Changes count default-branch merges and direct commits once
                each. Open PRs include drafts at the period cutoff. Merge time
                runs from opening a PR to merging it. Other events include PR
                openings, reviews and commits on open branches.
              </p>
              <h4>Check the plan</h4>
              <p>
                Planned vs shipped reads GitHub milestones and project plan
                files. Add milestone starts a private plan from an issue or
                outcome. Choose a name and a verifiable criterion, then
                optionally link the cited changes. A proposed link is excluded
                until confirmed. Unlinking leaves the underlying work visible.
                Corrections stay local and can be undone.
              </p>
              <p>
                GitHub titles, references and commit notes provide the evidence
                for AI summaries. Inspect changed files before relying on
                implementation details. Merged work may still await deployment.
              </p>
            </>
          )}
        </div>
      </DialogContent>
    </Dialog>
  );
}
