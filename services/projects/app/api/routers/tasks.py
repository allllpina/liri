from fastapi import APIRouter, Depends, Request

from app.api.deps import get_board_service, get_task_service, get_user_data
from app.schemas.projects import TaskCreate, TaskDocument, TaskMove, TaskUpdate
from app.services.board_service import BoardService
from app.services.task_service import TaskService

router = APIRouter(tags=["Tasks"])


@router.post("/boards/{board_id}/tasks", response_model=TaskDocument, status_code=201)
async def create_task(
    task: TaskCreate,
    board_id: str,
    request: Request,
    user_data: dict = Depends(get_user_data),
    service: BoardService = Depends(get_board_service),  # <-- BoardService!
):
    user_id = user_data["user_data"]["id"]
    new_task = await service.create_task_in_board(task, board_id, user_id)

    await request.app.state.SOCKETS.broadcast(
        room=new_task.project_id,
        message={
            "category": "tasks",
            "content": new_task.model_dump(),
            "operation": "create",
        },
    )
    return new_task


@router.get("/tasks/{task_id}", response_model=TaskDocument)
async def get_task(
    task_id: str,
    user_data: dict = Depends(get_user_data),
    service: TaskService = Depends(get_task_service),
):
    user_id = user_data["user_data"]["id"]
    return await service.get_task_for_view(task_id, user_id)


@router.patch("/tasks/{task_id}", response_model=TaskDocument)
async def edit_task(
    task_update: TaskUpdate,
    task_id: str,
    request: Request,
    user_data: dict = Depends(get_user_data),
    service: TaskService = Depends(get_task_service),  # <-- TaskService!
):
    user_id = user_data["user_data"]["id"]
    updated_task = await service.update_task(task_id, task_update, user_id)

    await request.app.state.SOCKETS.broadcast(
        room=updated_task.project_id,
        message={
            "category": "tasks",
            "content": updated_task.model_dump(),
            "operation": "edit",
        },
    )
    return updated_task


@router.delete("/tasks/{task_id}")
async def delete_task(
    task_id: str,
    request: Request,
    user_data: dict = Depends(get_user_data),
    # Використовуємо BoardService, бо треба видалити ID зі списку дошки
    service: BoardService = Depends(get_board_service),
    # Але нам треба отримати TaskService, щоб дізнатись project_id перед видаленням
    task_service: TaskService = Depends(get_task_service),
):
    user_id = user_data["user_data"]["id"]

    # Отримуємо таск, щоб знати project_id
    task_doc = await task_service.get_task(task_id, user_id)
    project_id = task_doc.project_id

    # Видаляємо через BoardService
    result = await service.delete_task(task_id, user_id)

    await request.app.state.SOCKETS.broadcast(
        room=project_id,
        message={
            "category": "tasks",
            "content": {"id": task_id},
            "operation": "delete",
        },
    )
    return result


@router.post("/tasks/{task_id}/move")
async def move_task(
    task_id: str,
    move_data: TaskMove,
    request: Request,
    user_data: dict = Depends(get_user_data),
    service: BoardService = Depends(get_board_service),
    task_service: TaskService = Depends(get_task_service),
):
    user_id = user_data["user_data"]["id"]

    # The task knows which board it is on; the client only says where it goes.
    task = await task_service.get_task(task_id, user_id)

    await service.move_task_between_boards(
        task_id=task_id,
        giver_board_id=task.board_id,
        receiver_board_id=move_data.to_board_id,
        user_id=user_id,
    )

    await request.app.state.SOCKETS.broadcast(
        room=task.project_id,
        message={
            "category": "tasks",
            "content": {
                "task_id": task_id,
                "from_board_id": task.board_id,
                "to_board_id": move_data.to_board_id,
            },
            "operation": "move",
        },
    )
    return {"status": "success"}
