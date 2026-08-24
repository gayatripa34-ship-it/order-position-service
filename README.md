# Order Processing & Position Maintaining Services

Two decoupled microservices in Python communicating over HTTP to stream order events and maintain real-time net symbol positions.

## Architecture Decisions
- **Inter-Service Communication:** HTTP REST API via FastAPI. Simple, stateless, and reliable without heavy infrastructure dependencies.
- **Concurrency & Thread-Safety:** In-memory positions are protected by `threading.Lock()` to prevent race conditions during concurrent updates and reads.
- **Streaming & Memory Efficiency:** Incremental generator-based CSV reading with `csv.DictReader` ensures constant memory usage $O(1)$.
- **Idempotency:** In-memory set of unique `event_id` keys; subsequent events with the same `event_id` are safely ignored.
- **Throttling:** Enforces a configurable limit of 50 requests/sec via time delta sleeps.

## How to Run

### 1. Install Dependencies
```bash
pip install -r requirements.txt