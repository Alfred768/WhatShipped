import { useState } from "react";
import {
  GitMerge,
  GitPullRequest,
  ArrowUpRight,
  ChevronRight,
  Check,
  Undo2,
  Target,
  Link2,
  Flag,
  Unlink,
  ArrowRight,
} from "lucide-react";
import { Card } from "./components/ui/card";
import {
  linked,
  refLabel,
  type View,
  type Report,
  type RecordLink,
  type Pull,
} from "./data";
type Props = { r: Report; open: (view: View) => void };
export type Vote = (
  link: RecordLink,
  action: "confirm" | "reject" | "undo",
) => void;
export function LinkDecision({ l, vote }: { l: RecordLink; vote?: Vote }) {
  return (
    <div className="decision">
      <span
        className={
          "pill " +
          (l.decision === "reject"
            ? "rose"
            : l.decision === "suggested"
              ? "amber"
              : "teal")
        }
      >
        {
          {
            suggested: "AI suggestion",
            confirm: "Confirmed",
            reject: "Rejected",
            linked: "Linked",
          }[l.decision]
        }
      </span>
      {vote &&
        (l.decision === "reject" || l.decision === "confirm" ? (
          <button onClick={() => vote(l, "undo")}>
            <Undo2 size={13} />
            Undo
          </button>
        ) : (
          <>
            {l.suggested && (
              <button className="accept" onClick={() => vote(l, "confirm")}>
                <Check size={13} />
                Confirm
              </button>
            )}
            <button onClick={() => vote(l, "reject")}>
              {l.suggested ? "Reject" : "Unlink"}
            </button>
          </>
        ))}
    </div>
  );
}
export function targetName(r: Report, target: string) {
  return (
    (target.startsWith("#")
      ? r.issues.find((i) => "#" + i.number === target)?.title
      : r.milestones.find((m) => m.id === target)?.name) || target
  );
}
export function PullRow({ p, open }: { p: Pull; open: Props["open"] }) {
  const merged = p.state === "merged";
  return (
    <button className="event" onClick={() => open({ kind: "pr", id: p.id })}>
      <span className={"eventDot " + (merged ? "purple" : "amber")}>
        {merged ? <GitMerge size={16} /> : <GitPullRequest size={16} />}
      </span>
      <span>
        <span className="eventInfo">
          #{p.number} · {p.state} · {p.author}
        </span>
        <strong>{p.title}</strong>
      </span>
      <ChevronRight size={15} />
    </button>
  );
}
export function Plan({ r, open, vote }: { vote?: Vote } & Props) {
  const [filter, set] = useState("All");
  const prs = r.prs.filter((p) => r.planIds.includes(p.id));
  const pending = prs.flatMap((p) =>
    p.links.filter((l) => l.decision === "suggested").map((l) => ({ l, p })),
  );
  const loose = prs.filter(
    (p) => !p.links.some((l) => linked(l) && l.target.startsWith("#")),
  );
  const rows = r.issues.filter(
    (i) =>
      filter === "All" ||
      (filter === "Needs attention"
        ? i.status.includes("·")
        : filter === i.status),
  );
  return (
    <div className="plan">
      <div className="planTools">
        <h2>Project milestones</h2>
        {vote && (
          <button
            className="outlineBtn"
            onClick={() => open({ kind: "addMilestone" })}
          >
            Add milestone
          </button>
        )}
      </div>
      <section className="goalMap">
        <a
          className="goal"
          href={r.goal.source}
          target="_blank"
          rel="noreferrer"
        >
          <span className="micro">
            <Target size={15} />
            {r.goal.file === "GitHub" ? "Repository context" : "Project goal"}
          </span>
          <strong>{r.goal.objective}</strong>
          <span className="goalSource">
            {r.goal.file}
            <ArrowUpRight size={14} />
          </span>
        </a>
        <div className="milestones">
          {r.milestones.map((m) => (
            <button
              key={m.id}
              className="milestone"
              onClick={() => open({ kind: "goal", id: m.id })}
            >
              <span className="between">
                <span className="micro">
                  <Flag size={14} />
                  {m.state === "local"
                    ? "Local milestone"
                    : m.id +
                      " · " +
                      (m.state === "document" ? "Project plan" : "GitHub")}
                </span>
                <ArrowUpRight size={16} />
              </span>
              <strong>{m.name}</strong>
              <span className="small">
                {m.merged.length} merged · {m.pending.length} open
                {m.direct?.length ? " · " + m.direct.length + " direct" : ""}
              </span>
              <span className="tags">
                {(m.direct || []).map((id) => (
                  <b key={id} className="pill neutral">
                    {refLabel(id)}
                  </b>
                ))}
                {m.merged.map((id) => (
                  <b key={id} className="pill purple">
                    {refLabel(id)}
                  </b>
                ))}
              </span>
            </button>
          ))}
          {!r.milestones.length && (
            <p className="empty">
              No milestones found. Add a local milestone from an issue or a
              reported change, or keep tracking unplanned work.
            </p>
          )}
        </div>
      </section>
      {pending.map(({ p, l }) => (
        <Card className="box suggested" key={l.key}>
          <div>
            <button onClick={() => open({ kind: "pr", id: p.id })}>
              <Link2 size={16} /> PR #{p.number} <ArrowRight size={14} />
              {l.target} · {targetName(r, l.target)}
            </button>
            <p>{l.reason}</p>
          </div>
          <LinkDecision l={l} vote={vote} />
        </Card>
      ))}
      <div className="layout">
        <Card className="box">
          <div className="panelHeading">
            <h2>Planned work</h2>
            <span className="subtle">{r.issues.length} issues</span>
          </div>
          <div className="tabs">
            {["All", "Merged", "In progress", "Planned", "Needs attention"].map(
              (t) => (
                <button
                  key={t}
                  aria-pressed={filter === t}
                  onClick={() => set(t)}
                >
                  {t}
                </button>
              ),
            )}
          </div>
          {rows.map((i) => (
            <button
              key={i.number}
              className="taskRow"
              onClick={() => open({ kind: "task", n: i.number })}
            >
              <span>
                <strong>{i.title}</strong>
                <span className="tags">
                  Issue #{i.number} <ArrowRight size={12} />
                  {i.prs.length
                    ? i.prs.map((k) => "PR " + refLabel(k)).join(", ")
                    : "No linked PR"}
                </span>
              </span>
              <span
                className={
                  "pill " +
                  (i.status === "Merged"
                    ? "teal"
                    : i.status.includes("·")
                      ? "amber"
                      : "neutral")
                }
              >
                {i.status}
              </span>
              <ChevronRight size={14} />
            </button>
          ))}
          {!rows.length && (
            <p className="empty">No issues match this filter.</p>
          )}
        </Card>
        <aside>
          <Card className="box">
            <div className="panelHeading">
              <div className="heading">
                <Unlink size={17} />
                <h2>PRs without an issue</h2>
              </div>
              <span className="pill neutral">{loose.length}</span>
            </div>
            {loose.map((p) => (
              <PullRow key={p.id} p={p} open={open} />
            ))}
            {!loose.length && (
              <p className="empty">No unmatched pull requests.</p>
            )}
          </Card>
          <Card className="box">
            <div className="panelHeading">
              <h2>Review history</h2>
            </div>
            {prs.flatMap((p) =>
              p.links
                .filter((l) => ["reject", "confirm"].includes(l.decision))
                .map((l) => (
                  <div className="past" key={l.key}>
                    <button onClick={() => open({ kind: "pr", id: p.id })}>
                      #{p.number} → {l.target}
                    </button>
                    <LinkDecision l={l} vote={vote} />
                  </div>
                )),
            )}
            <button
              className="footLink"
              onClick={() => open({ kind: "history" })}
            >
              View saved reports <ArrowRight size={14} />
            </button>
          </Card>
        </aside>
      </div>
    </div>
  );
}
