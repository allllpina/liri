"""Roles and their order. Pure rules: no database, no HTTP."""

from app.db.models import Role

_RANK = {"viewer": 0, "editor": 1, "owner": 2}


def at_least(role: Role | None, minimum: Role) -> bool:
    """True if `role` is not lower than `minimum` (no role is lower than everything)."""
    return role is not None and _RANK[role] >= _RANK[minimum]


def resolve_role(owner_id: int, collaborators: list[dict], user_id: int) -> Role | None:
    """A user's role from a project's fields: the admin is the owner, the rest are collaborators."""
    if owner_id == user_id:
        return "owner"
    for collaborator in collaborators:
        if collaborator["user_id"] == user_id:
            # Documents from before permissions existed have no value: they were editors.
            return collaborator.get("permission", "editor")
    return None
