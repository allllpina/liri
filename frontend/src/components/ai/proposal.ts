import type { PrioritizationProposal } from "../../types";

const PRIORITIES = ["low", "medium", "high"];

function isItem(value: unknown): boolean {
  if (typeof value !== "object" || value === null) return false;
  const item = value as Record<string, unknown>;
  return (
    typeof item.task_id === "string" &&
    typeof item.task_name === "string" &&
    typeof item.reason === "string" &&
    typeof item.priority === "string" &&
    PRIORITIES.includes(item.priority)
  );
}

/** The result of a "prioritize" job, or null if it is not one (or is malformed).
 *  Checked here because the result arrives as untyped JSON. */
export function asPrioritizationProposal(
  result: Record<string, unknown> | null,
): PrioritizationProposal | null {
  if (!result || result.kind !== "prioritization") return null;
  const { items, skipped_task_ids } = result;
  if (!Array.isArray(items) || !items.every(isItem)) return null;
  if (!Array.isArray(skipped_task_ids)) return null;
  return result as unknown as PrioritizationProposal;
}
