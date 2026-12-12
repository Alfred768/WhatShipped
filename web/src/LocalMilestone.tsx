import { useState } from "react";
import { api, refLabel, type Report } from "./data";

type Props = {
  r: Report;
  done: (message: string) => void;
  cancel: () => void;
};

function usePlanWrite({ r, done }: Pick<Props, "r" | "done">) {
  const [error, fail] = useState("");
  const [busy, setBusy] = useState(false);
  async function save(path: string, data: object, message: string) {
    setBusy(true);
    fail("");
    try {
      await api(path + "?repo=" + encodeURIComponent(r.repo), {
        ...data,
        version: r.version,
      });
      done(message);
    } catch (e) {
      fail(String(e));
      setBusy(false);
    }
  }
  return { busy, error, save };
}

export function LocalMilestone({ r: current, done, cancel }: Props) {
  // Keep source IDs pinned to the choices the reviewer saw if a background sync completes.
  const [r] = useState(current);
  const { busy, error, save } = usePlanWrite({ r, done });
  const starters = [
    ...r.issues
      .filter((i) => i.state === "open")
      .map((i) => ({
        source: "Issue #" + i.number,
        title: i.title,
        ids: [] as string[],
      })),
    ...r.outcomes
      .filter((g) => !g.milestone)
      .map((g) => ({ source: "Reported work", title: g.title, ids: g.ids })),
    { source: "Start from scratch", title: "", ids: [] as string[] },
  ];
  const [choice, choose] = useState(0);
  const [name, rename] = useState(starters[0].title.slice(0, 140));
  const [criterion, describe] = useState("");
  const [attach, link] = useState(false);
  const selected = starters[choice];
  return (
    <form
      className="draftForm"
      onSubmit={(e) => {
        e.preventDefault();
        save(
          "milestones",
          { name, criterion, evidence: attach ? selected.ids : [] },
          "Local milestone saved",
        );
      }}
    >
      <p>
        Start from a task or reported change, then define what success looks
        like. This local plan is saved on this computer. Its name and links
        appear in Markdown exports.
      </p>
      <label>
        Starting point
        <select
          value={choice}
          onChange={(e) => {
            const i = Number(e.target.value);
            choose(i);
            rename(starters[i].title.slice(0, 140));
            link(false);
          }}
        >
          {starters.map((s, i) => (
            <option key={i} value={i}>
              {s.source}
              {s.title && " · " + s.title}
            </option>
          ))}
        </select>
      </label>
      <label>
        Milestone name
        <input
          required
          value={name}
          maxLength={140}
          onChange={(e) => rename(e.target.value)}
          placeholder="What should the team deliver?"
        />
      </label>
      <label>
        Acceptance criterion
        <textarea
          required
          value={criterion}
          maxLength={360}
          onChange={(e) => describe(e.target.value)}
          placeholder="How will someone verify the outcome?"
        />
      </label>
      {selected.ids.length > 0 && (
        <label className="attachEvidence">
          <input
            type="checkbox"
            checked={attach}
            onChange={(e) => link(e.target.checked)}
          />
          Link as supporting work · {selected.ids.map(refLabel).join(", ")}
        </label>
      )}
      <p>
        Links show related work. They do not mark a milestone complete. No
        changes are sent to GitHub.
      </p>
      {error && <p role="alert">{error}</p>}
      <div className="dialogFoot">
        <button type="button" className="outlineBtn" onClick={cancel}>
          Cancel
        </button>
        <button
          className="action"
          disabled={busy || !name.trim() || !criterion.trim()}
        >
          Save locally
        </button>
      </div>
    </form>
  );
}

export function RemoveMilestone({
  r,
  id,
  done,
}: Pick<Props, "r" | "done"> & { id: string }) {
  const { busy, error, save } = usePlanWrite({ r, done });
  const [confirm, ask] = useState(false);
  if (!confirm)
    return (
      <button className="plainLink" onClick={() => ask(true)}>
        Remove local milestone
      </button>
    );
  return (
    <>
      <p>
        Remove this milestone and its links from the current plan? Earlier
        snapshots will keep the history.
      </p>
      {error && <p role="alert">{error}</p>}
      <div className="dialogFoot">
        <button className="outlineBtn" onClick={() => ask(false)}>
          Cancel
        </button>
        <button
          className="action"
          disabled={busy}
          onClick={() =>
            save(
              "milestones/" + encodeURIComponent(id) + "/remove",
              {},
              "Local milestone removed",
            )
          }
        >
          Remove
        </button>
      </div>
    </>
  );
}
