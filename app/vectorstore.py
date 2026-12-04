"""Thin wrapper around Qdrant (server in Docker, in-memory for tests/local dev)."""

import uuid
from dataclasses import dataclass

from qdrant_client import QdrantClient
from qdrant_client.http import models as qm

from app.embeddings import Embedder
from app.ingest import Chunk


@dataclass
class SearchHit:
    text: str
    source: str
    index: int
    score: float
    section: str = ""


class VectorStore:
    def __init__(self, url: str, collection: str, embedder: Embedder):
        self.client = QdrantClient(location=":memory:") if url == ":memory:" else QdrantClient(url=url)
        self.collection = collection
        self.embedder = embedder
        self._ensure_collection()

    def _ensure_collection(self) -> None:
        if not self.client.collection_exists(self.collection):
            self.client.create_collection(
                self.collection,
                vectors_config=qm.VectorParams(size=self.embedder.dim, distance=qm.Distance.COSINE),
            )

    def _source_filter(self, source: str) -> qm.Filter:
        return qm.Filter(must=[qm.FieldCondition(key="source", match=qm.MatchValue(value=source))])

    def add_chunks(self, chunks: list[Chunk]) -> int:
        if not chunks:
            return 0
        # Re-ingesting a file replaces its previous chunks
        for source in {c.source for c in chunks}:
            self.delete_source(source)
        vectors = self.embedder.embed([c.text for c in chunks])
        points = [
            qm.PointStruct(
                id=str(uuid.uuid5(uuid.NAMESPACE_URL, f"{c.source}#{c.index}")),
                vector=v,
                payload={"text": c.text, "source": c.source, "index": c.index, "section": c.section},
            )
            for c, v in zip(chunks, vectors)
        ]
        self.client.upsert(self.collection, points=points)
        return len(points)

    def search(self, query: str, k: int = 4) -> list[SearchHit]:
        vector = self.embedder.embed([query])[0]
        result = self.client.query_points(self.collection, query=vector, limit=k, with_payload=True)
        return [
            SearchHit(
                text=p.payload["text"],
                source=p.payload["source"],
                index=p.payload["index"],
                score=round(p.score, 4),
                section=p.payload.get("section", ""),
            )
            for p in result.points
        ]

    def list_sources(self) -> dict[str, int]:
        counts: dict[str, int] = {}
        offset = None
        while True:
            points, offset = self.client.scroll(
                self.collection, limit=256, offset=offset, with_payload=["source"]
            )
            for p in points:
                counts[p.payload["source"]] = counts.get(p.payload["source"], 0) + 1
            if offset is None:
                return counts

    def delete_source(self, source: str) -> None:
        self.client.delete(self.collection, points_selector=qm.FilterSelector(filter=self._source_filter(source)))

    def count(self) -> int:
        return self.client.count(self.collection).count
