import os
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI, HTTPException, Query, Request
from pydantic import BaseModel, Field

from crawler.hatc.algorithms.retrieval.engine import TamoSearchEngine
from crawler.hatc.algorithms.retrieval.page_indexer import PageStorageIndexer
from crawler.hatc.algorithms.retrieval.snippet import QueryAwareSnippetGenerator
from crawler.hatc.storage.database import Database
from crawler.hatc.storage.page_storage import PageStorage
from crawler.hatc.storage.repository import PageRepository


class SearchRequest(BaseModel):
    query: str = Field(min_length=1, max_length=500)
    top_k: int = Field(default=10, ge=1, le=50)


def create_search_result(
    result: Any, query: str, snippets: QueryAwareSnippetGenerator
) -> dict:
    page = result.page

    snippet = snippets.generate(
        query=query,
        content=page.content,
        description=page.description,
    )

    return {
        "rank": result.rank,
        "title": page.title or "Untitled page",
        "url": page.url,
        "snippet": snippet,
        "scores": {
            "hybrid": result.score,
            "bm25": result.bm25_score,
            "quality": result.quality_score,
            "coverage": result.coverage_score,
            "proximity": result.proximity_score,
        },
    }


@asynccontextmanager
async def lifespan(app: FastAPI):
    database = Database.from_env()

    try:
        database.connect()

        collection_name = os.getenv(
            "MONGODB_COLLECTION",
            "crawled_pages",
        )

        collection = database.get_collection(collection_name)

        repository = PageRepository(collection)
        repository.create_indexes()

        storage = PageStorage(repository)

        indexer = PageStorageIndexer(
            storage=storage,
            page_size=100,
        )

        engine = TamoSearchEngine(indexer)
        indexed_count = engine.refresh()

        app.state.database = database
        app.state.engine = engine
        app.state.snippets = QueryAwareSnippetGenerator(
            max_length=300,
            context_chars=100,
            min_match_length=2,
        )

        print(f"TamoSearch API ready. Indexed documents: {indexed_count}")

        yield

    finally:
        database.close()


app = FastAPI(
    title="TamoSearch API",
    description="General-purpose web search powered by TamoSearch.",
    version="1.0.0",
    lifespan=lifespan,
)


@app.get("/")
def root():
    return {
        "name": "TamoSearch API",
        "version": "1.0.0",
        "status": "running",
        "docs": "/docs",
    }


@app.get("/health")
def health(request: Request):
    engine = request.app.state.engine

    return {
        "status": "healthy",
        "search_ready": engine.is_ready,
        "indexed_documents": engine.indexed_documents,
    }


def perform_search(request: Request, query: str, top_k: int):
    query = query.strip()

    if not query:
        raise HTTPException(
            status_code=422,
            detail="Search query cannot be empty.",
        )

    engine = request.app.state.engine
    snippets = request.app.state.snippets

    try:
        response = engine.search(
            query=query,
            top_k=top_k,
        )

        return {
            "query": response.query,
            "indexed_documents": response.indexed_documents,
            "result_count": response.result_count,
            "results": [
                create_search_result(result, response.query, snippets)
                for result in response.results
            ],
        }

    except RuntimeError as exc:
        raise HTTPException(
            status_code=503,
            detail=str(exc),
        ) from exc


@app.get("/search")
def search_get(
    request: Request,
    q: str = Query(min_length=1, max_length=500),
    top_k: int = Query(default=10, ge=1, le=50),
):
    return perform_search(request, q, top_k)


@app.post("/search")
def search_post(
    payload: SearchRequest,
    request: Request,
):
    return perform_search(
        request,
        payload.query,
        payload.top_k,
    )
