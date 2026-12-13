// src/components/modals/CreateBoardModal.tsx
import { boardService } from "../../api/services";
import EntityFormModal from "./EntityFormModal";

interface Props {
  isOpen: boolean;
  onClose: () => void;
  onSuccess: () => void;
  pageId: string;
}

export default function CreateBoardModal({
  isOpen,
  onClose,
  onSuccess,
  pageId,
}: Props) {
  return (
    <EntityFormModal
      isOpen={isOpen}
      onClose={onClose}
      title="New Board"
      submitLabel="Create Board"
      entityName="board"
      onSubmit={async (values) => {
        await boardService.create(pageId, values);
        onSuccess();
      }}
    />
  );
}
