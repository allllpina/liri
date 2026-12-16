from fastapi import APIRouter, Depends, Request

from app.api.deps import get_board_service, get_user_data
from app.schemas.projects import BoardCreate, BoardDocument, BoardUpdate
from app.services.board_service import BoardService

router = APIRouter(tags=["Boards"])


@router.post("/pages/{page_id}/boards", response_model=BoardDocument, status_code=201)
async def create_board(
    board: BoardCreate,
    page_id: str,
    request: Request,
    user_data: dict = Depends(get_user_data),
    service: BoardService = Depends(get_board_service),
):
    user_id = user_data["user_data"]["id"]
    new_board = await service.create_board(board, page_id, user_id)

    await request.app.state.SOCKETS.broadcast(
        room=new_board.project_id,
        message={
            "category": "boards",
            "content": new_board.model_dump(),
            "operation": "create",
        },
    )
    return new_board


@router.get("/boards/{board_id}", response_model=BoardDocument)
async def get_board(
    board_id: str,
    user_data: dict = Depends(get_user_data),
    service: BoardService = Depends(get_board_service),
):
    user_id = user_data["user_data"]["id"]
    return await service.get_board(board_id, user_id)


@router.patch("/boards/{board_id}", response_model=BoardDocument)
async def edit_board(
    board: BoardUpdate,
    board_id: str,
    request: Request,
    user_data: dict = Depends(get_user_data),
    service: BoardService = Depends(get_board_service),
):
    user_id = user_data["user_data"]["id"]
    # Оновлюємо
    updated_board = await service.update_board(board_id, board, user_id)

    await request.app.state.SOCKETS.broadcast(
        room=updated_board.project_id,
        message={
            "category": "boards",
            "content": updated_board.model_dump(),
            "operation": "edit",
        },
    )
    return updated_board


@router.delete("/boards/{board_id}")
async def delete_board(
    board_id: str,
    request: Request,
    user_data: dict = Depends(get_user_data),
    service: BoardService = Depends(get_board_service),
):
    user_id = user_data["user_data"]["id"]

    # 1. Отримуємо дошку, щоб знати project_id для вебсокети
    board_doc = await service.get_board(board_id, user_id)
    project_id = board_doc.project_id

    # 2. Видаляємо
    result = await service.delete_board(board_id, user_id)

    await request.app.state.SOCKETS.broadcast(
        room=project_id,
        message={
            "category": "boards",
            "content": {"id": board_id},
            "operation": "delete",
        },
    )
    return result
