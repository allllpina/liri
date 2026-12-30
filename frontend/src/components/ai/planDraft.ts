// The editable copy of a proposed plan. Pure functions: no React, no requests.
// Every item gets a key of its own, so that it can be moved and renamed
// without React (or a drag) mistaking it for its neighbour.

import type { ProjectPlan } from "../../types";

export interface DraftTask {
  key: string;
  name: string;
  description: string;
  tags: string[];
  requirement_ids: string[];
}

export interface DraftBoard {
  key: string;
  name: string;
  tasks: DraftTask[];
}

export interface DraftPage {
  key: string;
  name: string;
  boards: DraftBoard[];
}

export interface Draft {
  name: string;
  description: string;
  pages: DraftPage[];
}

export function toDraft(plan: ProjectPlan): Draft {
  return {
    name: plan.name,
    description: plan.description,
    pages: plan.pages.map((page, p) => ({
      key: `p${p}`,
      name: page.name,
      boards: page.boards.map((board, b) => ({
        key: `p${p}b${b}`,
        name: board.name,
        tasks: board.tasks.map((task, t) => ({
          ...task,
          key: `p${p}b${b}t${t}`,
        })),
      })),
    })),
  };
}

/** What the server is sent: the draft without the keys. */
export function toPlan(draft: Draft): ProjectPlan {
  return {
    name: draft.name,
    description: draft.description,
    pages: draft.pages.map((page) => ({
      name: page.name,
      boards: page.boards.map((board) => ({
        name: board.name,
        tasks: board.tasks.map((task) => ({
          name: task.name,
          description: task.description,
          tags: task.tags,
          requirement_ids: task.requirement_ids,
        })),
      })),
    })),
  };
}

const mapBoards = (
  draft: Draft,
  change: (board: DraftBoard) => DraftBoard,
): Draft => ({
  ...draft,
  pages: draft.pages.map((page) => ({
    ...page,
    boards: page.boards.map(change),
  })),
});

export const renamePage = (draft: Draft, key: string, name: string): Draft => ({
  ...draft,
  pages: draft.pages.map((p) => (p.key === key ? { ...p, name } : p)),
});

export const renameBoard = (draft: Draft, key: string, name: string): Draft =>
  mapBoards(draft, (b) => (b.key === key ? { ...b, name } : b));

export const editTask = (
  draft: Draft,
  key: string,
  change: Partial<Pick<DraftTask, "name" | "description">>,
): Draft =>
  mapBoards(draft, (board) => ({
    ...board,
    tasks: board.tasks.map((t) => (t.key === key ? { ...t, ...change } : t)),
  }));

/** Removes a page, a board or a task, whichever has this key. */
export const remove = (draft: Draft, key: string): Draft => ({
  ...draft,
  pages: draft.pages
    .filter((page) => page.key !== key)
    .map((page) => ({
      ...page,
      boards: page.boards
        .filter((board) => board.key !== key)
        .map((board) => ({
          ...board,
          tasks: board.tasks.filter((task) => task.key !== key),
        })),
    })),
});

function insert<T extends { key: string }>(
  items: T[],
  item: T,
  beforeKey?: string,
): T[] {
  const at = items.findIndex((other) => other.key === beforeKey);
  return at === -1
    ? [...items, item]
    : [...items.slice(0, at), item, ...items.slice(at)];
}

/** Puts a task on a board: before `beforeKey`, or at the end. */
export function moveTask(
  draft: Draft,
  taskKey: string,
  boardKey: string,
  beforeKey?: string,
): Draft {
  const boards = draft.pages.flatMap((page) => page.boards);
  const task = boards.flatMap((b) => b.tasks).find((t) => t.key === taskKey);
  // Nothing may be lost: without a target the draft stays as it was.
  if (!task || taskKey === beforeKey || !boards.some((b) => b.key === boardKey))
    return draft;
  return mapBoards(remove(draft, taskKey), (board) =>
    board.key === boardKey
      ? { ...board, tasks: insert(board.tasks, task, beforeKey) }
      : board,
  );
}

/** Puts a board on a page: before `beforeKey`, or at the end. */
export function moveBoard(
  draft: Draft,
  boardKey: string,
  pageKey: string,
  beforeKey?: string,
): Draft {
  const board = draft.pages
    .flatMap((page) => page.boards)
    .find((b) => b.key === boardKey);
  if (
    !board ||
    boardKey === beforeKey ||
    !draft.pages.some((p) => p.key === pageKey)
  )
    return draft;
  const without = remove(draft, boardKey);
  return {
    ...without,
    pages: without.pages.map((page) =>
      page.key === pageKey
        ? { ...page, boards: insert(page.boards, board, beforeKey) }
        : page,
    ),
  };
}

/** The server refuses blank names, so the button says so first. */
export function hasBlankName(draft: Draft): boolean {
  const boards = draft.pages.flatMap((page) => page.boards);
  return [
    draft,
    ...draft.pages,
    ...boards,
    ...boards.flatMap((b) => b.tasks),
  ].some((item) => !item.name.trim());
}

/** Ids of the requirements that some task still covers. */
export function coveredIds(draft: Draft): Set<string> {
  return new Set(
    draft.pages.flatMap((page) =>
      page.boards.flatMap((board) =>
        board.tasks.flatMap((task) => task.requirement_ids),
      ),
    ),
  );
}
