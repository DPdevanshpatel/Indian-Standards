import asyncio
import json
import os
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from ai_pipeline import build_standard_clauses, extract_requirements, recommend_for_requirement
from db import STANDARDS_BUCKET, TENDERS_BUCKET, Database
from dotenv import load_dotenv

load_dotenv()
BASE_DIR = Path(__file__).resolve().parent
db = Database()
SUBSCRIBERS: dict[str, list[asyncio.Queue[str]]] = {}


@asynccontextmanager
async def lifespan(app: FastAPI):
    await db.connect()
    try:
        yield
    finally:
        await db.disconnect()


app = FastAPI(title="IS Advisor API", version="3.0.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

if (BASE_DIR / "css").is_dir():
    app.mount("/css", StaticFiles(directory=str(BASE_DIR / "css")), name="css")
if (BASE_DIR / "js").is_dir():
    app.mount("/js", StaticFiles(directory=str(BASE_DIR / "js")), name="js")


class RequirementItem(BaseModel):
    id: int | str
    page: int = 1
    text: str


class MatchRequest(BaseModel):
    requirements: list[RequirementItem]


async def publish_job(job_id: str, step_index: int, status: str, error: str | None = None) -> None:
    payload = json.dumps(
        {
            "jobId": job_id,
            "stepIndex": step_index,
            "status": status,
            "error": error,
        }
    )
    for queue in list(SUBSCRIBERS.get(job_id, [])):
        await queue.put(payload)


async def run_extraction_worker(job_id: str, filename: str, content: bytes) -> None:
    try:
        await db.update_job_progress(job_id, "running", 0)
        await publish_job(job_id, 0, "running")
        await asyncio.sleep(0.5)

        await db.update_job_progress(job_id, "running", 1)
        await publish_job(job_id, 1, "running")
        reqs = extract_requirements(filename, content)

        await db.save_job_requirements(job_id, reqs, status="extracted")
        await publish_job(job_id, 1, "extracted")
    except Exception as exc:
        await db.update_job_progress(job_id, "failed", 1, error=str(exc))
        await publish_job(job_id, 1, "failed", error=str(exc))


async def run_matching_worker(job_id: str, requirements: list[RequirementItem]) -> None:
    try:
        job = await db.get_job(job_id) or {}
        await db.update_job_progress(job_id, "matching", 2)
        await publish_job(job_id, 2, "matching")
        await asyncio.sleep(0.4)

        await db.update_job_progress(job_id, "matching", 3)
        await publish_job(job_id, 3, "matching")

        enriched: list[dict[str, Any]] = []
        for req in requirements:
            recs = await recommend_for_requirement(req.text, db.match_clauses_by_vector)
            enriched.append(
                {
                    "id": req.id,
                    "page": req.page,
                    "text": req.text,
                    "recommendations": recs,
                }
            )

        await db.update_job_progress(job_id, "matching", 4)
        await publish_job(job_id, 4, "matching")

        report = {
            "jobId": job_id,
            "filename": job.get("filename", "Tender Document"),
            "requirements": enriched,
            "generatedAt": datetime.now(timezone.utc).isoformat(),
            "corpusVersion": "supabase-pgvector-v1",
        }
        await db.save_job_report(job_id, report, step_index=4)
        await publish_job(job_id, 4, "completed")
    except Exception as exc:
        await db.update_job_progress(job_id, "failed", 3, error=str(exc))
        await publish_job(job_id, 3, "failed", error=str(exc))


@app.get("/")
async def root_page() -> FileResponse:
    index_file = BASE_DIR / "index.html"
    if not index_file.exists():
        raise HTTPException(status_code=404, detail="index.html not found in project root.")
    return FileResponse(index_file)


@app.get("/favicon.ico", include_in_schema=False)
async def favicon() -> Response:
    return Response(status_code=204)


@app.post("/api/v1/documents", status_code=202)
async def upload_document(file: UploadFile = File(...)) -> JSONResponse:
    if not file.filename:
        raise HTTPException(status_code=400, detail="No file selected.")

    ext = os.path.splitext(file.filename)[1].lower()
    if ext not in {".pdf", ".docx"}:
        raise HTTPException(status_code=400, detail="Unsupported file type. Upload PDF or DOCX.")

    content = await file.read()
    if not content:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")
    if len(content) > 50 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="File exceeds the 50 MB size limit.")

    temp_id = str(os.urandom(8).hex())
    object_path = f"{temp_id}/{Path(file.filename).name}"
    storage_path = await db.upload_file(TENDERS_BUCKET, object_path, content, file.content_type or "application/octet-stream")
    job_id = await db.create_job(file.filename, storage_path)
    SUBSCRIBERS[job_id] = []

    asyncio.create_task(run_extraction_worker(job_id, file.filename, content))
    return JSONResponse({"jobId": job_id}, status_code=202)


@app.get("/api/v1/jobs/{job_id}/stream")
async def stream_job(job_id: str, request: Request) -> StreamingResponse:
    job = await db.get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found.")

    queue: asyncio.Queue[str] = asyncio.Queue()
    SUBSCRIBERS.setdefault(job_id, []).append(queue)

    async def event_stream():
        try:
            snapshot = json.dumps(
                {
                    "jobId": job_id,
                    "stepIndex": job["stepIndex"],
                    "status": job["status"],
                    "error": job.get("error"),
                }
            )
            yield f"data: {snapshot}\n\n"

            while True:
                if await request.is_disconnected():
                    break
                try:
                    msg = await asyncio.wait_for(queue.get(), timeout=10.0)
                    yield f"data: {msg}\n\n"
                except asyncio.TimeoutError:
                    yield ": keep-alive\n\n"
        finally:
            if queue in SUBSCRIBERS.get(job_id, []):
                SUBSCRIBERS[job_id].remove(queue)

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@app.get("/api/v1/jobs/{job_id}")
async def get_job(job_id: str) -> dict[str, Any]:
    job = await db.get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found.")
    return job


@app.post("/api/v1/jobs/{job_id}/match", status_code=202)
async def start_match_job(job_id: str, body: MatchRequest) -> JSONResponse:
    job = await db.get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found.")
    if not body.requirements:
        raise HTTPException(status_code=400, detail="At least one requirement is needed to match standards.")

    await db.update_job_progress(job_id, "matching", 2)
    asyncio.create_task(run_matching_worker(job_id, body.requirements))
    return JSONResponse({"jobId": job_id, "status": "matching"}, status_code=202)


@app.get("/api/v1/admin/health")
async def get_admin_health() -> list[dict[str, Any]]:
    return await db.get_health_metrics()


@app.get("/api/v1/admin/standards")
async def get_admin_standards() -> list[dict[str, Any]]:
    return await db.list_standards()


@app.post("/api/v1/admin/standards", status_code=201)
async def create_admin_standard(
    number: str = Form(...),
    title: str = Form(...),
    status: str = Form("Active"),
    file: UploadFile | None = File(default=None),
) -> dict[str, Any]:
    file_bytes: bytes | None = None
    filename: str | None = None
    storage_path: str | None = None

    if file and file.filename:
        filename = Path(file.filename).name
        file_bytes = await file.read()
        if file_bytes:
            object_path = f"{os.urandom(6).hex()}/{filename}"
            storage_path = await db.upload_file(
                STANDARDS_BUCKET,
                object_path,
                file_bytes,
                file.content_type or "application/pdf",
            )

    clauses = await build_standard_clauses(number.strip(), title.strip(), file_bytes, filename)
    return await db.create_standard_with_clauses(
        number=number.strip(),
        title=title.strip(),
        status=status.strip(),
        storage_path=storage_path,
        clauses=clauses,
    )