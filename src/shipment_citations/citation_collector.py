import hashlib
import uuid
from collections import OrderedDict
from typing import TYPE_CHECKING

from .research_models import CitationNote, CollectedCitation, CollectRequest, CollectResult, ShipmentState

if TYPE_CHECKING:
    from .infrai_client import InfraiClient


def citation_id(note: CitationNote) -> str:
    identity = f"{str(note.source_url).rstrip('/')}\n{note.excerpt.strip().casefold()}"
    return hashlib.sha256(identity.encode()).hexdigest()[:20]


def collapse_exact_duplicates(notes: list[CitationNote]) -> list[tuple[CitationNote, int]]:
    grouped: OrderedDict[str, list[CitationNote]] = OrderedDict()
    for note in notes:
        grouped.setdefault(citation_id(note), []).append(note)

    collapsed = []
    for group in grouped.values():
        # An exception is evidence. Prefer it as the representative when copies disagree on state.
        representative = next((note for note in group if note.event.state == ShipmentState.EXCEPTION), group[0])
        collapsed.append((representative, len(group)))
    return collapsed


async def collect(request: CollectRequest, backend: "InfraiClient") -> CollectResult:
    unique = collapse_exact_duplicates(request.notes)
    texts = [f"{note.title}\n{note.excerpt}" for note, _ in unique]
    embeddings = await backend.embeddings(texts)
    collection = f"logistics-citations-{uuid.uuid4().hex}"
    await backend.create_collection(collection, len(embeddings[0]))
    try:
        vectors = []
        for (note, count), embedding in zip(unique, embeddings, strict=True):
            vectors.append({
                "id": citation_id(note),
                "values": embedding,
                "metadata": {"shipment_id": note.shipment_id, "state": note.event.state.value, "source_url": str(note.source_url), "duplicate_count": count},
            })
        batch_id = hashlib.sha256("|".join(vector["id"] for vector in vectors).encode()).hexdigest()
        await backend.upsert(collection, vectors, batch_id)

        question_embedding = (await backend.embeddings([request.research_question]))[0]
        await backend.query(collection, question_embedding, request.top_k)
        ranked = await backend.rerank(request.research_question, texts, min(request.top_k, len(texts)))
        order = [item["index"] for item in ranked.get("results", [])]
        if not order:
            order = list(range(min(request.top_k, len(unique))))

        citations = []
        for index in order:
            note, count = unique[index]
            citations.append(CollectedCitation(
                citation_id=citation_id(note), source_url=note.source_url, title=note.title,
                excerpt=note.excerpt, shipment_id=note.shipment_id, state=note.event.state,
                proof=note.proof, duplicate_count=count,
            ))
        return CollectResult(
            citations=citations,
            received=len(request.notes),
            exact_duplicates_removed=len(request.notes) - len(unique),
        )
    finally:
        await backend.delete_collection(collection)
