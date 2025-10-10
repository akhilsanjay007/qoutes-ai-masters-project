import time
from fastapi import APIRouter
from fastapi.responses import JSONResponse

from app.models.schemas import TraditionsResponse
from app.services.metrics import START_TIME, snapshot


router = APIRouter()


@router.get("/version")
async def version():
    return {"version": "0.1.0", "uptime": round(time.time() - START_TIME, 3)}


@router.get("/metrics")
async def metrics():
    return JSONResponse(snapshot())


