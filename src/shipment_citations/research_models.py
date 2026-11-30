from enum import StrEnum

from pydantic import BaseModel, Field, HttpUrl


class ShipmentState(StrEnum):
    IN_TRANSIT = "in_transit"
    DELIVERED = "delivered"
    EXCEPTION = "exception"


class ShipmentEvent(BaseModel):
    occurred_at: str
    state: ShipmentState
    location: str
    note: str


class ProofOfDelivery(BaseModel):
    object_uri: HttpUrl
    signed_by: str
    received_at: str
    sha256: str = Field(pattern=r"^[0-9a-f]{64}$")


class CitationNote(BaseModel):
    source_url: HttpUrl
    title: str
    excerpt: str
    shipment_id: str
    event: ShipmentEvent
    proof: ProofOfDelivery | None = None


class CollectRequest(BaseModel):
    research_question: str
    notes: list[CitationNote] = Field(min_length=1)
    top_k: int = Field(default=5, ge=1, le=20)


class CollectedCitation(BaseModel):
    citation_id: str
    source_url: HttpUrl
    title: str
    excerpt: str
    shipment_id: str
    state: ShipmentState
    proof: ProofOfDelivery | None
    duplicate_count: int


class CollectResult(BaseModel):
    citations: list[CollectedCitation]
    received: int
    exact_duplicates_removed: int

