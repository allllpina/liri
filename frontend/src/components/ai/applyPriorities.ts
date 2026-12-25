import type { taskService } from "../../api/services";
import type { PriorityProposalItem } from "../../types";

export interface ApplySummary {
  applied: number;
  /** Skipped: someone set a priority on the task while the proposal was open. */
  alreadySet: number;
  /** The task could not be read or updated (for example, it was deleted). */
  failed: number;
}

type Tasks = Pick<typeof taskService, "getOne" | "update">;

/** Writes the chosen priorities to their tasks, one at a time.
 *
 *  A priority set by a person always wins over the AI's: the task is read just
 *  before it is written, and left alone if it has a priority by now. Never
 *  throws; what went wrong is counted in the summary. */
export async function applyPriorities(
  items: PriorityProposalItem[],
  tasks: Tasks,
  onProgress?: (done: number, total: number) => void,
): Promise<ApplySummary> {
  const summary: ApplySummary = { applied: 0, alreadySet: 0, failed: 0 };
  for (const [index, item] of items.entries()) {
    try {
      const { data: task } = await tasks.getOne(item.task_id);
      if (task.priority !== null) {
        summary.alreadySet += 1;
      } else {
        await tasks.update(item.task_id, { priority: item.priority });
        summary.applied += 1;
      }
    } catch {
      summary.failed += 1;
    }
    onProgress?.(index + 1, items.length);
  }
  return summary;
}
