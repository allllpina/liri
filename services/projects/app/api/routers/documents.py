from fastapi import APIRouter, Depends, UploadFile

from app.api.deps import get_job_service, get_user_data
from app.core.documents import MAX_DOCUMENT_BYTES
from app.schemas.jobs import JobAccepted
from app.services.job_service import JobService

router = APIRouter(tags=["Documents"])


@router.post("/documents", response_model=JobAccepted, status_code=202)
async def upload_document(
    file: UploadFile,
    user_data: dict = Depends(get_user_data),
    service: JobService = Depends(get_job_service),
):
    """Uploads a document for a new project. Follow the job with GET /jobs/{id}."""
    # One byte more than allowed is enough to know the file is too large.
    content = await file.read(MAX_DOCUMENT_BYTES + 1)
    job = await service.create_document_job(
        file.filename or "", content, user_data["user_data"]["id"]
    )
    return JobAccepted(job_id=job.id, status=job.status)
