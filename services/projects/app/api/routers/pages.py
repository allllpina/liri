from fastapi import APIRouter, Depends, Request

from app.api.deps import get_page_service, get_user_data
from app.schemas.projects import PageCreate, PageDocument, PageUpdate
from app.services.page_service import PageService

router = APIRouter(tags=["Pages"])


@router.post(
    "/projects/{project_id}/pages", response_model=PageDocument, status_code=201
)
async def create_page(
    page: PageCreate,
    project_id: str,
    request: Request,
    user_data: dict = Depends(get_user_data),
    service: PageService = Depends(get_page_service),
):
    user_id = user_data["user_data"]["id"]
    new_page = await service.create_page(page, project_id, user_id)

    await request.app.state.SOCKETS.broadcast(
        room=project_id,
        message={
            "category": "pages",
            "content": new_page.model_dump(),
            "operation": "create",
        },
    )

    return new_page


@router.get("/pages/{page_id}", response_model=PageDocument)
async def get_page(
    page_id: str,
    user_data: dict = Depends(get_user_data),
    service: PageService = Depends(get_page_service),
):
    user_id = user_data["user_data"]["id"]
    return await service.get_page(page_id, user_id)


@router.patch("/pages/{page_id}", response_model=PageDocument)
async def edit_page(
    page: PageUpdate,
    page_id: str,
    request: Request,
    user_data: dict = Depends(get_user_data),
    service: PageService = Depends(get_page_service),
):
    user_id = user_data["user_data"]["id"]
    page_doc = await service.get_page(page_id, user_id)
    project_id = page_doc.project_id

    result = await service.update_page(page_id, page, user_id)

    await request.app.state.SOCKETS.broadcast(
        room=project_id,
        message={
            "category": "pages",
            "content": result.model_dump(),
            "operation": "edit",
        },
    )
    return result


@router.delete("/pages/{page_id}")
async def delete_page(
    page_id: str,
    request: Request,
    user_data: dict = Depends(get_user_data),
    service: PageService = Depends(get_page_service),
):
    user_id = user_data["user_data"]["id"]
    page_doc = await service.get_page(page_id, user_id)
    project_id = page_doc.project_id

    result = await service.delete_page(page_id, user_id)

    await request.app.state.SOCKETS.broadcast(
        room=project_id,
        message={
            "category": "pages",
            "content": {"id": page_id},
            "operation": "delete",
        },
    )
    return result
