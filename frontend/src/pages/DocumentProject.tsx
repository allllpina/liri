import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { documentService } from "../api/services";
import { useNotify } from "../components/toast/notify";
import { useJob } from "../hooks/useJob";
import type { ProjectProposal } from "../types";
import PlanTree from "../components/ai/PlanTree";

// The server enforces the same limit; this only saves a pointless upload.
const MAX_BYTES = 5 * 1024 * 1024;
// The most the AI is asked for (see app/ai/requirements.py).
const MAX_REQUIREMENTS = 100;

export default function DocumentProject() {
  const notify = useNotify();
  const [file, setFile] = useState<File | null>(null);
  const [jobId, setJobId] = useState<string | null>(null);
  const [uploading, setUploading] = useState(false);
  const [dragging, setDragging] = useState(false);
  const job = useJob(jobId);
  const navigate = useNavigate();
  const [creating, setCreating] = useState(false);

  const isFinished = job?.status === "succeeded" || job?.status === "failed";
  const isBusy = uploading || (jobId !== null && !isFinished);
  const isTooLarge = file !== null && file.size > MAX_BYTES;
  const analysis =
    job?.status === "succeeded"
      ? (job.result as unknown as ProjectProposal)
      : null;

  const createProject = async () => {
    if (!jobId || !analysis) return;
    setCreating(true);
    try {
      const { data } = await documentService.apply(jobId, analysis.plan);
      navigate(`/project/${data.project_id}`);
    } catch (err) {
      notify.fromError(err, "Could not create the project");
      setCreating(false);
    }
  };

  const upload = async () => {
    if (!file) return;
    setUploading(true);
    setJobId(null);
    try {
      const { data } = await documentService.upload(file);
      setJobId(data.job_id);
    } catch (err) {
      notify.fromError(err, "Could not upload the document");
    } finally {
      setUploading(false);
    }
  };

  return (
    <div className="p-8">
      <div className="max-w-5xl mx-auto">
        <Link to="/" className="text-sm text-gray-500 hover:underline">
          ← My Projects
        </Link>
        <h2 className="text-2xl font-bold text-gray-800 font-['Montserrat'] mt-2 mb-6">
          New project from a document
        </h2>

        <div className="bg-white p-6 rounded-xl shadow-sm border border-gray-200">
          <p className="text-gray-700 mb-4">
            Upload a PDF, DOCX, TXT or MD file. The AI proposes a project plan
            from it; nothing is created yet. A long document takes a few
            minutes.
          </p>
          <p className="text-xs text-gray-400 mb-4">
            The text of the document is sent to an external AI provider. Do not
            upload anything confidential.
          </p>
          <label
            onDragOver={(e) => {
              e.preventDefault();
              if (!isBusy) setDragging(true);
            }}
            onDragLeave={(e) => {
              if (!e.currentTarget.contains(e.relatedTarget as Node | null))
                setDragging(false);
            }}
            onDrop={(e) => {
              e.preventDefault();
              setDragging(false);
              if (isBusy) return;
              setFile(e.dataTransfer.files?.[0] ?? null);
              setJobId(null);
            }}
            className={`block mb-4 p-6 rounded-lg border-2 border-dashed text-center transition-colors focus-within:ring-2 focus-within:ring-[#1B5448] ${
              isBusy
                ? "opacity-50 cursor-not-allowed border-gray-200"
                : dragging
                  ? "border-[#1B5448] bg-[#1B5448]/10 cursor-pointer"
                  : "border-gray-300 hover:border-[#1B5448] cursor-pointer"
            }`}
          >
            <input
              type="file"
              accept=".txt,.md,.pdf,.docx"
              disabled={isBusy}
              onChange={(e) => {
                setFile(e.target.files?.[0] ?? null);
                setJobId(null);
              }}
              className="sr-only"
            />
            <span className="text-sm text-gray-700">
              {file ? (
                <strong>{file.name}</strong>
              ) : (
                <>
                  <span className="text-[#1B5448] font-medium underline">
                    Choose a file
                  </span>{" "}
                  or drag and drop it here
                </>
              )}
            </span>
          </label>

          {isTooLarge && (
            <p className="text-red-600 mb-4">The file is larger than 5 MB.</p>
          )}
          <button
            onClick={() => void upload()}
            disabled={!file || isTooLarge || isBusy}
            className="px-4 py-2 rounded-lg bg-[#1B5448] text-white hover:opacity-90 disabled:opacity-50"
          >
            {isBusy ? `Analyzing… ${job?.progress ?? 0}%` : "Upload"}
          </button>
          {job?.status === "failed" && (
            <p className="text-red-600 mt-4">{job.error}</p>
          )}
        </div>

        {analysis && (
          <div className="bg-white p-6 rounded-xl shadow-sm border border-gray-200 mt-4">
            <PlanTree
              plan={analysis.plan}
              requirements={analysis.requirements}
            />
            <button
              onClick={() => void createProject()}
              disabled={creating}
              className="mt-2 px-4 py-2 rounded-lg bg-[#1B5448] text-white hover:opacity-90 disabled:opacity-50"
            >
              {creating ? "Creating…" : "Create project"}
            </button>
          </div>
        )}

        {analysis && (
          <div className="bg-white p-6 rounded-xl shadow-sm border border-gray-200 mt-4">
            <h3 className="font-bold text-gray-800 mb-3">
              Requirements ({analysis.requirements.length})
            </h3>
            {analysis.requirements.length >= MAX_REQUIREMENTS && (
              <p className="text-sm text-amber-700 mb-3">
                The list is full: the document may have more requirements than
                are shown.
              </p>
            )}
            <ol className="list-decimal pl-5 space-y-3">
              {analysis.requirements.map((item) => (
                <li key={item.id} className="text-gray-800">
                  {item.text}
                  {analysis.uncovered_requirement_ids.includes(item.id) && (
                    <span className="ml-2 text-xs text-amber-700">
                      not in the plan
                    </span>
                  )}
                  {item.text.trim().toLowerCase() !==
                    item.quote.trim().toLowerCase() && (
                    <p className="text-xs text-gray-500 border-l-2 border-gray-200 pl-2 mt-1">
                      {item.quote}
                    </p>
                  )}
                </li>
              ))}
            </ol>
            <details className="mt-4 text-sm text-gray-500">
              <summary className="cursor-pointer">
                Text read from the file: {analysis.characters} characters, about{" "}
                {analysis.estimated_tokens} tokens
              </summary>
              <pre className="whitespace-pre-wrap break-words mt-2">
                {analysis.preview}
              </pre>
            </details>
          </div>
        )}
      </div>
    </div>
  );
}
