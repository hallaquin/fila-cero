from fastapi import APIRouter, Depends, WebSocket, WebSocketDisconnect
from sqlalchemy.orm import Session

from ..database import SessionLocal, get_db
from ..queue_service import board, services_with_queue
from ..realtime import manager
from ..schemas import Board, ServiceWithQueue

router = APIRouter(prefix="/api", tags=["Público"])


@router.get("/services", response_model=list[ServiceWithQueue])
def list_services(db: Session = Depends(get_db)):
    return services_with_queue(db)


@router.get("/board", response_model=Board)
def get_board(db: Session = Depends(get_db)):
    """Last called tickets and queue length per service, for the waiting-room screen."""
    return board(db)


ws_router = APIRouter()


@ws_router.websocket("/ws/board")
async def board_socket(ws: WebSocket):
    if not await manager.connect("board", ws):
        return
    with SessionLocal() as db:
        await ws.send_json({"type": "board", "data": board(db).model_dump(mode="json")})
    try:
        while True:
            await ws.receive_text()
    except WebSocketDisconnect:
        manager.disconnect("board", ws)
