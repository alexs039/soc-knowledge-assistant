import logging
import secrets
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, Request, Security, UploadFile
from fastapi.security import APIKeyHeader
from pydantic import BaseModel, Field

from app.config import Settings, get_settings
from app.embeddings import build_embedder
from app.graph import build_graph
from app.ingest import ALLOWED_EXTENSIONS, load_and_split
from app.llm import build_llm
from app.vectorstore import VectorStore

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("assistant")


# ---------- Schemas ----------
class AskRequest(BaseModel):
    question: str = Field(min_length=3, max_length=1000)


class Source(BaseModel):
    source: str
    section: str
    chunk: int
    score: float
    excerpt: str


class AskResponse(BaseModel):
    answer: str
    sources: list[Source]
    steps: list[str]


class IngestedFile(BaseModel):
    source: str
    chunks: int


# ---------- App setup ----------
def ingest_bytes(store: VectorStore, settings: Settings, filename: str, content: bytes) -> int:
    chunks = load_and_split(filename, content, settings.chunk_size, settings.chunk_overlap)
    return store.add_chunks(chunks)


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    embedder = build_embedder(
        settings.embedding_provider, settings.embedding_model, settings.embedding_cache_dir
    )
    store = VectorStore(settings.qdrant_url, settings.collection_name, embedder)
    llm = app.state.llm if getattr(app.state, "llm", None) else build_llm(settings)

    # Re-index samples at every start: add_chunks replaces the old chunks of a file,
    # so a change in the chunking logic is applied without duplicates.
    if settings.ingest_sample_on_startup:
        for path in sorted(Path(settings.sample_dir).glob("*")):
            if path.suffix.lower() in ALLOWED_EXTENSIONS:
                n = ingest_bytes(store, settings, path.name, path.read_bytes())
                log.info("Indexed sample %s (%d chunks)", path.name, n)

    app.state.settings = settings
    app.state.store = store
    app.state.graph = build_graph(llm, store, settings.top_k, settings.max_rewrites)
    yield


app = FastAPI(
    title="SOC Knowledge Assistant",
    description="RAG assistant that answers security questions from your own documents.",
    version="1.0.0",
    lifespan=lifespan,
)

api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)


def require_api_key(request: Request, key: str | None = Security(api_key_header)) -> None:
    expected = request.app.state.settings.api_key
    if expected and not (key and secrets.compare_digest(key, expected)):
        raise HTTPException(status_code=401, detail="Invalid or missing API key")


# ---------- Routes ----------
@app.get("/health")
def health(request: Request):
    return {"status": "ok", "chunks_indexed": request.app.state.store.count()}


@app.post("/ask", response_model=AskResponse, dependencies=[Depends(require_api_key)])
def ask(body: AskRequest, request: Request):
    result = request.app.state.graph.invoke({"question": body.question, "steps": []})
    return AskResponse(
        answer=result["answer"],
        sources=[
            Source(source=d.source, section=d.section, chunk=d.index, score=d.score, excerpt=d.text[:300])
            for d in result.get("relevant", [])
        ],
        steps=result["steps"],
    )


@app.post("/documents", response_model=list[IngestedFile], dependencies=[Depends(require_api_key)])
async def upload_documents(files: list[UploadFile], request: Request):
    settings: Settings = request.app.state.settings
    results = []
    for f in files:
        name = Path(f.filename or "").name  # strip any path (path traversal)
        if Path(name).suffix.lower() not in ALLOWED_EXTENSIONS:
            raise HTTPException(415, f"{name}: allowed types are {sorted(ALLOWED_EXTENSIONS)}")
        content = await f.read()
        if len(content) > settings.max_upload_mb * 1024 * 1024:
            raise HTTPException(413, f"{name}: file larger than {settings.max_upload_mb} MB")
        try:
            n = ingest_bytes(request.app.state.store, settings, name, content)
        except Exception as exc:  # corrupted PDF, etc.
            raise HTTPException(422, f"{name}: could not be parsed ({exc})") from exc
        results.append(IngestedFile(source=name, chunks=n))
    return results


@app.get("/documents", dependencies=[Depends(require_api_key)])
def list_documents(request: Request):
    return request.app.state.store.list_sources()


@app.delete("/documents/{source}", status_code=204, dependencies=[Depends(require_api_key)])
def delete_document(source: str, request: Request):
    store: VectorStore = request.app.state.store
    if source not in store.list_sources():
        raise HTTPException(404, "Document not found")
    store.delete_source(source)
