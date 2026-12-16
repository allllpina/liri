import type { Collaborator } from "../../types";

interface Props {
  members: Collaborator[]; // everyone in the project
  selectedIds: number[];
  onChange: (ids: number[]) => void;
}

/** Toggle chips for assigning project members to a task. */
export default function AssigneePicker({
  members,
  selectedIds,
  onChange,
}: Props) {
  const toggle = (userId: number) =>
    onChange(
      selectedIds.includes(userId)
        ? selectedIds.filter((id) => id !== userId)
        : [...selectedIds, userId],
    );

  return (
    <div className="flex flex-wrap gap-2">
      {members.length === 0 && (
        <span className="text-xs text-gray-400">No members in project</span>
      )}
      {members.map((c) => (
        <button
          type="button"
          key={c.user_id}
          onClick={() => toggle(c.user_id)}
          className={`px-3 py-1 rounded-full text-xs font-medium border transition ${
            selectedIds.includes(c.user_id)
              ? "bg-[#1B5448] text-white border-[#1B5448]"
              : "bg-white text-gray-600 border-gray-300 hover:bg-gray-50"
          }`}
        >
          ID: {c.user_id} ({c.role})
        </button>
      ))}
    </div>
  );
}
