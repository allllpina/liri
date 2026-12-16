import type { Collaborator, Task } from "../../types";
import AssigneePicker from "../forms/AssigneePicker";
import CustomFieldsEditor from "../forms/CustomFieldsEditor";
import TagInput from "../forms/TagInput";
import type { TaskFormValues } from "./taskForm";

interface Props {
  values: TaskFormValues;
  onChange: (patch: Partial<TaskFormValues>) => void;
  members: Collaborator[];
  /** A new task: no status/time fields, custom fields can be added. */
  isNew?: boolean;
}

const labelClass = "block text-xs font-bold text-gray-500 uppercase mb-1";

/** The fields shared by the "new task" and "edit task" forms. */
export default function TaskFormFields({
  values,
  onChange,
  members,
  isNew = false,
}: Props) {
  return (
    <div className="space-y-5">
      <div className="grid grid-cols-2 gap-4">
        <div className="col-span-2">
          <label className={labelClass}>Title</label>
          <input
            required
            className="w-full border p-2 rounded-lg focus:ring-[#1B5448] outline-none font-bold text-gray-800"
            value={values.name}
            onChange={(e) => onChange({ name: e.target.value })}
          />
        </div>

        {!isNew && (
          <div>
            <label className={labelClass}>Status</label>
            <select
              className="border p-2 rounded-lg w-full bg-white"
              value={values.status}
              onChange={(e) =>
                onChange({ status: e.target.value as Task["status"] })
              }
            >
              <option value="not_done">Not Done</option>
              <option value="in_progress">In Progress</option>
              <option value="complete">Complete</option>
            </select>
          </div>
        )}

        <div className={isNew ? "col-span-2" : undefined}>
          <label className={labelClass}>Priority</label>
          <select
            className="border p-2 rounded-lg w-full bg-white"
            value={values.priority ?? ""}
            onChange={(e) =>
              onChange({ priority: (e.target.value || null) as Task["priority"] })
            }
          >
            <option value="">None</option>
            <option value="low">Low</option>
            <option value="medium">Medium</option>
            <option value="high">High</option>
          </select>
        </div>

        {!isNew && values.status === "complete" && (
          <div className="col-span-2 bg-green-50 p-3 rounded border border-green-200">
            <label className="block text-xs font-bold text-green-800 uppercase mb-1">
              Time Spent (Hours) *
            </label>
            <input
              type="number"
              min="0"
              placeholder="e.g. 5.5"
              className="w-full border p-2 rounded focus:ring-green-600 outline-none font-medium"
              value={values.timeSpent}
              onChange={(e) => onChange({ timeSpent: e.target.value })}
            />
          </div>
        )}
      </div>

      <div>
        <label className={labelClass}>Description</label>
        <textarea
          className="w-full border p-2 rounded-lg focus:ring-[#1B5448] outline-none h-28 text-sm resize-none"
          value={values.description}
          onChange={(e) => onChange({ description: e.target.value })}
        />
      </div>

      <div>
        <label className={labelClass}>Tags</label>
        <TagInput tags={values.tags} onChange={(tags) => onChange({ tags })} />
      </div>

      <div>
        <label className={`${labelClass} mb-2`}>Assign Team Members</label>
        <AssigneePicker
          members={members}
          selectedIds={values.assigneeIds}
          onChange={(assigneeIds) => onChange({ assigneeIds })}
        />
      </div>

      <CustomFieldsEditor
        fields={values.customFields}
        onChange={(customFields) => onChange({ customFields })}
        canAdd={isNew}
      />
    </div>
  );
}
