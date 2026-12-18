import { useEffect, useState } from "react";
import { jobService } from "../api/services";
import { useJobEvents } from "../context/jobEvents";
import type { Job } from "../types";

const FINISHED: Job["status"][] = ["succeeded", "failed"];

/** The job as the server has it now, or null if it could not be loaded. */
const fetchJob = (id: string) =>
  jobService
    .get(id)
    .then((response) => response.data)
    .catch(() => null);

/** Follows one job: loads it, then keeps status and progress live from the user
 *  socket. The result is not in the events, so it is loaded when the job finishes.
 *  Loading first also covers events missed while the socket was reconnecting. */
export function useJob(jobId: string | null): Job | null {
  // The job carries its own id, so a job of an earlier id is never shown.
  const [loaded, setLoaded] = useState<Job | null>(null);

  useEffect(() => {
    if (!jobId) return;
    let cancelled = false; // a late answer for an old id must not overwrite a new one
    void fetchJob(jobId).then((job) => {
      if (!cancelled && job) setLoaded(job);
    });
    return () => {
      cancelled = true;
    };
  }, [jobId]);

  useJobEvents((event) => {
    if (event.job_id !== jobId) return;
    setLoaded((current) =>
      current && current.id === jobId
        ? {
            ...current,
            status: event.status,
            progress: event.progress,
            error: event.error,
          }
        : current,
    );
    if (FINISHED.includes(event.status)) {
      void fetchJob(event.job_id).then((job) => job && setLoaded(job));
    }
  });

  return jobId && loaded?.id === jobId ? loaded : null;
}
