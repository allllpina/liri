import type { ProjectPlan } from "../../types";

/** A proposed project: pages, their boards and tasks. Read-only for now. */
export default function PlanTree({ plan }: { plan: ProjectPlan }) {
  return (
    <div>
      <h3 className="font-bold text-gray-800">{plan.name}</h3>
      <p className="text-sm text-gray-500 mb-3">{plan.description}</p>
      {plan.pages.map((page, pageIndex) => (
        <details key={pageIndex} open className="mb-3">
          <summary className="cursor-pointer font-bold text-[#1B5448]">
            {page.name}
          </summary>
          {page.boards.map((board, boardIndex) => (
            <div key={boardIndex} className="ml-4 mt-2">
              <h4 className="font-medium text-gray-800">{board.name}</h4>
              <ul className="list-disc pl-5 space-y-1">
                {board.tasks.map((task, taskIndex) => (
                  <li key={taskIndex} className="text-sm text-gray-800">
                    {task.name}
                    <span className="text-gray-500">
                      {task.description && ` — ${task.description}`}
                    </span>
                    {task.tags.map((tag) => (
                      <span
                        key={tag}
                        className="ml-2 px-1.5 py-0.5 rounded bg-gray-100 text-xs text-gray-600"
                      >
                        {tag}
                      </span>
                    ))}
                  </li>
                ))}
              </ul>
            </div>
          ))}
        </details>
      ))}
    </div>
  );
}
