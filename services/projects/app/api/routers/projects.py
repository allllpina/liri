from typing import List

from fastapi import APIRouter, Depends, WebSocket, WebSocketDisconnect

from app.api.deps import (
    get_access_repo,
    get_project_service,
    get_user_data,
)
from app.api.ws_auth import authenticate_websocket
from app.repositories import AccessRepository
from app.schemas.projects import (
    ProjectCreate,
    ProjectDocument,
    ProjectPriceReport,
    ProjectUpdate,
)
from app.services.project_service import ProjectService

router = APIRouter(tags=["Projects"])


@router.post("/projects", response_model=ProjectDocument, status_code=201)
async def create_project(
    project: ProjectCreate,
    user_data: dict = Depends(get_user_data),
    service: ProjectService = Depends(get_project_service),
):
    user_id = user_data["user_data"]["id"]
    return await service.create_project(project, user_id)


@router.get("/projects", response_model=List[ProjectDocument])
async def get_my_projects(
    user_data: dict = Depends(get_user_data),
    service: ProjectService = Depends(get_project_service),
):
    """
    Отримує список проектів, де користувач є власником або учасником.
    """

    user_id = user_data["user_data"]["id"]
    return await service.get_user_projects(user_id)


@router.get("/projects/{project_id}", response_model=ProjectDocument)
async def get_project(
    project_id: str,
    user_data: dict = Depends(get_user_data),
    service: ProjectService = Depends(get_project_service),
):
    user_id = user_data["user_data"]["id"]
    return await service.get_project(project_id, user_id)


@router.patch("/projects/{project_id}", response_model=ProjectDocument)
async def edit_project(
    project: ProjectUpdate,
    project_id: str,
    user_data: dict = Depends(get_user_data),
    service: ProjectService = Depends(get_project_service),
):
    user_id = user_data["user_data"]["id"]
    return await service.update_project(project_id, project, user_id)


@router.delete("/projects/{project_id}")
async def delete_project(
    project_id: str,
    user_data: dict = Depends(get_user_data),
    service: ProjectService = Depends(get_project_service),
):
    user_id = user_data["user_data"]["id"]
    return await service.delete_project(project_id, user_id)


@router.get("/projects/{project_id}/cost-report", response_model=ProjectPriceReport)
async def get_cost_evaluation(
    project_id: str,
    user_data: dict = Depends(get_user_data),
    service: ProjectService = Depends(get_project_service),
):
    user_id = user_data["user_data"]["id"]
    return await service.get_project_price_report(project_id, user_id)


@router.websocket("/ws/projects/{project_id}")
async def websocket_endpoint(
    websocket: WebSocket,
    project_id: str,
    access_repo: AccessRepository = Depends(get_access_repo),
):
    hub = websocket.app.state.SOCKETS
    await websocket.accept()

    user_id = await authenticate_websocket(websocket)
    role = (
        await access_repo.get_role(project_id, user_id) if user_id is not None else None
    )
    if role is None:
        await websocket.close(code=1008, reason="Access Denied")
        return

    hub.join_room(
        project_id, websocket
    )  # registered BEFORE "ready": no event can slip past
    try:
        await websocket.send_json({"type": "ready"})
        while True:
            await websocket.receive_text()  # we only push; client messages are ignored
    except WebSocketDisconnect:
        pass
    finally:
        hub.disconnect_from_room(project_id, websocket)
