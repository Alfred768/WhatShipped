import { useState } from "react";
import { Popover } from "radix-ui";
import { Check, ChevronDown, Search, Users } from "lucide-react";
import { count, type Contributor, type Report } from "./data";

function activity(c: Contributor) {
  if (c.branchCommits) {
    const other = c.changes + c.opened + c.commits + c.reviews;
    return other
      ? count(other + c.branchCommits, "event")
      : count(c.branchCommits, "branch commit");
  }
  if (c.changes) return count(c.changes, "mainline change");
  if (c.reviews) return count(c.reviews, "review");
  if (c.commits) return count(c.commits, "commit") + " on PRs";
  if (c.opened) return count(c.opened, "new PR");
  return "0 changes";
}

export function ContributorFilter({
  r,
  select,
}: {
  r: Report;
  select: (scope: string) => void;
}) {
  const [open, setOpen] = useState(false);
  const [query, search] = useState("");
  const match = query.trim().replace(/^@/, "").toLowerCase();
  const members = r.contributors.filter((c) =>
    c.login.toLowerCase().includes(match),
  );
  const selected = r.scope === "mine" ? r.viewer : r.contributor;
  function choose(login: string) {
    select(login === r.viewer ? "mine" : "@" + login);
    setOpen(false);
    search("");
  }
  return (
    <Popover.Root
      open={open}
      onOpenChange={(next) => {
        setOpen(next);
        search("");
      }}
    >
      <Popover.Trigger asChild>
        <button
          className="memberTrigger"
          aria-label={
            r.contributor
              ? "Select contributor, current @" + r.contributor
              : "Select contributor"
          }
          aria-pressed={!!r.contributor}
          title={r.contributor ? "@" + r.contributor : "Filter by contributor"}
        >
          <Users size={15} />
          <span>
            {r.contributor ? "@" + r.contributor : "Select contributor"}
          </span>
          <ChevronDown size={14} />
        </button>
      </Popover.Trigger>
      <Popover.Portal>
        <Popover.Content
          className="memberPicker"
          align="end"
          sideOffset={8}
          collisionPadding={12}
          aria-label="Select contributor"
        >
          <label>
            <Search size={16} />
            <input
              type="search"
              aria-label="Search contributors"
              placeholder="Search contributors"
              value={query}
              onChange={(e) => search(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === "Enter" && members.length === 1)
                  choose(members[0].login);
                if (e.key === "ArrowDown") {
                  e.preventDefault();
                  e.currentTarget
                    .closest(".memberPicker")
                    ?.querySelector("button")
                    ?.focus();
                }
              }}
            />
          </label>
          <div className="memberMeta">
            {r.span} · {count(members.length, "contributor")}
          </div>
          <div className="memberList">
            {members.map((c) => (
              <button
                key={c.login}
                aria-pressed={selected === c.login}
                onClick={() => choose(c.login)}
                onKeyDown={(e) => {
                  if (e.key !== "ArrowDown" && e.key !== "ArrowUp") return;
                  e.preventDefault();
                  const next =
                    e.key === "ArrowDown"
                      ? e.currentTarget.nextElementSibling
                      : e.currentTarget.previousElementSibling;
                  if (next instanceof HTMLElement) next.focus();
                  else if (e.key === "ArrowUp")
                    e.currentTarget
                      .closest(".memberPicker")
                      ?.querySelector("input")
                      ?.focus();
                }}
              >
                <span className="memberInitial" aria-hidden="true">
                  {c.login[0].toUpperCase()}
                </span>
                <span className="memberHandle" title={"@" + c.login}>
                  @{c.login}
                </span>
                <small>{activity(c)}</small>
                {selected === c.login && <Check size={15} />}
              </button>
            ))}
            {!members.length && (
              <p role="status">
                {query
                  ? "No matching contributors."
                  : "No linked GitHub contributors yet."}
              </p>
            )}
          </div>
        </Popover.Content>
      </Popover.Portal>
    </Popover.Root>
  );
}
