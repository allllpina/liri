import { useState } from "react";
import { taskService } from "../../api/services";
import type { PrioritizationProposal } from "../../types";
import { useNotify } from "../toast/notify";
import { applyPriorities, type ApplySummary } from "./applyPriorities";

const BADGE_STYLES = {
  high: "bg-red-100 text-red-600",
  medium: "bg-yellow-100 text-yellow-700",
  low: "bg-green-100 text-green-700",
};

function PriorityBadge({ priority }: { priority: keyof typeof BADGE_STYLES }) {
  return (
    <span
      className={`text-[10px] px-2 py-0.5 rounded font-bold uppercase shrink-0 ${BADGE_STYLES[priority]}`}
    >
      {priority}
    </span>
  );
}

function summaryText({ applied, alreadySet, failed }: ApplySummary): string {
  const parts = [`Applied ${applied} priorit${applied === 1 ? "y" : "ies"}.`];
  if (alreadySet > 0)
    parts.push(`${alreadySet} skipped: a priority had been set meanwhile.`);
  if (failed > 0)
    parts.push(`${failed} could not be updated (the task may be deleted).`);
  return parts.join(" ");
}

interface Props {
  proposal: PrioritizationProposal;
  onRunAgain: () => void;
}

/** The AI's suggested priorities, for the user to accept in full or in part. */
export default function ProposalReview({ proposal, onRunAgain }: Props) {
  const notify = useNotify();
  const [deselected, setDeselected] = useState<Set<string>>(new Set());
  const [phase, setPhase] = useState<"review" | "applying" | "done">("review");
  const [progress, setProgress] = useState({ done: 0, total: 0 });
  const [summary, setSummary] = useState<ApplySummary | null>(null);

  const { items, skipped_task_ids: skipped } = proposal;
  const chosen = items.filter((item) => !deselected.has(item.task_id));

  const toggle = (taskId: string) =>
    setDeselected((current) => {
      const next = new Set(current);
      if (next.has(taskId)) next.delete(taskId);
      else next.add(taskId);
      return next;
    });

  const apply = async () => {
    setPhase("applying");
    setProgress({ done: 0, total: chosen.length });
    const result = await applyPriorities(chosen, taskService, (done, total) =>
      setProgress({ done, total }),
    );
    setSummary(result);
    setPhase("done");
    if (result.applied > 0) notify.success(summaryText(result));
  };

  if (items.length === 0) {
    return (
      <div className="bg-white p-6 rounded-xl shadow-sm border border-gray-200">
        <p className="text-gray-600 mb-4">
          The AI could not suggest a priority for any task.
        </p>
        <button
          onClick={onRunAgain}
          className="px-4 py-2 rounded-lg bg-[#1B5448] text-white hover:opacity-90"
        >
          Run again
        </button>
      </div>
    );
  }

  return (
    <div className="bg-white p-6 rounded-xl shadow-sm border border-gray-200">
      <div className="flex items-center justify-between mb-1">
        <h3 className="text-lg font-bold text-gray-800">
          Suggested priorities
        </h3>
        {phase === "review" && (
          <div className="text-xs text-gray-500 flex gap-3">
            <button
              className="hover:underline"
              onClick={() => setDeselected(new Set())}
            >
              Select all
            </button>
            <button
              className="hover:underline"
              onClick={() =>
                setDeselected(new Set(items.map((i) => i.task_id)))
              }
            >
              Select none
            </button>
          </div>
        )}
      </div>
      <p className="text-xs text-gray-400 mb-4">
        Only tasks without a priority are listed. Nothing changes until you
        apply.
      </p>

      <ul className="space-y-2">
        {items.map((item) => (
          <li key={item.task_id}>
            <label
              className={`flex items-start gap-3 p-3 rounded-lg border border-gray-200 ${
                phase === "review"
                  ? "cursor-pointer hover:border-[#1B5448]"
                  : "opacity-70"
              }`}
            >
              <input
                type="checkbox"
                className="mt-1"
                checked={!deselected.has(item.task_id)}
                disabled={phase !== "review"}
                onChange={() => toggle(item.task_id)}
              />
              <div className="min-w-0 flex-1">
                <div className="flex items-center justify-between gap-2">
                  <span className="text-sm font-bold text-gray-800 truncate">
                    {item.task_name}
                  </span>
                  <PriorityBadge priority={item.priority} />
                </div>
                {item.reason && (
                  <p className="text-xs text-gray-500 mt-1">{item.reason}</p>
                )}
              </div>
            </label>
          </li>
        ))}
      </ul>

      {skipped.length > 0 && (
        <p className="text-xs text-gray-400 mt-4">
          {skipped.length} task{skipped.length === 1 ? "" : "s"} got no
          suggestion. Run the analysis again to retry.
        </p>
      )}

      <div className="mt-6 flex items-center gap-3">
        {phase === "review" && (
          <>
            <button
              onClick={() => void apply()}
              disabled={chosen.length === 0}
              className="px-4 py-2 rounded-lg bg-[#1B5448] text-white hover:opacity-90 disabled:opacity-50"
            >
              Apply selected ({chosen.length})
            </button>
            <button
              onClick={onRunAgain}
              className="px-4 py-2 rounded-lg border border-gray-300 text-gray-600 hover:bg-gray-50"
            >
              Discard
            </button>
          </>
        )}
        {phase === "applying" && (
          <span className="text-sm text-gray-600">
            Applying {progress.done}/{progress.total}…
          </span>
        )}
        {phase === "done" && summary && (
          <>
            <span className="text-sm text-gray-700">
              {summaryText(summary)}
            </span>
            <button
              onClick={onRunAgain}
              className="px-4 py-2 rounded-lg border border-gray-300 text-gray-600 hover:bg-gray-50"
            >
              Run again
            </button>
          </>
        )}
      </div>
    </div>
  );
}
