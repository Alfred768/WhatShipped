import { useState, useEffect } from "react";
import {
  ArrowUpRight,
  Ellipsis,
  FileText,
  Github,
  RefreshCw,
  Search,
} from "lucide-react";
import {
  api,
  clock,
  type Status,
  type Report,
  type Integration,
  type View,
} from "./data";

export function Integrations({
  r,
  status,
  open,
  selectRepo,
  refresh,
}: {
  r: Report;
  status: Status;
  open: (v: View) => void;
  selectRepo: (name: string) => void;
  refresh: () => void;
}) {
  const [repos, setRepos] = useState<Integration[]>();
  const [search, query] = useState("");
  const [error, fail] = useState("");
  const [menu, setMenu] = useState("");
  useEffect(() => {
    let stop = false;
    api<Integration[]>("repositories")
      .then((data) => {
        if (!stop) {
          setRepos(data);
          fail("");
        }
      })
      .catch((e) => {
        if (!stop) fail(String(e));
      });
    return () => {
      stop = true;
    };
  }, [status]);
  const rows = repos?.filter((i) =>
    i.repo.toLowerCase().includes(search.trim().toLowerCase()),
  );
  return (
    <div className="integrations">
      <div className="pageHead">
        <div>
          <h1>Repository Integrations</h1>
          <p>
            Connect your GitHub repositories to track activity and generate
            reports.
          </p>
        </div>
        <button className="action" onClick={() => open({ kind: "repos" })}>
          Add Integration
        </button>
      </div>
      <label className="search">
        <Search />
        <input
          type="search"
          aria-label="Search repositories"
          placeholder="Search repositories..."
          value={search}
          onChange={(e) => query(e.target.value)}
        />
      </label>
      {error && <p role="alert">{error}</p>}
      <div className="repoTable">
        <div className="repoLine repoHeader">
          <span>Repository</span>
          <span>Provider</span>
          <span>Status</span>
          <span>Records</span>
          <span>Last sync (ET)</span>
          <span />
        </div>
        {rows?.map((item) => (
          <div key={item.repo} className="repoLine">
            <button
              className="repoDetails"
              title={item.repo}
              onClick={() => selectRepo(item.repo)}
            >
              {item.repo.split("/")[1]}
              <small>
                Imported {item.prs} PRs, {item.commits} commits
              </small>
            </button>
            <span className="provider">
              <Github /> GitHub
            </span>
            <span
              className={
                "pill " + (item.error ? "rose" : item.busy ? "neutral" : "teal")
              }
            >
              {item.error
                ? "Failed"
                : item.busy
                  ? "Syncing"
                  : item.finished
                    ? "Active"
                    : "Pending"}
            </span>
            <span className="records">{item.prs + item.commits}</span>
            <span className="lastSync">
              {item.finished
                ? clock(item.finished, r.zone)
                : "Awaiting first sync"}
            </span>
            <div
              className="repoOptions"
              onBlur={(e) => {
                if (!e.currentTarget.contains(e.relatedTarget)) setMenu("");
              }}
              onKeyDown={(e) => {
                if (e.key === "Escape") setMenu("");
              }}
            >
              <button
                className="iconBtn"
                aria-label={"Actions for " + item.repo}
                aria-expanded={menu === item.repo}
                onClick={() => setMenu(menu === item.repo ? "" : item.repo)}
              >
                <Ellipsis />
              </button>
              {menu === item.repo && (
                <div className="accountMenu">
                  <button onClick={() => selectRepo(item.repo)}>
                    Open report
                    <FileText />
                  </button>
                  <button
                    disabled={item.busy}
                    onClick={async () => {
                      setMenu("");
                      try {
                        await api(
                          "sync?repo=" + encodeURIComponent(item.repo),
                          {},
                        );
                        refresh();
                      } catch (e) {
                        fail(String(e));
                      }
                    }}
                  >
                    Sync now
                    <RefreshCw />
                  </button>
                  <a
                    href={"https://github.com/" + item.repo}
                    target="_blank"
                    rel="noreferrer"
                    onClick={() => setMenu("")}
                  >
                    Open GitHub
                    <ArrowUpRight />
                  </a>
                </div>
              )}
            </div>
          </div>
        ))}
        {(!rows || !rows.length) && (
          <p className="empty">
            {rows
              ? "No repositories match your search."
              : "Loading repositories…"}
          </p>
        )}
      </div>
    </div>
  );
}
