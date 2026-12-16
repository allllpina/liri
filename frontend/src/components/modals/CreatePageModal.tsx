import { pageService } from "../../api/services";
import EntityFormModal from "./EntityFormModal";

interface Props {
  isOpen: boolean;
  onClose: () => void;
  onSuccess: () => void;
  projectId: string;
}

export default function CreatePageModal({
  isOpen,
  onClose,
  onSuccess,
  projectId,
}: Props) {
  return (
    <EntityFormModal
      isOpen={isOpen}
      onClose={onClose}
      title="New Page"
      submitLabel="Create Page"
      entityName="page"
      onSubmit={async (values) => {
        await pageService.create(projectId, values);
        onSuccess();
      }}
    />
  );
}
