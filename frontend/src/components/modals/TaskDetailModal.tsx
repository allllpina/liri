import { useCallback, useEffect, useState } from "react";
import { taskService } from "../../api/services";
import type { Collaborator, Task } from "../../types";
import DeleteControl from "../forms/DeleteControl";
import {
  EMPTY_TASK_VALUES,
  isTaskChanged,
  toTaskUpdate,
  valuesFromTask,
} from "../task/taskForm";
import type { TaskFormValues } from "../task/taskForm";
import TaskFormFields from "../task/TaskFormFields";
import TaskView from "../task/TaskView";
import { useNotify } from "../toast/notify";

interface Props {
  isOpen: boolean;
  onClose: () => void;
  taskId: string | null;
  onUpdate: () => void;
  projectCollaborators: Collaborator[];
  canEdit: boolean;
}

const STATUS_STYLE: Record<Task["status"], string> = {
  complete: "bg-green-100 text-green-700 border-green-200",
  in_progress: "bg-blue-100 text-blue-700 border-blue-200",
  not_done: "bg-gray-200 text-gray-700 border-gray-300",
};

export default function TaskDetailModal({
  isOpen,
  onClose,
  taskId,
  onUpdate,
  projectCollaborators,
  canEdit,
}: Props) {
  const notify = useNotify();
  const [task, setTask] = useState<Task | null>(null);
  const [isLoading, setIsLoading] = useState(false);
  const [isEditing, setIsEditing] = useState(false);
  const [values, setValues] = useState<TaskFormValues>(EMPTY_TASK_VALUES);

  const loadTask = useCallback(async () => {
    if (!taskId) return;
    setIsLoading(true);
    try {
      const { data } = await taskService.getOne(taskId);
      setTask(data);
      setValues(valuesFromTask(data));
    } catch (err) {
      notify.fromError(err, "Failed to load the task");
    } finally {
      setIsLoading(false);
    }
  }, [taskId, notify]);

  useEffect(() => {
    if (isOpen && taskId) {
      void loadTask();
      setIsEditing(false);
    }
  }, [isOpen, taskId, loadTask]);

  // Checkbox and dropdown values are saved as soon as they change.
  const saveFieldsLive = async (fields: Task["custom_fields"]) => {
    if (!canEdit || !task) return;
    setTask({ ...task, custom_fields: fields });
    try {
      await taskService.update(task.id, { custom_fields: fields });
      onUpdate();
    } catch (err) {
      notify.fromError(err, "Failed to update the task");
      void loadTask();
    }
  };

  const toggleCheckbox = (idx: number) => {
    if (!task) return;
    const fields = structuredClone(task.custom_fields);
    const field = fields[idx];
    if (field.type !== "checkbox") return;
    field.checked = !field.checked;
    void saveFieldsLive(fields);
  };

  const selectOption = (idx: number, optionIndex: number) => {
    if (!task) return;
    const fields = structuredClone(task.custom_fields);
    const field = fields[idx];
    if (field.type !== "dropdown") return;
    field.index_of_selected = optionIndex;
    void saveFieldsLive(fields);
  };

  const handleSave = async () => {
    if (!task) return;
    try {
      await taskService.update(
        task.id,
        toTaskUpdate(values, projectCollaborators),
      );
      setIsEditing(false);
      void loadTask();
      onUpdate();
    } catch (err) {
      notify.fromError(err, "Failed to update task");
    }
  };

  const handleDelete = async () => {
    if (!task) return;
    try {
      await taskService.delete(task.id);
      onUpdate();
      onClose();
    } catch (err) {
      notify.fromError(err, "Failed to delete the task");
    }
  };

  const cancelEditing = () => {
    setIsEditing(false);
    if (task) setValues(valuesFromTask(task));
  };

  if (!isOpen) return null;

  const isChanged = task ? isTaskChanged(task, values) : false;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
      <div
        className="absolute inset-0 bg-black/60 backdrop-blur-sm"
        onClick={onClose}
      />

      <div
        role="dialog"
        aria-modal="true"
        className="relative bg-white rounded-xl shadow-2xl w-full max-w-3xl min-h-[50vh] max-h-[90vh] flex flex-col overflow-hidden"
      >
        <div className="flex justify-between items-center p-4 border-b bg-gray-50">
          {task && (
            <span
              className={`text-xs px-2 py-1 rounded border font-bold uppercase tracking-wider ${STATUS_STYLE[task.status]}`}
            >
              {task.status.replace("_", " ")}
            </span>
          )}

          <div className="flex gap-3 items-center ml-auto">
            {canEdit && task && !isEditing && (
              <>
                <button
                  onClick={() => setIsEditing(true)}
                  className="px-4 py-1.5 bg-gray-100 border border-gray-300 text-gray-700 font-bold rounded-lg border-b-4 hover:bg-gray-200 active:border-b-2 active:translate-y-[2px] transition-all text-sm"
                >
                  Edit Task
                </button>
                <DeleteControl entityName="task" onConfirm={handleDelete} />
              </>
            )}
            {isEditing && (
              <>
                <button
                  onClick={cancelEditing}
                  className="px-4 py-1.5 text-gray-600 hover:bg-gray-100 rounded-lg text-sm font-medium transition"
                >
                  Cancel
                </button>
                <button
                  onClick={() => void handleSave()}
                  disabled={!isChanged}
                  className={`px-4 py-1.5 font-bold rounded-lg border-b-4 transition-all text-sm ${isChanged ? "bg-[#1B5448] text-white border-[#143d34] hover:bg-[#154238] active:border-b-0 active:translate-y-[4px]" : "bg-gray-200 text-gray-400 border-gray-300 cursor-not-allowed"}`}
                >
                  Save Changes
                </button>
              </>
            )}
            <div className="w-px h-6 bg-gray-300 mx-1 self-center" />
            <button
              aria-label="Close"
              onClick={onClose}
              className="text-gray-400 hover:text-gray-600 px-2 text-xl font-bold"
            >
              ✕
            </button>
          </div>
        </div>

        <div className="p-8 overflow-y-auto flex-1 custom-scrollbar">
          {isLoading || !task ? (
            <div className="flex justify-center py-10">
              <div className="animate-spin h-8 w-8 border-2 border-[#1B5448] rounded-full border-t-transparent" />
            </div>
          ) : isEditing ? (
            <TaskFormFields
              values={values}
              onChange={(patch) => setValues((v) => ({ ...v, ...patch }))}
              members={projectCollaborators}
            />
          ) : (
            <TaskView
              task={task}
              canEdit={canEdit}
              onToggleCheckbox={toggleCheckbox}
              onSelectOption={selectOption}
            />
          )}
        </div>
      </div>
    </div>
  );
}
