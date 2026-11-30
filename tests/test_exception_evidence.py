from shipment_citations.citation_collector import collapse_exact_duplicates
from shipment_citations.research_models import CitationNote, ShipmentEvent, ShipmentState


def test_duplicate_notes_keep_the_exception_as_evidence() -> None:
    common = {
        "source_url": "https://carrier.example/events/SHP-42",
        "title": "Carrier scan",
        "excerpt": "Delivery scan recorded at the depot.",
        "shipment_id": "SHP-42",
    }
    delivered = CitationNote(**common, event=ShipmentEvent(
        occurred_at="2026-09-04T09:00:00Z", state=ShipmentState.DELIVERED,
        location="Shanghai depot", note="Delivery scan",
    ))
    exception = CitationNote(**common, event=ShipmentEvent(
        occurred_at="2026-09-04T09:03:00Z", state=ShipmentState.EXCEPTION,
        location="Shanghai depot", note="Signature could not be matched",
    ))

    collapsed = collapse_exact_duplicates([delivered, exception])

    assert len(collapsed) == 1
    assert collapsed[0][0].event.state is ShipmentState.EXCEPTION
    assert collapsed[0][1] == 2

