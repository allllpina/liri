import { projectService } from "../../api/services";
import ProjectFormModal from "./ProjectFormModal";

interface Props {
  isOpen: boolean;
  onClose: () => void;
  onSuccess: () => void;
}

export default function CreateProjectModal({
  isOpen,
  onClose,
  onSuccess,
}: Props) {
  return (
    <ProjectFormModal
      isOpen={isOpen}
      onClose={onClose}
      title="New Project"
      submitLabel="Create Project"
      onSubmit={async (values) => {
        await projectService.create(values);
        onSuccess();
      }}
    />
  );
}
