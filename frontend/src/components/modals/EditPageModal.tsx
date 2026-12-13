import { pageService } from "../../api/services";
import type { Page } from "../../types";
import EntityFormModal from "./EntityFormModal";

interface Props {
  isOpen: boolean;
  onClose: () => void;
  page: Page;
  onUpdate: () => void;
  onDelete: () => void;
}

export default function EditPageModal({
  isOpen,
  onClose,
  page,
  onUpdate,
  onDelete,
}: Props) {
  return (
    <EntityFormModal
      isOpen={isOpen}
      onClose={onClose}
      title="Edit Page"
      submitLabel="Save Changes"
      entityName="page"
      initial={{ name: page.name, description: page.description || "" }}
      onSubmit={async (values) => {
        await pageService.update(page.id, values);
        onUpdate();
      }}
      onDelete={async () => {
        await pageService.delete(page.id);
        onDelete();
      }}
    />
  );
}
