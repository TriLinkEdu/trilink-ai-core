import asyncio
import logging
import os
import tempfile
from urllib.parse import urlsplit

import httpx
from fastapi import APIRouter, BackgroundTasks, HTTPException
from pydantic import BaseModel, Field

from config.settings import Settings

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/ingestion", tags=["ingestion"])

MAX_PDF_BYTES = 100 * 1024 * 1024
MAX_REDIRECTS = 5


class IngestionRequest(BaseModel):
    pdf_url: str
    subject: str = Field(min_length=1, max_length=60)
    grade: int = Field(ge=1, le=12)


def is_allowed_url(url: str) -> bool:
    """Only fetch from configured hosts, so this service cannot be used to probe the network."""
    parts = urlsplit(url)
    allowed = {h.strip().lower() for h in Settings().INGESTION_ALLOWED_HOSTS.split(",") if h.strip()}
    return parts.scheme in ("http", "https") and (parts.hostname or "").lower() in allowed


async def download_pdf(url: str, destination: str) -> None:
    async with httpx.AsyncClient(timeout=300.0) as client:
        for _ in range(MAX_REDIRECTS + 1):
            async with client.stream("GET", url) as response:
                if response.is_redirect:
                    url = str(response.url.join(response.headers["location"]))
                    if not is_allowed_url(url):
                        raise ValueError("Redirected to a host that is not allowed")
                    continue
                response.raise_for_status()
                size = 0
                with open(destination, "wb") as f:
                    async for chunk in response.aiter_bytes():
                        size += len(chunk)
                        if size > MAX_PDF_BYTES:
                            raise ValueError("PDF is larger than the ingestion limit")
                        f.write(chunk)
                return
    raise ValueError("Too many redirects")


async def _download_and_ingest(url: str, subject: str, grade: int):
    handle, tmp_path = tempfile.mkstemp(suffix=".pdf")
    os.close(handle)
    try:
        await download_pdf(url, tmp_path)
        from scripts.ingest_textbook import run
        await run(tmp_path, subject, grade, dry_run=False, no_content=False)
        logger.info("Ingestion completed for %s grade %s", subject, grade)
    except Exception:
        logger.exception("Ingestion failed for %s grade %s", subject, grade)
    finally:
        if os.path.exists(tmp_path):
            os.remove(tmp_path)


def _ingest_in_worker(url: str, subject: str, grade: int) -> None:
    # A sync task runs in a worker thread, so parsing and embedding do not stall other requests.
    asyncio.run(_download_and_ingest(url, subject, grade))


@router.post("/trigger")
async def trigger_ingestion(body: IngestionRequest, background_tasks: BackgroundTasks):
    """
    Trigger an asynchronous textbook ingestion pipeline.
    Downloads the PDF, extracts text, detects topics, seeds the DB,
    generates embeddings, and generates AI lessons/questions in the background.
    """
    if not is_allowed_url(body.pdf_url):
        raise HTTPException(status_code=400, detail="pdf_url host is not in INGESTION_ALLOWED_HOSTS")
    background_tasks.add_task(_ingest_in_worker, body.pdf_url, body.subject, body.grade)
    return {"status": "accepted", "message": "Textbook ingestion started in the background."}
