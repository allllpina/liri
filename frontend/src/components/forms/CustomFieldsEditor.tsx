import { useState } from "react";
import type { CustomField } from "../../types";

type FieldType = CustomField["type"];

interface Props {
  fields: CustomField[];
  onChange: (fields: CustomField[]) => void;
  /** Show the "add field" bar and let the dropdown options be edited. */
  canAdd?: boolean;
}

function newField(type: FieldType): CustomField {
  switch (type) {
    case "text":
      return { type: "text", text: "" };
    case "checkbox":
      return { type: "checkbox", checked: false, text: "New Checkbox" };
    case "deadline_date":
      return {
        type: "deadline_date",
        date: new Date().toISOString(),
        is_expired: false,
      };
    case "dropdown":
      return {
        type: "dropdown",
        elements: ["Option 1", "Option 2"],
        index_of_selected: 0,
      };
  }
}

/** Edits the custom fields of a task: values always, structure when canAdd. */
export default function CustomFieldsEditor({
  fields,
  onChange,
  canAdd = false,
}: Props) {
  const [typeToAdd, setTypeToAdd] = useState<FieldType>("text");

  const update = (index: number, field: CustomField) =>
    onChange(fields.map((f, i) => (i === index ? field : f)));
  const remove = (index: number) =>
    onChange(fields.filter((_, i) => i !== index));

  if (!canAdd && fields.length === 0) return null;

  return (
    <div className="bg-gray-50 p-3 rounded-lg border border-gray-200">
      <div className="flex justify-between items-center mb-2">
        <h3 className="text-sm font-bold text-gray-700">Custom Fields</h3>
        {canAdd && (
          <div className="flex gap-2">
            <select
              className="text-xs border rounded p-1"
              value={typeToAdd}
              onChange={(e) => setTypeToAdd(e.target.value as FieldType)}
            >
              <option value="text">Text</option>
              <option value="checkbox">Checkbox</option>
              <option value="deadline_date">Deadline</option>
              <option value="dropdown">Dropdown</option>
            </select>
            <button
              type="button"
              onClick={() => onChange([...fields, newField(typeToAdd)])}
              className="text-xs bg-gray-200 hover:bg-gray-300 px-2 py-1 rounded"
            >
              + Add Field
            </button>
          </div>
        )}
      </div>

      <div className="space-y-2">
        {fields.map((field, idx) => (
          <div
            key={idx}
            className="flex items-center gap-2 bg-white p-2 rounded border border-gray-200"
          >
            {field.type === "text" && (
              <input
                className="flex-1 text-sm border-b outline-none py-1"
                placeholder="Text value"
                value={field.text}
                onChange={(e) => update(idx, { ...field, text: e.target.value })}
              />
            )}

            {field.type === "checkbox" && (
              <div className="flex items-center gap-2 flex-1">
                <input
                  type="checkbox"
                  className="h-4 w-4 accent-[#1B5448]"
                  checked={field.checked}
                  onChange={(e) =>
                    update(idx, { ...field, checked: e.target.checked })
                  }
                />
                <input
                  className="flex-1 text-sm border-b outline-none py-1"
                  placeholder="Label text"
                  value={field.text}
                  onChange={(e) =>
                    update(idx, { ...field, text: e.target.value })
                  }
                />
              </div>
            )}

            {field.type === "deadline_date" && (
              <input
                type="date"
                className="flex-1 border rounded p-1 text-sm"
                value={field.date ? field.date.split("T")[0] : ""}
                onChange={(e) =>
                  update(idx, {
                    ...field,
                    date: e.target.value
                      ? new Date(e.target.value).toISOString()
                      : field.date,
                  })
                }
              />
            )}

            {field.type === "dropdown" && (
              <div className="flex-1 space-y-1">
                {canAdd && (
                  <input
                    className="w-full text-xs border-b outline-none py-1"
                    placeholder="Options (comma separated)"
                    value={field.elements.join(",")}
                    onChange={(e) => {
                      const elements = e.target.value.split(",");
                      update(idx, {
                        ...field,
                        elements,
                        index_of_selected: Math.min(
                          field.index_of_selected,
                          Math.max(elements.length - 1, 0),
                        ),
                      });
                    }}
                  />
                )}
                <select
                  className="w-full border rounded p-1 text-sm bg-white"
                  value={field.index_of_selected}
                  onChange={(e) =>
                    update(idx, {
                      ...field,
                      index_of_selected: Number(e.target.value),
                    })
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

            <button
              type="button"
              aria-label="Remove field"
              onClick={() => remove(idx)}
              className="text-gray-400 hover:text-red-500 text-xs px-2"
            >
              ✕
            </button>
          </div>
        ))}
      </div>
    </div>
  );
}
