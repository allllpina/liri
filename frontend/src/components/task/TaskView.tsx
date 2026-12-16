import type { Task } from "../../types";

interface Props {
  task: Task;
  canEdit: boolean;
  onToggleCheckbox: (index: number) => void;
  onSelectOption: (index: number, optionIndex: number) => void;
}

const sectionTitle =
  "text-sm font-bold text-gray-500 uppercase tracking-wider mb-2";
const fieldLabel = "text-[10px] text-gray-400 uppercase font-bold block mb-1";

const PRIORITY_STYLE = {
  high: "bg-red-100 text-red-700",
  medium: "bg-yellow-100 text-yellow-700",
  low: "bg-green-100 text-green-700",
} as const;

/** Read-only view of a task; checkboxes and dropdowns still work live. */
export default function TaskView({
  task,
  canEdit,
  onToggleCheckbox,
  onSelectOption,
}: Props) {
  return (
    <div className="grid grid-cols-1 md:grid-cols-3 gap-8">
      <div className="md:col-span-2 space-y-6">
        <h1 className="text-2xl font-bold text-gray-900 font-['Montserrat']">
          {task.name}
        </h1>

        <div>
          <h3 className={sectionTitle}>Description</h3>
          <p className="text-gray-700 whitespace-pre-wrap leading-relaxed">
            {task.description || (
              <span className="text-gray-400 italic">
                No description provided.
              </span>
            )}
          </p>
        </div>

        {task.tags?.length > 0 && (
          <div>
            <h3 className={sectionTitle}>Tags</h3>
            <div className="flex flex-wrap gap-2">
              {task.tags.map((tag) => (
                <span
                  key={tag}
                  className="bg-blue-50 text-blue-700 px-2 py-1 rounded text-xs border border-blue-100"
                >
                  #{tag}
                </span>
              ))}
            </div>
          </div>
        )}

        {task.custom_fields.length > 0 && (
          <div>
            <h3 className={sectionTitle}>Details</h3>
            <div className="space-y-2">
              {task.custom_fields.map((field, idx) => (
                <div
                  key={idx}
                  className="flex items-center gap-3 p-3 bg-gray-50 rounded-lg border border-gray-100"
                >
                  {field.type === "checkbox" && (
                    <label className="flex items-center gap-3 cursor-pointer w-full select-none">
                      <input
                        type="checkbox"
                        checked={field.checked}
                        disabled={!canEdit}
                        onChange={() => onToggleCheckbox(idx)}
                        className="h-5 w-5 accent-[#1B5448]"
                      />
                      <span
                        className={`text-sm ${field.checked ? "line-through text-gray-400" : "text-gray-700 font-medium"}`}
                      >
                        {field.text}
                      </span>
                    </label>
                  )}
                  {field.type === "text" && (
                    <div className="w-full">
                      <span className={fieldLabel}>Text Note</span>
                      <div className="text-sm text-gray-800 bg-white p-2 rounded border border-gray-200">
                        {field.text}
                      </div>
                    </div>
                  )}
                  {field.type === "deadline_date" && (
                    <div className="w-full">
                      <span className={fieldLabel}>Deadline</span>
                      <div
                        className={`text-sm font-medium ${field.is_expired ? "text-red-600" : "text-gray-700"}`}
                      >
                        🗓 {new Date(field.date).toLocaleDateString()}
                        {field.is_expired && " (Expired)"}
                      </div>
                    </div>
                  )}
                  {field.type === "dropdown" && (
                    <div className="w-full">
                      <span className={fieldLabel}>Select Option</span>
                      <select
                        disabled={!canEdit}
                        className="w-full border-gray-300 rounded-md text-sm shadow-sm py-1.5"
                        value={field.index_of_selected}
                        onChange={(e) =>
                          onSelectOption(idx, Number(e.target.value))
                        }
                      >
                        {field.elements.map((el, i) => (
                          <option key={i} value={i}>
                            {el}
                          </option>
                        ))}
                      </select>
                    </div>
                  )}
                </div>
              ))}
            </div>
          </div>
        )}
      </div>

      <div className="space-y-6">
        <div className="p-4 bg-gray-50 rounded-lg border border-gray-200">
          <h3 className="text-xs font-bold text-gray-500 uppercase mb-3">
            Properties
          </h3>
          <div className="space-y-3 text-sm">
            <div className="flex justify-between items-center">
              <span className="text-gray-500">Priority</span>
              <span
                className={`font-medium px-2 py-0.5 rounded text-xs uppercase ${
                  task.priority
                    ? PRIORITY_STYLE[task.priority]
                    : PRIORITY_STYLE.low
                }`}
              >
                {task.priority ?? "None"}
              </span>
            </div>
            {task.cost != null && (
              <div className="flex justify-between">
                <span className="text-gray-500">Cost</span>
                <span className="font-medium text-green-700">${task.cost}</span>
              </div>
            )}
            {task.time_to_complete && (
              <div className="flex justify-between">
                <span className="text-gray-500">Time Spent</span>
                <span className="font-medium text-gray-800">
                  {task.time_to_complete}h
                </span>
              </div>
            )}
            <div className="flex justify-between">
              <span className="text-gray-500">ID</span>
              <span className="font-mono text-xs text-gray-400">
                {task.id.slice(-4)}
              </span>
            </div>
          </div>
        </div>

        <div>
          <h3 className="text-xs font-bold text-gray-500 uppercase mb-3">
            Collaborators
          </h3>
          <div className="flex flex-wrap gap-2">
            {task.collaborators.length > 0 ? (
              task.collaborators.map((c) => (
                <div
                  key={c.user_id}
                  className="text-xs bg-white text-gray-700 px-2 py-1 rounded border shadow-sm flex items-center gap-1"
                >
                  <span className="w-4 h-4 rounded-full bg-gray-200 flex items-center justify-center text-[8px] font-bold">
                    {c.user_id}
                  </span>
                  {c.role}
                </div>
              ))
            ) : (
              <span className="text-sm text-gray-400 italic">Unassigned</span>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
