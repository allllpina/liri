import type { ReactNode } from "react";
import { useOutletContext } from "react-router-dom";
import type { ProjectContextType } from "../../pages/ProjectView";
import type { Role } from "../../types";
import { hasRole } from "../../utils/permissions";

export default function RequireRole({
  minimum,
  children,
}: {
  minimum: Role;
  children: ReactNode;
}) {
  const { project } = useOutletContext<ProjectContextType>();

  if (!hasRole(project.my_role, minimum)) {
    return (
      <div className="h-full flex items-center justify-center text-gray-500">
        You do not have access to this section.
      </div>
    );
  }
  return <>{children}</>;
}
