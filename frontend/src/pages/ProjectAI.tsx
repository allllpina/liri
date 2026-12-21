import { useState } from "react";
import { useParams } from "react-router-dom";
import { jobService } from "../api/services";
import AIIcon from "../components/icons/AIIcon";
import ProposalReview from "../components/ai/ProposalReview";
import { asPrioritizationProposal } from "../components/ai/proposal";
import { useNotify } from "../components/toast/notify";
import { useJob } from "../hooks/useJob";

function Card({ children }: { children: React.ReactNode }) {
  return (
    <div className="bg-white p-6 rounded-xl shadow-sm border border-gray-200">
      {children}
    </div>
  );
}

const PRIMARY_BUTTON =
  "px-4 py-2 rounded-lg bg-[#1B5448] text-white hover:opacity-90 disabled:opacity-50";

function ProjectAnalysis({ projectId }: { projectId: string }) {
  const notify = useNotify();
  const [jobId, setJobId] = useState<string | null>(null);
  const [starting, setStarting] = useState(false);
  const job = useJob(jobId);

  const start = async () => {
    setStarting(true);
    try {
      const { data } = await jobService.create({
        type: "prioritize",
        project_id: projectId,
      });
      setJobId(data.job_id);
    } catch (err) {
      notify.fromError(err, "Could not start the analysis");
    } finally {
      setStarting(false);
    }
  };

  const isFinished = job?.status === "succeeded" || job?.status === "failed";
  const isRunning = starting || (jobId !== null && !isFinished);
  const proposal =
    job?.status === "succeeded" ? asPrioritizationProposal(job.result) : null;

  let body: React.ReactNode;
  if (proposal) {
    body = (
      <ProposalReview
        key={job?.id}
        proposal={proposal}
        onRunAgain={() => setJobId(null)}
      />
    );
  } else if (jobId !== null && isRunning) {
    body = (
      <Card>
        <div className="flex items-center gap-3 text-[#1B5448]">
          <AIIcon className="w-8 h-8 animate-pulse" />
          <span className="font-medium">
            {job?.status === "running"
              ? `Analyzing… ${job.progress}%`
              : "Waiting for the analysis to start…"}
          </span>
        </div>
        <div className="mt-4 h-2 bg-gray-200 rounded overflow-hidden">
          <div
            className="h-full bg-[#1B5448] transition-all"
            style={{ width: `${job?.progress ?? 0}%` }}
          />
        </div>
      </Card>
    );
  } else if (job?.status === "failed" || job?.status === "succeeded") {
    // Failed, or finished with a result this page cannot read.
    body = (
      <Card>
        <p className="text-red-600 mb-4">
          {job.status === "failed"
            ? (job.error ?? "The analysis failed.")
            : "The analysis result could not be read."}
        </p>
        <button
          onClick={() => void start()}
          disabled={starting}
          className={PRIMARY_BUTTON}
        >
          Try again
        </button>
      </Card>
    );
  } else {
    body = (
      <Card>
        <p className="text-gray-700 mb-2">
          The AI suggests a priority for every task that has none. You review
          the suggestions and apply the ones you accept; priorities you have
          already set are never changed.
        </p>
        <p className="text-xs text-gray-400 mb-4">
          Task names, descriptions, tags, deadlines and assignee roles are sent
          to an external AI provider. Hourly rates, costs and people are not.
        </p>
        <button
          onClick={() => void start()}
          disabled={starting}
          className={PRIMARY_BUTTON}
        >
          Analyze project
        </button>
      </Card>
    );
  }

  return (
    <div className="h-full overflow-y-auto custom-scrollbar bg-[#F9FAFB] p-8">
      <div className="flex items-center gap-3 mb-8">
        <AIIcon className="w-10 h-10" />
        <div>
          <h1 className="text-2xl font-bold text-gray-800 font-['Montserrat']">
            AI Prioritization
          </h1>
          <p className="text-sm text-gray-500">
            Suggested priorities for tasks that have none
          </p>
        </div>
      </div>
      <div className="max-w-3xl">{body}</div>
    </div>
  );
}

export default function ProjectAI() {
  const { projectId } = useParams<{ projectId: string }>();
  if (!projectId) return null;
  // Keyed by project: switching projects must not show another project's analysis.
  return <ProjectAnalysis key={projectId} projectId={projectId} />;
}
