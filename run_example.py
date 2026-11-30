import asyncio
import json

from shipment_citations.citation_collector import collect
from shipment_citations.infrai_client import InfraiClient
from shipment_citations.research_models import CollectRequest


async def main() -> None:
    request = CollectRequest.model_validate({
        "research_question": "Which shipment records contain delivery exceptions?",
        "notes": [{
            "source_url": "https://carrier.example/research/SHP-42",
            "title": "Depot event log",
            "excerpt": "The parcel reached the depot; the signature did not match the manifest.",
            "shipment_id": "SHP-42",
            "event": {"occurred_at": "2026-09-04T09:03:00Z", "state": "exception", "location": "Shanghai depot", "note": "Signature mismatch"},
            "proof": {"object_uri": "https://records.example/pod/SHP-42.pdf", "signed_by": "Receiving desk", "received_at": "2026-09-04T09:00:00Z", "sha256": "a" * 64},
        }],
        "top_k": 3,
    })
    client = InfraiClient()
    try:
        result = await collect(request, client)
        print(json.dumps(result.model_dump(mode="json"), indent=2))
    finally:
        await client.close()


if __name__ == "__main__":
    asyncio.run(main())

