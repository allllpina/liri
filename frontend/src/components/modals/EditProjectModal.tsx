import { projectService } from "../../api/services";
import type { Project, Role } from "../../types";
import ProjectFormModal from "./ProjectFormModal";

interface Props {
  isOpen: boolean;
  onClose: () => void;
  project: Project;
  onUpdate: (updatedProject: Project) => void;
  onDelete: () => void;
  role?: Role;
}

export default function EditProjectModal({
  isOpen,
  onClose,
  project,
  onUpdate,
  onDelete,
  role,
}: Props) {
  // Only the owner manages the team and can delete the project.
  const isOwner = role === "owner";

  return (
    <ProjectFormModal
      isOpen={isOpen}
      onClose={onClose}
      title="Project Settings"
      submitLabel="Save Changes"
      initial={{
        name: project.name,
        description: project.description || "",
        collaborators: project.collaborators || [],
      }}
      showTeam={isOwner}
      onSubmit={async ({ name, description, collaborators }) => {
        const { data } = await projectService.update(project.id, {
          name,
          description,
          ...(isOwner ? { collaborators } : {}),
        });
        onUpdate(data);
      }}
      onDelete={
        isOwner
          ? async () => {
              await projectService.delete(project.id);
              onDelete();
            }
          : undefined
      }
    />
  );
}
