import type { PlannedTask, ProjectPlan, Requirement } from "../../types";

/** The small word that says what level of the project this is. */
function Level({ name, className }: { name: string; className: string }) {
  return (
    <span
      className={`shrink-0 px-1.5 py-0.5 rounded text-[10px] font-bold uppercase tracking-wider ${className}`}
    >
      {name}
    </span>
  );
}

function Task({
  task,
  texts,
}: {
  task: PlannedTask;
  texts: Map<string, string>;
}) {
  return (
    <li className="rounded-md border border-gray-200 bg-white p-2">
      <div className="flex items-start gap-2">
        <Level name="Task" className="bg-gray-100 text-gray-500" />
        <span className="text-sm font-medium text-gray-800">{task.name}</span>
      </div>
      {task.description && (
        <p className="text-xs text-gray-500 mt-1">{task.description}</p>
      )}
      <div className="flex flex-wrap gap-1 mt-1">
        {task.tags.map((tag) => (
          <span
            key={tag}
            className="px-1.5 py-0.5 rounded-full bg-green-50 text-xs text-[#1B5448]"
          >
            #{tag}
          </span>
        ))}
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

/** A proposed project: pages, their boards and tasks. Read-only for now. */
export default function PlanTree({
  plan,
  requirements,
}: {
  plan: ProjectPlan;
  requirements: Requirement[];
}) {
  const texts = new Map(requirements.map((item) => [item.id, item.text]));
  const boards = plan.pages.flatMap((page) => page.boards);
  const taskCount = boards.reduce((sum, board) => sum + board.tasks.length, 0);

  return (
    <div>
      <h3 className="text-lg font-bold text-gray-800">{plan.name}</h3>
      <p className="text-sm text-gray-500">{plan.description}</p>
      <p className="text-xs text-gray-400 mb-4">
        Pages: {plan.pages.length} · Boards: {boards.length} · Tasks:{" "}
        {taskCount}
      </p>
      {plan.pages.map((page, pageIndex) => (
        <details
          key={pageIndex}
          open
          className="mb-4 rounded-lg border-2 border-[#1B5448] overflow-hidden"
        >
          <summary className="cursor-pointer flex items-center gap-2 bg-[#1B5448] px-3 py-2 text-white">
            <Level name="Page" className="bg-white text-[#1B5448]" />
            <span className="font-bold">{page.name}</span>
            <span className="ml-auto text-xs opacity-75">
              Boards: {page.boards.length}
            </span>
          </summary>
          <div className="grid gap-3 p-3 grid-cols-[repeat(auto-fit,minmax(17rem,1fr))] items-start">
            {page.boards.map((board, boardIndex) => (
              <section
                key={boardIndex}
                className="rounded-lg border border-gray-300 border-t-4 border-t-amber-400 bg-gray-50 p-2"
              >
                <h4 className="flex items-center gap-2 mb-2">
                  <Level name="Board" className="bg-amber-100 text-amber-800" />
                  <span className="font-bold text-gray-800">{board.name}</span>
                </h4>
                <ul className="space-y-2">
                  {board.tasks.map((task, taskIndex) => (
                    <Task key={taskIndex} task={task} texts={texts} />
                  ))}
                </ul>
              </section>
            ))}
          </div>
        </details>
      ))}
    </div>
  );
}
