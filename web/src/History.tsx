import { useEffect, useState } from "react";
import {
  CalendarDays,
  ChevronRight,
  History as HistoryIcon,
  LockKeyhole,
  Users,
} from "lucide-react";
import {
  api,
  clock,
  count,
  params,
  identityHeaders,
  scopeParams,
  selectedScope,
  type Report,
} from "./data";

type CalendarEntry = {
  period: string;
  span: string;
  events: number;
  version: number;
  current: boolean;
  saved: boolean;
  at: string;
};
type Version = {
  version: number;
  kind: string;
  events: number;
  merged: number;
  at: string;
  saved: boolean;
};
type Copy = {
  id: string;
  repo: string;
  sender: string;
  recipient: string;
  sent: boolean;
  version: number;
  at: string;
  period: string;
  scope: string;
};

function useList<T>(url: string) {
  const [data, set] = useState<T[]>();
  const [error, fail] = useState("");
  useEffect(() => {
    let stop = false;
    fail("");
    set(undefined);
    api<T[]>(url)
      .then((rows) => {
        if (!stop) set(rows);
      })
      .catch(() => {
        if (!stop)
          fail(
            "Could not load these records. Check the running WhatShipped version.",
          );
      });
    return () => {
      stop = true;
    };
  }, [url]);
  return { data, error };
}
export function ReportHistory({
  r,
  restore,
  versions,
  latest,
}: {
  r: Report;
  restore: (period: string, v?: number) => void;
  versions: boolean;
  latest: number;
}) {
  const [tab, select] = useState(
    r.period.startsWith("daily") ? "daily" : "weekly",
  );
  const args = new URLSearchParams({
    repo: r.repo,
    ...scopeParams(selectedScope(r)),
    ...(r.audience ? { audience: r.audience } : {}),
  });
  if (versions) args.set("period", r.period);
  const { data, error } = useList<CalendarEntry | Version>(
    "report-history?" + args,
  );
  if (versions)
    return (
      <div className="wsHistory">
        <p>
          Earlier versions are read-only. Consecutive syncs with the same
          results appear once. Saved reports retain their original summary and
          export.
        </p>
        {error || (!data ? "Loading versions…" : null)}
        {data?.map(
          (row) =>
            "kind" in row && (
              <button
                key={row.version}
                className="listRow"
                onClick={() =>
                  restore(
                    r.period,
                    row.version === latest ? undefined : row.version,
                  )
                }
              >
                <HistoryIcon size={16} />
                <span>
                  {clock(row.at, r.zone)} · {row.kind}
                  <small>
                    #{row.version} ·{" "}
                    {row.saved ? "Saved report" : "Source snapshot"} ·{" "}
                    {count(row.events, "event")} · {row.merged} merged
                  </small>
                </span>
                {r.version === row.version ? (
                  <b>Viewing</b>
                ) : (
                  <ChevronRight size={16} />
                )}
              </button>
            ),
        )}
      </div>
    );
  const rows = data?.filter(
    (row): row is CalendarEntry =>
      "period" in row && row.period.startsWith(tab + "-"),
  );
  return (
    <div className="wsHistory">
      <div className="toggle" role="group" aria-label="History type">
        {[
          ["daily", "Daily"],
          ["weekly", "Weekly"],
          ["shared", "Shared library"],
        ].map(([key, label]) => (
          <button
            key={key}
            onClick={() => select(key)}
            aria-pressed={tab === key}
          >
            {label}
          </button>
        ))}
      </div>
      {tab === "shared" ? (
        <SharedLibrary r={r} />
      ) : (
        <>
          <p>
            Open a report for this scope. See earlier versions under View Report
            → Version history.
          </p>
          {error ||
            (!data
              ? "Loading dates…"
              : rows?.length === 0
                ? "No reports in this period."
                : null)}
          {rows?.map((row) => (
            <button
              className="listRow"
              key={row.period}
              onClick={() =>
                restore(row.period, row.current ? undefined : row.version)
              }
            >
              <CalendarDays size={17} />
              <span>
                {row.span}
                <small>
                  {tab === "daily" ? "Daily" : "Weekly"} report ·{" "}
                  {count(row.events, "event")}
                </small>
              </span>
              <b>
                {row.saved
                  ? "Saved"
                  : row.current
                    ? "Latest data"
                    : "Archived data"}
              </b>
              <ChevronRight size={14} />
            </button>
          ))}
        </>
      )}
    </div>
  );
}

export function ShareToAccount({ r, md }: { r: Report; md: string }) {
  const [login, set] = useState("");
  const [busy, wait] = useState(false);
  const [message, notify] = useState("");
  const name = login.trim().replace(/^@/, "");
  async function share() {
    wait(true);
    notify("");
    try {
      const out = await api<{ recipient: string }>("shared?" + params(r), {
        login: name,
        preview: md,
      });
      notify(
        "Shared a read-only copy with @" +
          out.recipient +
          ". Manage it in Report history → Shared library.",
      );
      set("");
    } catch (err) {
      notify(String(err));
    } finally {
      wait(false);
    }
  }
  return (
    <details className="wsPublish">
      <summary>
        <Users size={16} />
        Share with a GitHub account
      </summary>
      <p>
        This shares the preview above, including any local milestone names, with
        one account on this WhatShipped installation. No notification is sent.
      </p>
      <div>
        <input
          aria-label="Recipient GitHub login"
          placeholder="@username"
          value={login}
          onChange={(e) => {
            notify("");
            set(e.target.value);
          }}
        />
        <button
          className="action"
          disabled={busy || !md || !/^[a-z0-9-]{1,39}$/i.test(name)}
          onClick={share}
        >
          {busy ? "Sharing…" : "Share read-only"}
        </button>
      </div>
      <p role="status">{message}</p>
    </details>
  );
}

function SharedLibrary({ r }: { r: Report }) {
  const { data, error } = useList<Copy>("shared");
  const [revoked, remove] = useState<string[]>([]);
  const [selected, choose] = useState<Copy>();
  const [text, set] = useState("");
  const [message, tell] = useState("");
  const copies = data?.filter((c) => !revoked.includes(c.id));
  useEffect(() => {
    if (!selected) return;
    const controller = new AbortController();
    fetch("/api/shared/" + selected.id, {
      headers: identityHeaders(),
      signal: controller.signal,
      cache: "no-store",
    })
      .then((res) => (res.ok ? res.text() : Promise.reject()))
      .then((md) => {
        if (!controller.signal.aborted) set(md);
      })
      .catch(() => {
        if (!controller.signal.aborted)
          tell("This copy is no longer available.");
      });
    return () => controller.abort();
  }, [selected]);
  async function revoke(c: Copy) {
    try {
      await api("shared/" + c.id + "/revoke", {});
      remove((ids) => [...ids, c.id]);
      choose(undefined);
      tell("Access revoked. Previously downloaded copies may still exist.");
    } catch {
      tell("Could not revoke access. Reopen the library and try again.");
    }
  }
  return (
    <>
      <p>
        <LockKeyhole size={14} style={{ display: "inline" }} /> Read-only copies
        sent or received on this installation, across your repositories.
      </p>
      {message && <p role="status">{message}</p>}
      {selected ? (
        <>
          <button
            className="plainLink"
            onClick={() => {
              choose(undefined);
              set("");
              tell("");
            }}
          >
            ← All shared copies
          </button>
          <h3>{selected.repo}</h3>
          <textarea aria-label="Read-only report" readOnly value={text} />
          {selected.sent && (
            <button className="outlineBtn" onClick={() => revoke(selected)}>
              Revoke access for @{selected.recipient}
            </button>
          )}
        </>
      ) : (
        <>
          {error ||
            (!copies
              ? "Loading shared reports…"
              : !copies.length
                ? "No shared reports yet. Open Share in a report to add a copy."
                : null)}
          {copies?.map((c) => (
            <button
              className="listRow"
              key={c.id}
              onClick={() => {
                tell("");
                choose(c);
              }}
            >
              <span>
                {c.repo} · {c.period}
                <small>
                  {c.sent ? "To @" + c.recipient : "From @" + c.sender} ·{" "}
                  {c.scope} · {clock(c.at, r.zone)}
                </small>
              </span>
              <ChevronRight size={16} />
            </button>
          ))}
        </>
      )}
    </>
  );
}
