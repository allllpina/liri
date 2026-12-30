import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { documentService } from "../../api/services";
import type { ProjectProposal } from "../../types";
import { useNotify } from "../toast/notify";
import PlanEditor from "./PlanEditor";
import {
  coveredIds,
  hasBlankName,
  toDraft,
  toPlan,
  type Draft,
} from "./planDraft";

// The most the AI is asked for (see app/ai/requirements.py).
const MAX_REQUIREMENTS = 100;

/** What the AI proposed from one document, edited and then accepted here.
 * Give it `key={jobId}`: the edits belong to that proposal. */
export default function Proposal({
  jobId,
  proposal,
}: {
  jobId: string;
  proposal: ProjectProposal;
}) {
  const notify = useNotify();
  const navigate = useNavigate();
  const [creating, setCreating] = useState(false);
  // Every earlier version, the current one last: that is all "Undo" needs.
  const [history, setHistory] = useState<{ draft: Draft; field?: string }[]>(
    () => [{ draft: toDraft(proposal.plan) }],
  );
  const { draft } = history[history.length - 1];
  const covered = coveredIds(draft);
  const blank = hasBlankName(draft);

  const createProject = async () => {
    setCreating(true);
    try {
      const { data } = await documentService.apply(jobId, toPlan(draft));
      navigate(`/project/${data.project_id}`);
    } catch (err) {
      notify.fromError(err, "Could not create the project");
      setCreating(false);
    }
  };

  return (
    <>
      <div className="bg-white p-6 rounded-xl shadow-sm border border-gray-200 mt-4">
        <PlanEditor
          draft={draft}
          requirements={proposal.requirements}
          onChange={(next, field) => {
            if (next === draft) return;
            setHistory((old) => {
              // More typing in the same field replaces its latest version.
              const typing = field && old[old.length - 1].field === field;
              return [
                ...(typing ? old.slice(0, -1) : old),
                { draft: next, field },
              ];
            });
          }}
        />
        <div className="sticky bottom-0 flex items-center gap-3 border-t border-gray-200 bg-white py-3">
          <button
            onClick={() => void createProject()}
            disabled={creating || blank}
            className="px-4 py-2 rounded-lg bg-[#1B5448] text-white hover:opacity-90 disabled:opacity-50"
          >
            {creating ? "Creating…" : "Create project"}
          </button>
          <button
            onClick={() => setHistory((old) => old.slice(0, -1))}
            disabled={creating || history.length === 1}
            className="px-4 py-2 rounded-lg border border-gray-300 text-gray-700 disabled:opacity-50"
          >
            Undo
          </button>
          {blank && (
            <span className="text-sm text-red-600">A name is empty.</span>
          )}
        </div>
      </div>

      <div className="bg-white p-6 rounded-xl shadow-sm border border-gray-200 mt-4">
        <h3 className="font-bold text-gray-800 mb-3">
          Requirements ({proposal.requirements.length})
        </h3>
        {proposal.requirements.length >= MAX_REQUIREMENTS && (
          <p className="text-sm text-amber-700 mb-3">
            The list is full: the document may have more requirements than are
            shown.
          </p>
        )}
        <ol className="list-decimal pl-5 space-y-3">
          {proposal.requirements.map((item) => (
            <li key={item.id} className="text-gray-800">
              {item.text}
              {!covered.has(item.id) && (
                <span className="ml-2 text-xs text-amber-700">
                  not in the plan
                </span>
              )}
              {item.text !== item.quote && (
                <p className="text-xs text-gray-500 border-l-2 border-gray-200 pl-2 mt-1">
                  {item.quote}
                </p>
              )}
            </li>
          ))}
        </ol>
        <details className="mt-4 text-sm text-gray-500">
          <summary className="cursor-pointer">
            Text read from the file: {proposal.characters} characters, about{" "}
            {proposal.estimated_tokens} tokens
          </summary>
          <pre className="whitespace-pre-wrap break-words mt-2">
            {proposal.preview}
          </pre>
        </details>
      </div>
    </>
  );
}
