import { useState } from "react";
import { taskService } from "../../api/services";
import type { Collaborator } from "../../types";
import { EMPTY_TASK_VALUES, pickAssignees } from "../task/taskForm";
import type { TaskFormValues } from "../task/taskForm";
import TaskFormFields from "../task/TaskFormFields";
import { useNotify } from "../toast/notify";
import Modal from "./Modal";

interface Props {
  isOpen: boolean;
  onClose: () => void;
  onSuccess: () => void;
  boardId: string;
  projectCollaborators: Collaborator[]; // everyone in the project
}

export default function CreateTaskModal(props: Props) {
  return (
    <Modal
      isOpen={props.isOpen}
      onClose={props.onClose}
      title="New Task"
      maxWidth="max-w-2xl"
    >
      {/* Mounted only while open, so every opening starts with an empty form. */}
      <CreateTaskForm {...props} />
    </Modal>
  );
}

function CreateTaskForm({
  onClose,
  onSuccess,
  boardId,
  projectCollaborators,
}: Props) {
  const notify = useNotify();
  const [values, setValues] = useState<TaskFormValues>(EMPTY_TASK_VALUES);
  const [isSubmitting, setIsSubmitting] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setIsSubmitting(true);
    try {
      await taskService.create(boardId, {
        name: values.name,
        description: values.description,
        priority: values.priority,
        status: "not_done",
        tags: values.tags,
        collaborators: pickAssignees(projectCollaborators, values.assigneeIds),
        custom_fields: values.customFields,
      });
      onSuccess();
      onClose();
    } catch (err) {
      notify.fromError(err, "Failed to create task");
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <form onSubmit={handleSubmit} className="space-y-4">
      <TaskFormFields
        isNew
        values={values}
        onChange={(patch) => setValues((v) => ({ ...v, ...patch }))}
        members={projectCollaborators}
      />
      <div className="flex justify-end gap-3 pt-2">
        <button
          type="button"
          onClick={onClose}
          className="px-4 py-2 text-gray-600 hover:bg-gray-100 rounded-lg"
        >
          Cancel
        </button>
        <button
          type="submit"
          disabled={isSubmitting}
          className="px-4 py-2 bg-[#1B5448] text-white rounded-lg hover:opacity-90 font-medium disabled:opacity-50"
        >
          {isSubmitting ? "Creating..." : "Create Task"}
        </button>
      </div>
    </form>
  );
}
