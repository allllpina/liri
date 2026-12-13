import { useEffect, useState } from "react";
import { useNotify } from "../toast/notify";
import Modal from "./Modal";

export interface EntityValues {
  name: string;
  description: string;
}

interface Props {
  isOpen: boolean;
  onClose: () => void;
  title: string; // "New Page"
  submitLabel: string; // "Create Page"
  entityName: string; // "page": used in messages
  initial?: EntityValues; // present when editing
  onSubmit: (values: EntityValues) => Promise<void>;
  onDelete?: () => Promise<void>; // present = the delete section is shown
}

export default function EntityFormModal({
  isOpen,
  onClose,
  title,
  submitLabel,
  entityName,
  initial,
  onSubmit,
  onDelete,
}: Props) {
  const notify = useNotify();
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [confirmingDelete, setConfirmingDelete] = useState(false);

  // Start from the current values every time the dialog opens.
  useEffect(() => {
    if (isOpen) {
      setName(initial?.name ?? "");
      setDescription(initial?.description ?? "");
      setConfirmingDelete(false);
    }
  }, [isOpen, initial?.name, initial?.description]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setIsSubmitting(true);
    try {
      await onSubmit({ name, description });
      onClose();
    } catch (err) {
      notify.fromError(err, `Failed to save the ${entityName}`);
    } finally {
      setIsSubmitting(false);
    }
  };

  const handleDelete = async () => {
    try {
      await onDelete?.();
      onClose();
    } catch (err) {
      notify.fromError(err, `Failed to delete the ${entityName}`);
    }
  };

  return (
    <Modal isOpen={isOpen} onClose={onClose} title={title}>
      <form onSubmit={handleSubmit} className="space-y-4">
        <div>
          <label className="block text-sm font-medium text-gray-700">
            Name
          </label>
          <input
            required
            className="w-full px-3 py-2 border rounded-lg focus:ring-[#1B5448] outline-none"
            value={name}
            onChange={(e) => setName(e.target.value)}
          />
        </div>
        <div>
          <label className="block text-sm font-medium text-gray-700">
            Description
          </label>
          <textarea
            className="w-full px-3 py-2 border rounded-lg focus:ring-[#1B5448] outline-none resize-none h-24 text-sm"
            value={description}
            onChange={(e) => setDescription(e.target.value)}
          />
        </div>

        <div
          className={`pt-2 flex items-center ${onDelete ? "border-t justify-between" : "justify-end"}`}
        >
          {onDelete &&
            (confirmingDelete ? (
              <div className="flex items-center gap-2 bg-red-50 px-2 py-1 rounded border border-red-100">
                <span className="text-xs text-red-600 font-bold">
                  Delete {entityName}?
                </span>
                <button
                  type="button"
                  onClick={handleDelete}
                  className="text-xs bg-red-600 text-white px-2 py-1 rounded hover:bg-red-700 font-bold"
                >
                  Yes
                </button>
                <button
                  type="button"
                  onClick={() => setConfirmingDelete(false)}
                  className="text-xs bg-gray-200 text-gray-700 px-2 py-1 rounded hover:bg-gray-300"
                >
                  No
                </button>
              </div>
            ) : (
              <button
                type="button"
                onClick={() => setConfirmingDelete(true)}
                className="text-sm text-red-500 hover:text-red-700 font-medium px-2 py-1 rounded hover:bg-red-50 border border-transparent hover:border-red-100"
              >
                Delete {entityName}
              </button>
            ))}

          <div className="flex gap-2">
            <button
              type="button"
              onClick={onClose}
              className="px-3 py-1.5 text-gray-600 hover:bg-gray-100 rounded-lg text-sm font-medium"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={isSubmitting}
              className="px-3 py-1.5 bg-[#1B5448] text-white rounded-lg hover:opacity-90 font-medium text-sm disabled:opacity-50"
            >
              {isSubmitting ? "Saving..." : submitLabel}
            </button>
          </div>
        </div>
      </form>
    </Modal>
  );
}
