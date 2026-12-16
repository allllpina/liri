import asyncio
from typing import List

from fastapi import APIRouter, Depends, HTTPException, WebSocket, WebSocketDisconnect

from app.ai.gemini import ExpectedResponse as AIResponse
from app.ai.gemini import GoogleAIProcessor as AI
from app.api.deps import (
    get_access_repo,
    get_project_service,
    get_task_service,
    get_user_data,
)
from app.core.security import decode_jwt_token
from app.repositories import AccessRepository
from app.schemas.projects import (
    FullProject,
    ProjectCreate,
    ProjectDocument,
    ProjectPriceReport,
    ProjectUpdate,
    TaskUpdate,
)
from app.services.exceptions import (
    BusinessLogicError,
    NotFoundError,
    PermissionDeniedError,
)
from app.services.project_service import ProjectService
from app.services.task_service import TaskService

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


@router.post("/projects/{project_id}/ai-evaluation", response_model=AIResponse)
async def get_ai_evaluation(
    project_id: str,
    user_data: dict = Depends(get_user_data),
    service: ProjectService = Depends(get_project_service),
    task_service: TaskService = Depends(get_task_service),
):
    try:
        user_id = user_data["user_data"]["id"]
        full_project: FullProject = await service.get_full_project_for_llm(
            project_id, user_id
        )
        ai_result = await AI.get_priority_and_recomendations(full_project)

        if ai_result.prioritized_tasks:
            for item in ai_result.prioritized_tasks:
                try:
                    update_data = TaskUpdate(priority=item.priority)

                    await task_service.update_task(
                        task_id=item.task_id, update_data=update_data, user_id=user_id
                    )
                except Exception:
                    # Якщо один таск не оновився (наприклад, видалений), не ламаємо весь запит
                    continue

        return ai_result

    except (NotFoundError, PermissionDeniedError, BusinessLogicError):
        raise
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


AUTH_TIMEOUT = 5.0  # seconds a new connection has to identify itself


async def _authenticate(websocket: WebSocket) -> int | None:
    """The first message must be {"type": "auth", "token": "<access JWT>"}.

    Returns the user id, or None for anything else (bad token, wrong first
    message, silence, a client that left).
    """
    try:
        message = await asyncio.wait_for(websocket.receive_json(), timeout=AUTH_TIMEOUT)
        if message.get("type") != "auth":
            return None
        return decode_jwt_token(message["token"])["user_data"]["id"]
    except (
        asyncio.TimeoutError,
        WebSocketDisconnect,
        ValueError,  # invalid token, or text that is not JSON
        KeyError,  # no "token" / "user_data"
        TypeError,
        AttributeError,  # the JSON was not an object
    ):
        return None


@router.websocket("/ws/projects/{project_id}")
async def websocket_endpoint(
    websocket: WebSocket,
    project_id: str,
    access_repo: AccessRepository = Depends(get_access_repo),
):
    hub = websocket.app.state.SOCKETS
    await websocket.accept()

    user_id = await _authenticate(websocket)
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
