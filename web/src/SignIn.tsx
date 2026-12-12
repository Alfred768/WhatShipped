import { useEffect, useState, type ReactNode } from "react";
import { ArrowUpRight, Github, LockKeyhole, LogOut } from "lucide-react";
import { Logo } from "./Logo";
import { api, bindAccount } from "./data";

type Session = { id: number | null; login: string | null; configured: boolean };
const messages: Record<string, string> = {
  cancelled: "Sign-in was cancelled. You can try again.",
  expired: "This sign-in link has expired. Start again in the same browser.",
  failed:
    "GitHub could not verify the request. Check the app settings and try again.",
};

async function begin(configured: boolean) {
  if (configured) {
    const { url } = await api<{ url: string }>("auth/start", {});
    window.location.assign(url);
    return;
  }
  const data = await api<{ url: string; manifest: object }>(
    "auth/register",
    {},
  );
  const form = document.createElement("form");
  form.method = "post";
  form.action = data.url;
  const field = document.createElement("input");
  field.name = "manifest";
  field.type = "hidden";
  field.value = JSON.stringify(data.manifest);
  form.append(field);
  document.body.append(form);
  form.submit();
}

export function SignOut() {
  const [busy, wait] = useState(false);
  const [failed, fail] = useState(false);
  return (
    <button
      disabled={busy}
      onClick={async () => {
        wait(true);
        try {
          await api("auth/logout", {});
          localStorage.setItem("ws-logout", String(Date.now()));
          window.location.replace("/reports");
        } catch {
          wait(false);
          fail(true);
        }
      }}
    >
      {failed ? "Retry sign out" : "Sign out"} <LogOut size={16} />
    </button>
  );
}

export function SignIn({ children }: { children: (id: number) => ReactNode }) {
  const [session, set] = useState<Session>();
  const [error, fail] = useState(
    messages[new URLSearchParams(location.search).get("auth") || ""] || "",
  );
  const [busy, wait] = useState(false);
  useEffect(() => {
    let stopped = false;
    if (location.search.includes("auth="))
      history.replaceState(null, "", "/reports");
    function refresh() {
      api<Session>("session")
        .then((s) => {
          if (stopped) return;
          bindAccount(s.id);
          set(s);
        })
        .catch(() => {
          if (!stopped)
            fail("Could not reach the local server. Refresh to try again.");
        });
    }
    function change(e: StorageEvent) {
      if (e.key === "ws-logout") window.location.replace("/reports");
    }
    refresh();
    window.addEventListener("storage", change);
    function restore(e: PageTransitionEvent) {
      if (e.persisted) window.location.reload();
    }
    window.addEventListener("pageshow", restore);
    window.addEventListener("focus", refresh);
    return () => {
      stopped = true;
      window.removeEventListener("storage", change);
      window.removeEventListener("pageshow", restore);
      window.removeEventListener("focus", refresh);
    };
  }, []);
  if (session?.id) return children(session.id);
  const setup = session && !session.configured;
  return (
    <main className="loginPage">
      <section className="loginCard">
        <Logo />
        <h1>
          {!session
            ? "Opening your workspace"
            : setup
              ? "Connect GitHub"
              : "Welcome back"}
        </h1>
        <p>
          {setup
            ? "Register a GitHub App once for this computer. GitHub will return you here to sign in."
            : "Sign in to see your contributions alongside the full project report."}
        </p>
        {error && (
          <div role="alert" className="warn">
            {error}
          </div>
        )}
        {session && (
          <button
            className="githubLogin"
            disabled={busy}
            onClick={async () => {
              wait(true);
              fail("");
              try {
                await begin(session.configured);
              } catch (e) {
                fail(String(e));
                wait(false);
              }
            }}
          >
            <Github size={20} />
            {busy
              ? "Opening GitHub…"
              : setup
                ? "Set up GitHub sign-in"
                : "Sign in with GitHub"}{" "}
            <ArrowUpRight size={16} />
          </button>
        )}
        {!session && error && (
          <button className="outlineBtn" onClick={() => location.reload()}>
            Refresh
          </button>
        )}
        <div className="loginNote">
          <LockKeyhole size={16} />
          <span>
            Public GitHub activity only. No email or repository write access
            requested. Reports and corrections stay on this computer.
          </span>
        </div>
      </section>
    </main>
  );
}
