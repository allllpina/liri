from fastapi import APIRouter, Depends

from app.api.deps import get_apply_service, get_job_service, get_user_data
from app.schemas.jobs import JobAccepted, JobCreate, JobResponse
from app.schemas.proposals import AppliedProject, ApplyPlan
from app.services.apply_service import ApplyService
from app.services.job_service import JobService

router = APIRouter(tags=["Jobs"])


@router.post("/jobs", response_model=JobAccepted, status_code=202)
async def create_job(
    data: JobCreate,
    user_data: dict = Depends(get_user_data),
    service: JobService = Depends(get_job_service),
):
    """Queues a background job. Poll GET /jobs/{id} (or wait for a WebSocket event)."""
    job = await service.create_job(data, user_data["user_data"]["id"])
    return JobAccepted(job_id=job.id, status=job.status)


@router.get("/jobs/{job_id}", response_model=JobResponse)
async def get_job(
    job_id: str,
    user_data: dict = Depends(get_user_data),
    service: JobService = Depends(get_job_service),
):
    job = await service.get_job(job_id, user_data["user_data"]["id"])
    return JobResponse.model_validate(job.model_dump())


@router.post("/jobs/{job_id}/apply", response_model=AppliedProject)
async def apply_proposal(
    job_id: str,
    data: ApplyPlan,
    user_data: dict = Depends(get_user_data),
    service: ApplyService = Depends(get_apply_service),
):
    """Creates the project the user accepted. Repeating it creates nothing new."""
    project_id = await service.create_project_from_job(
        job_id, data.plan, user_data["user_data"]["id"]
    )
    return AppliedProject(project_id=project_id)
