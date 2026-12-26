import { useState } from "react";
import { Link } from "react-router-dom";
import { documentService } from "../api/services";
import { useNotify } from "../components/toast/notify";
import { useJob } from "../hooks/useJob";
import type { DocumentSummary } from "../types";

// The server enforces the same limit; this only saves a pointless upload.
const MAX_BYTES = 5 * 1024 * 1024;

export default function DocumentProject() {
  const notify = useNotify();
  const [file, setFile] = useState<File | null>(null);
  const [jobId, setJobId] = useState<string | null>(null);
  const [uploading, setUploading] = useState(false);
  const [dragging, setDragging] = useState(false);
  const job = useJob(jobId);

  const isFinished = job?.status === "succeeded" || job?.status === "failed";
  const isBusy = uploading || (jobId !== null && !isFinished);
  const isTooLarge = file !== null && file.size > MAX_BYTES;
  const summary =
    job?.status === "succeeded"
      ? (job.result as unknown as DocumentSummary)
      : null;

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
      <div className="max-w-3xl mx-auto">
        <Link to="/" className="text-sm text-gray-500 hover:underline">
          ← My Projects
        </Link>
        <h2 className="text-2xl font-bold text-gray-800 font-['Montserrat'] mt-2 mb-6">
          New project from a document
        </h2>

        <div className="bg-white p-6 rounded-xl shadow-sm border border-gray-200">
          <p className="text-gray-700 mb-4">
            Upload a .txt or .md file in UTF-8. For now it is only read: you see
            what the AI would get.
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
            {isBusy ? "Reading…" : "Upload"}
          </button>
          {job?.status === "failed" && (
            <p className="text-red-600 mt-4">{job.error}</p>
          )}
        </div>

        {summary && (
          <div className="bg-white p-6 rounded-xl shadow-sm border border-gray-200 mt-4">
            <p className="text-sm text-gray-500 mb-3">
              {summary.characters} characters, about {summary.estimated_tokens}{" "}
              tokens
            </p>
            <pre className="whitespace-pre-wrap break-words text-sm text-gray-700">
              {summary.preview}
            </pre>
          </div>
        )}
      </div>
    </div>
  );
}
