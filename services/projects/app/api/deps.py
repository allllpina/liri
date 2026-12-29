from functools import lru_cache

from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError
from pymongo.asynchronous.database import AsyncDatabase

from app.core.config import get_settings
from app.core.security import decode_jwt_token
from app.db.mongo import get_database
from app.jobs.queue import CeleryJobQueue
from app.repositories import (
    AccessRepository,
    BoardRepository,
    JobRepository,
    PageRepository,
    ProjectRepository,
    TaskRepository,
)
from app.services.apply_service import ApplyService
from app.services.board_service import BoardService
from app.services.job_service import AiJobLimits, FileStore, JobQueue, JobService
from app.services.page_service import PageService
from app.services.project_service import ProjectService
from app.services.snapshot_service import SnapshotService
from app.services.task_service import TaskService
from app.storage.s3 import ObjectStorage

settings = get_settings()

# --- ЗБИРАЄМО РЕПОЗИТОРІЇ ---
# FastAPI автоматично викличе get_database() і передасть 'db' сюди


def get_task_repo(db: AsyncDatabase = Depends(get_database)) -> TaskRepository:
    return TaskRepository(db)


def get_board_repo(db: AsyncDatabase = Depends(get_database)) -> BoardRepository:
    return BoardRepository(db)


def get_page_repo(db: AsyncDatabase = Depends(get_database)) -> PageRepository:
    return PageRepository(db)


def get_project_repo(db: AsyncDatabase = Depends(get_database)) -> ProjectRepository:
    return ProjectRepository(db)


def get_access_repo(db: AsyncDatabase = Depends(get_database)) -> AccessRepository:
    return AccessRepository(db)


def get_job_repo(db: AsyncDatabase = Depends(get_database)) -> JobRepository:
    return JobRepository(db)


def get_job_queue() -> JobQueue:
    return CeleryJobQueue()


@lru_cache
def get_file_store() -> FileStore:
    # One client for the whole process: boto3 clients are costly to create.
    return ObjectStorage.from_settings(settings)


# --- ЗБИРАЄМО СЕРВІСИ (Ієрархічно) ---


def get_task_service(
    task_repo: TaskRepository = Depends(get_task_repo),
    access_repo: AccessRepository = Depends(get_access_repo),
) -> TaskService:
    return TaskService(task_repo=task_repo, access_repo=access_repo)


def get_board_service(
    task_repo: TaskRepository = Depends(get_task_repo),
    board_repo: BoardRepository = Depends(get_board_repo),
    page_repo: PageRepository = Depends(get_page_repo),
    access_repo: AccessRepository = Depends(get_access_repo),
    task_service: TaskService = Depends(get_task_service),
) -> BoardService:
    return BoardService(
        task_repo=task_repo,
        board_repo=board_repo,
        page_repo=page_repo,
        task_service=task_service,
        access_repo=access_repo,
    )


def get_page_service(
    page_repo: PageRepository = Depends(get_page_repo),
    project_repo: ProjectRepository = Depends(get_project_repo),
    access_repo: AccessRepository = Depends(get_access_repo),
    board_service: BoardService = Depends(get_board_service),
) -> PageService:
    return PageService(
        page_repo=page_repo,
        project_repo=project_repo,
        board_service=board_service,
        access_repo=access_repo,
    )


def get_project_service(
    project_repo: ProjectRepository = Depends(get_project_repo),
    page_repo: PageRepository = Depends(get_page_repo),
    board_repo: BoardRepository = Depends(get_board_repo),
    task_repo: TaskRepository = Depends(get_task_repo),
    access_repo: AccessRepository = Depends(get_access_repo),
    page_service: PageService = Depends(get_page_service),
) -> ProjectService:
    return ProjectService(
        project_repo=project_repo,
        page_repo=page_repo,
        board_repo=board_repo,
        task_repo=task_repo,
        page_service=page_service,
        access_repo=access_repo,
    )


def get_snapshot_service(
    project_repo: ProjectRepository = Depends(get_project_repo),
    page_repo: PageRepository = Depends(get_page_repo),
    board_repo: BoardRepository = Depends(get_board_repo),
    task_repo: TaskRepository = Depends(get_task_repo),
) -> SnapshotService:
    return SnapshotService(
        project_repo=project_repo,
        page_repo=page_repo,
        board_repo=board_repo,
        task_repo=task_repo,
        max_tokens=settings.ai_input_max_tokens,
    )


def get_job_service(
    job_repo: JobRepository = Depends(get_job_repo),
    access_repo: AccessRepository = Depends(get_access_repo),
    queue: JobQueue = Depends(get_job_queue),
    snapshots: SnapshotService = Depends(get_snapshot_service),
    files: FileStore = Depends(get_file_store),
) -> JobService:
    return JobService(
        job_repo=job_repo,
        access_repo=access_repo,
        queue=queue,
        snapshots=snapshots,
        limits=AiJobLimits(
            per_user_per_day=settings.ai_jobs_per_user_per_day,
            per_day=settings.ai_jobs_per_day,
        ),
        files=files,
        document_max_tokens=settings.ai_input_max_tokens,
    )


def get_apply_service(
    job_repo: JobRepository = Depends(get_job_repo),
    project_repo: ProjectRepository = Depends(get_project_repo),
    page_repo: PageRepository = Depends(get_page_repo),
    board_repo: BoardRepository = Depends(get_board_repo),
    task_repo: TaskRepository = Depends(get_task_repo),
) -> ApplyService:
    return ApplyService(job_repo, project_repo, page_repo, board_repo, task_repo)


# --- AUTH ---

auth_scheme = HTTPBearer()


def get_user_data(
    credentials: HTTPAuthorizationCredentials = Depends(auth_scheme),
):
    """Get user info from the Bearer token in the HTTP Authorization header."""
    try:
        return decode_jwt_token(credentials.credentials)
    except (JWTError, ValueError):
        # NOTE(roadmap 0.7): decode_jwt_token raises ValueError, not JWTError,
        # so this handler never fires and a garbage token currently ends in a 500.
        raise HTTPException(
            status_code=401,
            detail="Invalid or expired JWT",
            headers={"WWW-Authenticate": "Bearer"},
        )
