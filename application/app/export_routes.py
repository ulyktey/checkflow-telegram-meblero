"""Authenticated, versioned JSON exports for reviewer-confirmed receipt data."""

from datetime import date, datetime, timezone

from fastapi import APIRouter, Query
from fastapi.responses import JSONResponse, StreamingResponse
from starlette.concurrency import run_in_threadpool

from shared.export_store import EXPORT_STATUSES, export_receipts
from shared.xlsx_export import export_projects_xlsx

router = APIRouter(prefix="/api/v1/exports", tags=["Exports"])


@router.get("/projects.xlsx")
async def projects_xlsx_export(
    project_ids: list[int] = Query(alias="project_id", min_length=1, max_length=100),
    date_from: date | None = None,
    date_to: date | None = None,
):
    try:
        contents = await run_in_threadpool(export_projects_xlsx, project_ids, date_from, date_to)
        return StreamingResponse(
            iter([contents]),
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": 'attachment; filename="project-receipts.xlsx"',
                     "Cache-Control": "private, no-store"},
        )
    except ValueError as exc:
        code = str(exc)
        status_code = 404 if code == "project_not_found" else 422
        return JSONResponse(status_code=status_code, content={"code": code,
                              "message": "Проєкт не знайдено." if status_code == 404 else "Некоректний період." if code == "invalid_date_range" else "Оберіть проєкти для експорту."})
    except Exception:
        return JSONResponse(status_code=503, content={"code": "storage_unavailable", "message": "Не вдалося підготувати Excel-експорт."})


@router.get("/receipts.json")
async def receipts_json_export(
    project_id: int | None = Query(default=None, gt=0),
    date_from: date | None = None,
    date_to: date | None = None,
    status: str = "all",
    limit: int = Query(default=500, ge=1, le=1000),
    offset: int = Query(default=0, ge=0),
) -> JSONResponse:
    if status not in EXPORT_STATUSES:
        return JSONResponse(
            status_code=422,
            content={"code": "invalid_export_status", "message": "Choose a supported receipt status."},
        )
    try:
        payload = await run_in_threadpool(export_receipts, project_id, date_from, date_to, status, limit, offset)
        payload["exported_at"] = datetime.now(timezone.utc).isoformat()
        return JSONResponse(
            content=payload,
            headers={"Content-Disposition": 'attachment; filename="receipt-inbox-export-v1.json"',
                     "Cache-Control": "private, no-store"},
        )
    except ValueError as exc:
        if str(exc) == "invalid_date_range":
            return JSONResponse(status_code=422, content={"code": "invalid_date_range", "message": "Start date must be on or before end date."})
        return JSONResponse(status_code=422, content={"code": "invalid_export_status", "message": "Choose a supported receipt status."})
    except Exception:
        return JSONResponse(status_code=503, content={"code": "storage_unavailable", "message": "Receipt export is unavailable."})
