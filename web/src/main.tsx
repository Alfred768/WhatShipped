import { createRoot } from "react-dom/client";
import { useEffect, useRef, useState } from "react";
import { ArrowUpRight, Check, RefreshCw, TriangleAlert } from "lucide-react";
import { Button } from "./components/ui/button";
import { Plan, type Vote } from "./Plan";
import { Panel } from "./Panel";
import { Integrations } from "./Integrations";
import { ReportPage } from "./ReportPage";
import { Logo } from "./Logo";
import { Workspace, Controls, type Page } from "./Workspace";
import {
  api,
  dailyPeriod,
  defaultAudience,
  type Audience,
  type Correction,
  params,
  selectedScope,
  scopeParams,
  type Status,
  type Report,
  type View,
} from "./data";
import "@fontsource-variable/inter";
import { SignIn, SignOut } from "./SignIn";
import "./styles.css";
import "./report.css";
import "./workspace.css";
function App({ accountId }: { accountId: number }) {
  const repoKey = "ws-repo-" + accountId;
  const [repo, setRepo] = useState(localStorage.getItem(repoKey) || "");
  const [status, setStatus] = useState<Status>();
  const [r, setReport] = useState<Report>();
  const [fixed, setFixed] = useState<number>();
  const [period, setPeriod] = useState("");
  const [scope, chooseScope] = useState("all");
  const [audience, chooseAudience] = useState<Audience>("engineering-manager");
  function setScope(next: string) {
    chooseScope(next);
    chooseAudience(defaultAudience(next));
  }
  const [page, setPage] = useState<Page>("reports");
  const plan = page === "plan";
  const [trail, setTrail] = useState<View[]>([]);
  const view = trail.at(-1);
  function open(next?: View) {
    setTrail((old) => (next ? [...old, next] : []));
  }
  async function correct(
    fingerprint: string,
    reason: Correction,
    note: string,
  ) {
    if (!r || saving) return;
    setSaving(true);
    try {
      await api("report/correction?" + params(r), {
        fingerprint,
        reason,
        note,
      });
      tell(
        reason === "undo"
          ? "Restored for analysis"
          : "Source retained · summary updated separately",
      );
      refresh();
    } catch (e) {
      fail(String(e));
    } finally {
      setSaving(false);
    }
  }
  async function rate(useful: boolean | null) {
    if (!r?.edition) return;
    const key = params(r);
    await api("report/feedback?" + key, { useful });
    setReport((old) =>
      old?.edition && params(old) === key
        ? { ...old, edition: { ...old.edition, feedback: useful } }
        : old,
    );
  }
  function back() {
    setTrail((old) => old.slice(0, -1));
  }
  function go(next: Page) {
    open();
    setPage(next);
    window.scrollTo(0, 0);
  }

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
  const reporting = page === "reports";
  useEffect(() => {
    if (!status || !version || (repo && status.repo !== repo)) return;
    let stop = false;
    const args = new URLSearchParams({
      repo: status.repo,
      version: String(version),
      ...scopeParams(scope),
      audience,
    });
    if (period) args.set("period", period);
    api<Report>("report?" + args)
      .then(async (result) => {
        if (stop) return;
        fail("");
        const generate =
          reporting &&
          !fixed &&
          (result.needsBrief || !!result.edition?.pending) &&
          status.configured;
        const save =
          reporting &&
          !fixed &&
          !!result.branchWork &&
          !result.saved &&
          (generate || (!result.needsBrief && !result.edition?.pending));
        setReport({ ...result, needsBrief: generate });
        if (!generate && !save) return;
        try {
          const complete = await api<Report>(
            "report?" +
              params(result) +
              (result.edition && generate ? "&editorial=true" : "") +
              (save ? "&save=true" : ""),
            {},
          );
          if (!stop)
            setReport((current) =>
              current?.edition &&
              complete.edition &&
              params(current) === params(complete)
                ? {
                    ...complete,
                    edition: {
                      ...complete.edition,
                      feedback: current.edition.feedback,
                    },
                  }
                : complete,
            );
        } catch {
          if (!stop)
            setReport({
              ...result,
              needsBrief: false,
              alerts: [
                generate
                  ? "Report summary unavailable"
                  : "Could not save report history",
              ],
            });
        }
      })
      .catch((e) => {
        if (!stop) {
          fail(String(e));
          if (period && !fixed && String(e).includes("scope or date")) {
            setPeriod("");
            tell(
              "That date is outside the current sync window. Showing the latest week.",
            );
          } else if (scope.startsWith("@")) {
            tell("Contributor unavailable. Returning to all contributors.");
            setScope("all");
          }
        }
      });
    return () => {
      stop = true;
    };
  }, [
    version,
    fixed,
    reporting,
    scope,
    audience,
    period,
    repo,
    status?.repo,
    status?.configured,
    tick,
  ]);
  useEffect(() => {
    if (notice) {
      const t = setTimeout(() => tell(""), 3000);
      return () => clearTimeout(t);
    }
  }, [notice]);
  function selectRepo(name: string, connected = false) {
    busy.current = false;
    if (name !== status?.repo) {
      setStatus(undefined);
      setReport(undefined);
    }
    setRepo(name);
    setPeriod("");
    setFixed(undefined);
    setScope("all");
    go(connected ? "integration" : page === "plan" ? "plan" : "reports");
    if (connected) open({ kind: "connected" });
    fail("");
    refresh();
    localStorage.setItem(repoKey, name);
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
        <SignOut />
        {(error || status?.error) && (
          <button onClick={() => selectRepo(status?.repos[0] || "")}>
            Return to the default repository
          </button>
        )}
      </main>
    );

  const fixedView =
    !!fixed ||
    r.version !== status.version ||
    saving ||
    selectedScope(r) !== scope ||
    (r.audience && r.audience !== audience);
  return (
    <>
      <Workspace {...{ page, go, open, r, status }} onSync={sync}>
        {(error || status.error) && (
          <div role="alert" className="warn">
            <TriangleAlert />
            {error || status.error} · Last successful snapshot shown.
            <button
              onClick={() => {
                setPeriod("");
                setFixed(undefined);
                setScope("all");
                refresh();
              }}
            >
              Reset
            </button>
          </div>
        )}
        {fixed && (
          <div className="warn" role="status">
            Viewing snapshot #{fixed} · Read only
            <button
              onClick={() => {
                setFixed(undefined);
                setPeriod(r.period);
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

        {page === "integration" ? (
          <Integrations {...{ r, status, open, selectRepo, refresh }} />
        ) : (
          <>
            <Controls
              {...{
                r,
                scope,
                setScope,
                status,
                selectRepo,
                plan,
                setPeriod,
                audience,
                chooseAudience,
              }}
            />
            {plan ? (
              <Plan r={r} open={open} vote={fixedView ? undefined : vote} />
            ) : (
              <ReportPage
                r={r}
                open={open}
                rate={fixedView ? undefined : rate}
                correct={fixedView || r.needsBrief ? undefined : correct}
                showPlan={() => go("plan")}
                selectDay={(d) => {
                  setPeriod("daily-" + d);
                  window.scrollTo(0, 0);
                }}
              />
            )}
            <footer>
              {r.zone} · A merge may still await release.
              <button onClick={() => open({ kind: "sync" })}>
                Data & model activity <ArrowUpRight size={14} />
              </button>
            </footer>
          </>
        )}
      </Workspace>
      {view && (
        <Panel
          key={JSON.stringify(view)}
          {...{ view, open, r, status, tell, selectRepo, match }}
          rate={fixedView ? undefined : rate}
          back={trail.length > 1 ? back : undefined}
          vote={fixedView ? undefined : vote}
          planChanged={(message) => {
            open();
            refresh();
            tell(message);
          }}
          showReport={(daily, brief) => {
            go("reports");
            setPeriod(daily ? dailyPeriod(r) : "");
            if (brief) open({ kind: "brief" });
          }}
          restore={(date, v) => {
            setFixed(v);
            setPeriod(date);
            go("reports");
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
createRoot(document.getElementById("root")!).render(
  <SignIn>{(id) => <App key={id} accountId={id} />}</SignIn>,
);
