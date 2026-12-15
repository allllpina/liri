import type { Collaborator, CustomField, Task, TaskUpdate } from "../../types";

/** What the create/edit task forms let the user change. */
export interface TaskFormValues {
  name: string;
  description: string;
  status: Task["status"];
  priority: Task["priority"];
  tags: string[];
  assigneeIds: number[];
  timeSpent: string; // hours, kept as typed; only used when status is complete
  customFields: CustomField[];
}

export const EMPTY_TASK_VALUES: TaskFormValues = {
  name: "",
  description: "",
  status: "not_done",
  priority: null,
  tags: [],
  assigneeIds: [],
  timeSpent: "",
  customFields: [],
};

export function valuesFromTask(task: Task): TaskFormValues {
  return {
    name: task.name,
    description: task.description,
    status: task.status,
    priority: task.priority,
    tags: task.tags ?? [],
    assigneeIds: task.collaborators.map((c) => c.user_id),
    timeSpent: task.time_to_complete ? String(task.time_to_complete) : "",
    customFields: structuredClone(task.custom_fields),
  };
}

const sorted = <T>(items: T[]) => [...items].sort();

/** True when the form differs from the saved task. */
export function isTaskChanged(task: Task, v: TaskFormValues): boolean {
  const saved = valuesFromTask(task);
  return (
    v.name !== saved.name ||
    v.description !== saved.description ||
    v.status !== saved.status ||
    v.priority !== saved.priority ||
    (v.status === "complete" && v.timeSpent !== saved.timeSpent) ||
    JSON.stringify(sorted(v.tags)) !== JSON.stringify(sorted(saved.tags)) ||
    JSON.stringify(sorted(v.assigneeIds)) !==
      JSON.stringify(sorted(saved.assigneeIds)) ||
    JSON.stringify(v.customFields) !== JSON.stringify(saved.customFields)
  );
}

/** Project members picked in the form, as Collaborator objects. */
export function pickAssignees(
  members: Collaborator[],
  assigneeIds: number[],
): Collaborator[] {
  return members.filter((m) => assigneeIds.includes(m.user_id));
}

export function toTaskUpdate(
  v: TaskFormValues,
  members: Collaborator[],
): TaskUpdate {
  return {
    name: v.name,
    description: v.description,
    status: v.status,
    priority: v.priority,
    tags: v.tags,
    collaborators: pickAssignees(members, v.assigneeIds),
    custom_fields: v.customFields,
    time_to_complete: v.status === "complete" ? Number(v.timeSpent) : undefined,
  };
}
