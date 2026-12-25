from app.repositories.access import AccessRepository
from app.repositories.boards import BoardRepository
from app.repositories.jobs import JobRepository
from app.repositories.pages import PageRepository
from app.repositories.projects import ProjectRepository
from app.repositories.tasks import TaskRepository

__all__ = [
    "BoardRepository",
    "PageRepository",
    "ProjectRepository",
    "TaskRepository",
    "AccessRepository",
    "JobRepository",
]
