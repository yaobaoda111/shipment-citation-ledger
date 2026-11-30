from fastapi import FastAPI, HTTPException

from .citation_collector import collect
from .infrai_client import InfraiClient, InfraiError
from .research_models import CollectRequest, CollectResult

service = FastAPI(title="Shipment Citation Ledger")


@service.post("/citations/collect", response_model=CollectResult)
async def collect_citations(request: CollectRequest) -> CollectResult:
    client = InfraiClient()
    try:
        return await collect(request, client)
    except InfraiError as exc:
        status = exc.status_code if 400 <= exc.status_code < 500 else 502
        raise HTTPException(status_code=status, detail={"code": exc.code, "message": str(exc)}) from exc
    finally:
        await client.close()

