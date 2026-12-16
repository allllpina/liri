// src/components/modals/EditBoardModal.tsx
import { boardService } from "../../api/services";
import type { Board } from "../../types";
import EntityFormModal from "./EntityFormModal";

interface Props {
  isOpen: boolean;
  onClose: () => void;
  board: Board;
  onUpdate: () => void;
  onDelete: () => void;
}

export default function EditBoardModal({
  isOpen,
  onClose,
  board,
  onUpdate,
  onDelete,
}: Props) {
  return (
    <EntityFormModal
      isOpen={isOpen}
      onClose={onClose}
      title="Edit Board"
      submitLabel="Save Changes"
      entityName="board"
      initial={{ name: board.name, description: board.description || "" }}
      onSubmit={async (values) => {
        await boardService.update(board.id, values);
        onUpdate();
      }}
      onDelete={async () => {
        await boardService.delete(board.id);
        onDelete();
      }}
    />
  );
}
