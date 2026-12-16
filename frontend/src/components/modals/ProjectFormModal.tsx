import { useState } from "react";
import type { Collaborator } from "../../types";
import DeleteControl from "../forms/DeleteControl";
import TeamEditor from "../forms/TeamEditor";
import { useNotify } from "../toast/notify";
import Modal from "./Modal";

export interface ProjectValues {
  name: string;
  description: string;
  collaborators: Collaborator[];
}

interface Props {
  isOpen: boolean;
  onClose: () => void;
  title: string; // "New Project"
  submitLabel: string; // "Create Project"
  initial?: ProjectValues; // present when editing
  showTeam?: boolean; // the team section is visible (owners only)
  onSubmit: (values: ProjectValues) => Promise<void>;
  onDelete?: () => Promise<void>; // present = the delete button is shown
}

const EMPTY: ProjectValues = { name: "", description: "", collaborators: [] };

export default function ProjectFormModal(props: Props) {
  return (
    <Modal
      isOpen={props.isOpen}
      onClose={props.onClose}
      title={props.title}
      maxWidth="max-w-lg"
    >
      {/* Mounted only while open, so every opening starts from `initial`. */}
      <ProjectForm {...props} />
    </Modal>
  );
}

function ProjectForm({
  onClose,
  submitLabel,
  initial = EMPTY,
  showTeam = true,
  onSubmit,
  onDelete,
}: Props) {
  const notify = useNotify();
  const [name, setName] = useState(initial.name);
  const [description, setDescription] = useState(initial.description);
  const [collaborators, setCollaborators] = useState(initial.collaborators);
  const [isSubmitting, setIsSubmitting] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setIsSubmitting(true);
    try {
      await onSubmit({ name, description, collaborators });
      onClose();
    } catch (err) {
      notify.fromError(err, "Failed to save the project");
    } finally {
      setIsSubmitting(false);
    }
  };

  const handleDelete = async () => {
    try {
      await onDelete?.();
      onClose();
    } catch (err) {
      notify.fromError(err, "Failed to delete the project");
    }
  };

  return (
    <form onSubmit={handleSubmit} className="space-y-4">
      <div>
        <label className="block text-xs font-bold text-gray-500 uppercase mb-1">
          Project Name
        </label>
        <input
          required
          className="w-full px-3 py-2 border rounded-lg focus:ring-[#1B5448] outline-none font-medium"
          value={name}
          onChange={(e) => setName(e.target.value)}
        />
      </div>
      <div>
        <label className="block text-xs font-bold text-gray-500 uppercase mb-1">
          Description
        </label>
        <textarea
          className="w-full px-3 py-2 border rounded-lg focus:ring-[#1B5448] outline-none resize-none h-24 text-sm"
          value={description}
          onChange={(e) => setDescription(e.target.value)}
        />
      </div>

      {showTeam && (
        <TeamEditor
          collaborators={collaborators}
          onChange={setCollaborators}
        />
      )}

      <div
        className={`pt-4 flex items-center ${onDelete ? "border-t justify-between" : "justify-end"}`}
      >
        {onDelete && <DeleteControl entityName="project" onConfirm={handleDelete} />}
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
  );
}
