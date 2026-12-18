import { useState } from "react";
import { jobService } from "../../api/services";
import { useJob } from "../../hooks/useJob";
import { useNotify } from "../toast/notify";

/** Development only: runs the "hello" job to prove the whole pipeline (API, queue,
 *  worker, database, WebSocket) from the browser. Rendered only in `npm run dev`. */
export default function HelloJobButton() {
  const notify = useNotify();
  const [jobId, setJobId] = useState<string | null>(null);
  const job = useJob(jobId);

  const start = async () => {
    try {
      const { data } = await jobService.create({ type: "hello" });
      setJobId(data.job_id);
    } catch (err) {
      notify.fromError(err, "Could not start the test job");
    }
  };

  const isRunning =
    jobId !== null && job?.status !== "succeeded" && job?.status !== "failed";

  return (
    <div className="flex items-center gap-3 text-sm">
      <button
        onClick={() => void start()}
        disabled={isRunning}
        className="px-3 py-1.5 rounded-lg border border-dashed border-gray-400 text-gray-600 hover:bg-gray-100 disabled:opacity-50"
      >
        Run test job
      </button>
      {jobId && (
        <div className="flex items-center gap-2 text-gray-600">
          <div className="w-32 h-2 bg-gray-200 rounded overflow-hidden">
            <div
              className="h-full bg-[#1B5448] transition-all"
              style={{ width: `${job?.progress ?? 0}%` }}
            />
          </div>
          <span>
            {job?.status ?? "queued"}
            {job?.status === "succeeded" &&
              ` — ${String(job.result?.message ?? "")}`}
            {job?.status === "failed" && ` — ${job.error ?? ""}`}
          </span>
        </div>
      )}
    </div>
  );
}
