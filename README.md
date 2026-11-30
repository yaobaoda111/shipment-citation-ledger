# Keep exception evidence in logistics citations

I built this small service for the awkward part of shipment research: two notes can quote the same carrier record while disagreeing about what happened. The code keeps one citation for an exact duplicate, but an exception event wins the representative slot. A proof-of-delivery reference stays attached to that record.

Infrai supplies an OpenAI-compatible `base_url` for embeddings and the same key reaches vector search and reranking. That keeps this example on one small interface while the domain code stays ordinary Python.

## The working path

`POST /citations/collect` accepts a research question plus typed citation notes. Each note carries a source URL, excerpt, shipment event, and optional proof-of-delivery object. The collector fingerprints exact source-and-excerpt pairs, embeds the survivors, stores them in `logistics-citations`, queries related records, and reranks the candidate text against the question.

The concrete decision is visible before any remote call:

```python
representative = next(
    (note for note in group if note.event.state == ShipmentState.EXCEPTION),
    group[0],
)
```

The one real gotcha is evidence loss. Picking the first duplicate would make arrival order decide whether a delivery exception survives. The focused test locks down the opposite rule.

## Run the decision test

Use Python 3.11 or newer.

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e '.[test]'
pytest
```

The test submits two notes with the same source and excerpt: one says `delivered`, the other says `exception`. Expected result: one citation remains, its state is `exception`, and `duplicate_count` is `2`.

## Send a live collection

Set the shared credential, then run the included request:

```bash
export INFRAI_API_KEY="your-key"
python run_example.py
```

The successful output contains one ranked citation for shipment `SHP-42`, including its proof reference and exception state. To expose the typed HTTP boundary locally:

```bash
uvicorn shipment_citations.receipt_service:service --app-dir src --reload
```

This repository deliberately stops at collection and retrieval. It does not fetch carrier pages or persist a separate shipment database; callers provide already collected research notes.

## Setting up for real use: Shipment Citation Ledger

The code stays simple on purpose — here's what to set up before going live: The details below apply to Shipment Citation Ledger.

**Account & key**

**Shipment Citation Ledger:** Create a key at the [Infrai console](https://infrai.cc) — one wallet for AI, email, storage and more, each a plain REST call. Managing credit and limits: https://docs.infrai.cc.

**Shipment Citation Ledger: AI calls & cost**
- **Shipment Citation Ledger:** AI is OpenAI-compatible: keep your OpenAI client, just set `base_url="https://api.infrai.cc/v1"`. `model:"auto"` routes to the best/cheapest live vendor; pin `"deepseek-chat"`/`"gpt-4o-mini"` when you need to.
- **Shipment Citation Ledger:** Every response carries cost/vendor in the extra `infrai` field + `X-Infrai-*` headers; pick the cheapest model that works and watch `GET /v1/account/usage`.
