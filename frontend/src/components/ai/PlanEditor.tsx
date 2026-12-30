import { useState, type DragEvent, type ReactNode } from "react";
import type { Requirement } from "../../types";
import {
  editTask,
  moveBoard,
  moveTask,
  remove,
  renameBoard,
  renamePage,
  type Draft,
  type DraftBoard,
  type DraftTask,
} from "./planDraft";

// The type of the dragged data says what is dragged; it is readable while
// hovering, unlike the data itself.
const TASK = "application/x-liri-task";
const BOARD = "application/x-liri-board";

/** Handlers that make an element accept one kind of dragged item. */
function dropZone(type: string, onDrop: (key: string) => void) {
  return {
    onDragOver: (e: DragEvent) => {
      if (!e.dataTransfer.types.includes(type)) return; // let a parent take it
      e.preventDefault();
      e.stopPropagation();
    },
    onDrop: (e: DragEvent) => {
      if (!e.dataTransfer.types.includes(type)) return;
      e.preventDefault();
      e.stopPropagation();
      onDrop(e.dataTransfer.getData(type));
    },
  };
}

/** Only the handle is draggable, so text in the inputs can still be selected. */
function Handle({ type, itemKey }: { type: string; itemKey: string }) {
  return (
    <span
      draggable
      onDragStart={(e) => {
        e.dataTransfer.setData(type, itemKey);
        e.dataTransfer.effectAllowed = "move";
        const card = e.currentTarget.closest("[data-card]");
        if (card) e.dataTransfer.setDragImage(card, 10, 10);
      }}
      className="shrink-0 cursor-grab select-none px-1 opacity-50 hover:opacity-100"
      title="Drag to move"
      aria-hidden
    >
      ⠿
    </span>
  );
}

function Level({ name, className }: { name: string; className: string }) {
  return (
    <span
      className={`shrink-0 px-1.5 py-0.5 rounded text-[10px] font-bold uppercase tracking-wider ${className}`}
    >
      {name}
    </span>
  );
}

/** A name that is edited where it stands. */
function NameInput(props: {
  value: string;
  label: string;
  className: string;
  onChange: (value: string) => void;
}) {
  return (
    <input
      value={props.value}
      aria-label={props.label}
      maxLength={100}
      onChange={(e) => props.onChange(e.target.value)}
      className={`min-w-0 flex-1 bg-transparent rounded px-1 border focus:bg-white focus:text-gray-800 focus:border-[#1B5448] ${
        props.value.trim() ? "border-transparent" : "border-red-500"
      } ${props.className}`}
    />
  );
}

function RemoveButton({
  label,
  onClick,
}: {
  label: string;
  onClick: () => void;
}) {
  return (
    <button
      type="button"
      onClick={onClick}
      aria-label={label}
      title={label}
      className="shrink-0 px-1 opacity-50 hover:opacity-100 hover:text-red-600"
    >
      ✕
    </button>
  );
}

/** "Move to…" for keyboards and touch screens, where dragging does not work. */
function MoveTo(props: {
  label: string;
  current: string;
  onMove: (key: string) => void;
  children: ReactNode;
}) {
  return (
    <select
      value={props.current}
      aria-label={props.label}
      title={props.label}
      onChange={(e) => props.onMove(e.target.value)}
      className="max-w-32 rounded border border-gray-200 bg-white text-xs text-gray-500"
    >
      {props.children}
    </select>
  );
}

/** `field` names the input being typed in, so that Undo takes back the whole
 * edit and not one letter. */
type Change = (next: Draft, field?: string) => void;

interface EditorProps {
  draft: Draft;
  requirements: Requirement[];
  onChange: Change;
}

function Task({
  task,
  board,
  texts,
  draft,
  onChange,
}: {
  task: DraftTask;
  board: DraftBoard;
  texts: Map<string, string>;
  draft: Draft;
  onChange: Change;
}) {
  return (
    <li
      data-card
      {...dropZone(TASK, (key) =>
        onChange(moveTask(draft, key, board.key, task.key)),
      )}
      className="rounded-md border border-gray-200 bg-white p-2"
    >
      <div className="flex items-center gap-1">
        <Handle type={TASK} itemKey={task.key} />
        <Level name="Task" className="bg-gray-100 text-gray-500" />
        <NameInput
          value={task.name}
          label="Task name"
          className="text-sm font-medium text-gray-800"
          onChange={(name) =>
            onChange(editTask(draft, task.key, { name }), `name:${task.key}`)
          }
        />
        <RemoveButton
          label="Remove task"
          onClick={() => onChange(remove(draft, task.key))}
        />
      </div>
      <textarea
        value={task.description}
        aria-label="Task description"
        maxLength={300}
        rows={2}
        onChange={(e) =>
          onChange(
            editTask(draft, task.key, { description: e.target.value }),
            `description:${task.key}`,
          )
        }
        className="w-full resize-y rounded border border-transparent bg-transparent px-1 text-xs text-gray-500 focus:border-[#1B5448]"
      />
      <div className="flex flex-wrap items-center gap-1">
        {task.tags.map((tag) => (
          <span
            key={tag}
            className="px-1.5 py-0.5 rounded-full bg-green-50 text-xs text-[#1B5448]"
          >
            #{tag}
          </span>
        ))}
        <span className="ml-auto">
          <MoveTo
            label="Move task to another board"
            current={board.key}
            onMove={(key) => onChange(moveTask(draft, task.key, key))}
          >
            {draft.pages.map((page) => (
              <optgroup key={page.key} label={page.name}>
                {page.boards.map((other) => (
                  <option key={other.key} value={other.key}>
                    {other.name}
                  </option>
                ))}
              </optgroup>
            ))}
          </MoveTo>
        </span>
      </div>
      {task.requirement_ids.length > 0 && (
        <details className="text-xs text-gray-500 mt-1">
          <summary className="cursor-pointer">
            Requirements: {task.requirement_ids.length}
          </summary>
          <ul className="list-disc pl-4 space-y-0.5 mt-1">
            {task.requirement_ids.map((id) => (
              <li key={id}>{texts.get(id)}</li>
            ))}
          </ul>
        </details>
      )}
    </li>
  );
}

/** The proposed project: rename, remove and move its parts before creating. */
export default function PlanEditor({
  draft,
  requirements,
  onChange,
}: EditorProps) {
  const [folded, setFolded] = useState<Set<string>>(new Set());
  const texts = new Map(requirements.map((item) => [item.id, item.text]));
  const boards = draft.pages.flatMap((page) => page.boards);
  const taskCount = boards.reduce((sum, board) => sum + board.tasks.length, 0);

  const toggle = (key: string) =>
    setFolded((old) => {
      const next = new Set(old);
      if (!next.delete(key)) next.add(key);
      return next;
    });

  return (
    <div>
      <NameInput
        value={draft.name}
        label="Project name"
        className="w-full text-lg font-bold text-gray-800"
        onChange={(name) => onChange({ ...draft, name }, "project")}
      />
      <p className="text-sm text-gray-500 px-1">{draft.description}</p>
      <p className="text-xs text-gray-400 mb-4 px-1">
        Pages: {draft.pages.length} · Boards: {boards.length} · Tasks:{" "}
        {taskCount}. Drag by ⠿ to move tasks between boards and boards between
        pages.
      </p>
      {draft.pages.map((page) => (
        <section
          key={page.key}
          data-card
          {...dropZone(BOARD, (key) =>
            onChange(moveBoard(draft, key, page.key)),
          )}
          className="mb-4 rounded-lg border-2 border-[#1B5448] overflow-hidden"
        >
          <header className="flex items-center gap-2 bg-[#1B5448] px-3 py-2 text-white">
            <button
              type="button"
              onClick={() => toggle(page.key)}
              aria-expanded={!folded.has(page.key)}
              aria-label="Show or hide the page"
              className="w-4"
            >
              {folded.has(page.key) ? "▸" : "▾"}
            </button>
            <Level name="Page" className="bg-white text-[#1B5448]" />
            <NameInput
              value={page.name}
              label="Page name"
              className="font-bold"
              onChange={(name) =>
                onChange(renamePage(draft, page.key, name), page.key)
              }
            />
            <span className="text-xs opacity-75">
              Boards: {page.boards.length}
            </span>
            <RemoveButton
              label="Remove page with its boards"
              onClick={() => onChange(remove(draft, page.key))}
            />
          </header>
          {!folded.has(page.key) && (
            <div className="grid gap-3 p-3 min-h-16 grid-cols-[repeat(auto-fit,minmax(17rem,1fr))] items-start">
              {page.boards.map((board) => (
                <section
                  key={board.key}
                  data-card
                  {...dropZone(BOARD, (key) =>
                    onChange(moveBoard(draft, key, page.key, board.key)),
                  )}
                  className="rounded-lg border border-gray-300 border-t-4 border-t-amber-400 bg-gray-50 p-2"
                >
                  <div className="flex items-center gap-1 mb-2">
                    <Handle type={BOARD} itemKey={board.key} />
                    <Level
                      name="Board"
                      className="bg-amber-100 text-amber-800"
                    />
                    <NameInput
                      value={board.name}
                      label="Board name"
                      className="font-bold text-gray-800"
                      onChange={(name) =>
                        onChange(renameBoard(draft, board.key, name), board.key)
                      }
                    />
                    <RemoveButton
                      label="Remove board with its tasks"
                      onClick={() => onChange(remove(draft, board.key))}
                    />
                  </div>
                  <MoveTo
                    label="Move board to another page"
                    current={page.key}
                    onMove={(key) => onChange(moveBoard(draft, board.key, key))}
                  >
                    {draft.pages.map((other) => (
                      <option key={other.key} value={other.key}>
                        {other.name}
                      </option>
                    ))}
                  </MoveTo>
                  <ul
                    {...dropZone(TASK, (key) =>
                      onChange(moveTask(draft, key, board.key)),
                    )}
                    className="space-y-2 mt-2 min-h-12"
                  >
                    {board.tasks.map((task) => (
                      <Task
                        key={task.key}
                        task={task}
                        board={board}
                        texts={texts}
                        draft={draft}
                        onChange={onChange}
                      />
                    ))}
                  </ul>
                </section>
              ))}
            </div>
          )}
        </section>
      ))}
    </div>
  );
}
