"""Role checks shared by all services."""

from app.db.models import Role
from app.domain.roles import at_least
from app.repositories import AccessRepository
from app.services.exceptions import PermissionDeniedError

_RANK = {"viewer": 0, "editor": 1, "owner": 2}


async def ensure_role(
    access_repo: AccessRepository,
    user_id: int,
    project_id: str,
    minimum: Role = "viewer",
) -> Role:
    """Raise PermissionDeniedError unless the user has at least the given role."""
    role = await access_repo.get_role(project_id, user_id)
    if not at_least(role, minimum):
        raise PermissionDeniedError(
            f"Requires at least '{minimum}' access to project {project_id}"
        )
    return role
