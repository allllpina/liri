import { useState } from "react";

interface Props {
  entityName: string; // "page": shown in the label
  onConfirm: () => void | Promise<void>;
}

/** "Delete X" button that asks for a yes/no confirmation in place. */
export default function DeleteControl({ entityName, onConfirm }: Props) {
  const [confirming, setConfirming] = useState(false);

  if (confirming) {
    return (
      <div className="flex items-center gap-2 bg-red-50 px-2 py-1 rounded border border-red-100">
        <span className="text-xs text-red-600 font-bold">
          Delete {entityName}?
        </span>
        <button
          type="button"
          onClick={() => void onConfirm()}
          className="text-xs bg-red-600 text-white px-2 py-1 rounded hover:bg-red-700 font-bold"
        >
          Yes
        </button>
        <button
          type="button"
          onClick={() => setConfirming(false)}
          className="text-xs bg-gray-200 text-gray-700 px-2 py-1 rounded hover:bg-gray-300"
        >
          No
        </button>
      </div>
    );
  }

  return (
    <button
      type="button"
      onClick={() => setConfirming(true)}
      className="text-sm text-red-500 hover:text-red-700 font-medium px-2 py-1 rounded hover:bg-red-50 border border-transparent hover:border-red-100"
    >
      Delete {entityName}
    </button>
  );
}
