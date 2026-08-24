import argparse
import logging
import threading
from typing import Dict, Set
from fastapi import FastAPI, HTTPException, status
from pydantic import BaseModel, Field
import uvicorn

# Configure Logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] [PositionService] %(message)s"
)
logger = logging.getLogger("PositionService")

app = FastAPI(title="Position Maintaining Service")

# Event Schema
class OrderEvent(BaseModel):
    event_id: str = Field(..., min_length=1)
    symbol: str = Field(..., min_length=1)
    transaction_type: str = Field(...)
    quantity: int = Field(..., gt=0)

# In-Memory State & Lock
lock = threading.Lock()
processed_event_ids: Set[str] = set()
positions: Dict[str, int] = {}

@app.post("/events", status_code=status.HTTP_200_OK)
def receive_event(event: OrderEvent):
    """
    Receives an order event, checks for duplicates,
    and updates symbol net position safely.
    """
    if event.transaction_type not in ("BUY", "SELL"):
        logger.warning(f"Rejected event {event.event_id}: Invalid transaction_type '{event.transaction_type}'")
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="transaction_type must be either 'BUY' or 'SELL'"
        )

    with lock:
        if event.event_id in processed_event_ids:
            logger.info(f"Duplicate event ignored: {event.event_id}")
            return {"status": "ignored", "reason": "duplicate_event_id", "event_id": event.event_id}

        processed_event_ids.add(event.event_id)
        current_qty = positions.get(event.symbol, 0)

        if event.transaction_type == "BUY":
            positions[event.symbol] = current_qty + event.quantity
        elif event.transaction_type == "SELL":
            positions[event.symbol] = current_qty - event.quantity

        logger.info(
            f"Processed {event.event_id} | {event.symbol} {event.transaction_type} {event.quantity} | "
            f"Net Position: {positions[event.symbol]}"
        )

    return {"status": "accepted", "event_id": event.event_id, "symbol": event.symbol}

@app.get("/position")
def get_positions():
    """
    Returns the current position for every symbol seen in an accepted event.
    """
    with lock:
        return dict(positions)

@app.post("/reset-state", status_code=status.HTTP_200_OK)
def reset_state():
    """Helper endpoint to reset in-memory state during automated tests."""
    with lock:
        processed_event_ids.clear()
        positions.clear()
    return {"status": "reset"}

def main():
    parser = argparse.ArgumentParser(description="Run Position Maintaining Service")
    parser.add_argument("--host", type=str, default="127.0.0.1", help="Host address")
    parser.add_argument("--port", type=int, default=8000, help="Port to listen on")
    args = parser.parse_args()

    logger.info(f"Starting Position Service on {args.host}:{args.port}")
    uvicorn.run(app, host=args.host, port=args.port, log_level="warning")

if __name__ == "__main__":
    main()