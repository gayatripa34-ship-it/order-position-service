import argparse
import csv
import logging
import os
import sys
import time
from typing import Optional, Dict, Any
import requests

# Configure Logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] [OrderService] %(message)s"
)
logger = logging.getLogger("OrderService")

def validate_row(row: Dict[str, str], row_num: int) -> Optional[Dict[str, Any]]:
    event_id = row.get("event_id", "").strip()
    symbol = row.get("symbol", "").strip()
    tx_type = row.get("transaction_type", "").strip()
    qty_str = row.get("quantity", "").strip()

    if not event_id:
        logger.warning(f"Row {row_num} skipped: 'event_id' is missing or blank.")
        return None

    if not symbol:
        logger.warning(f"Row {row_num} (ID: {event_id}) skipped: 'symbol' is missing or blank.")
        return None

    if tx_type not in ("BUY", "SELL"):
        logger.warning(f"Row {row_num} (ID: {event_id}) skipped: Invalid transaction_type '{tx_type}'. Must be BUY or SELL.")
        return None

    if not qty_str:
        logger.warning(f"Row {row_num} (ID: {event_id}) skipped: 'quantity' is missing or blank.")
        return None

    try:
        qty = int(qty_str)
        if qty <= 0:
            logger.warning(f"Row {row_num} (ID: {event_id}) skipped: 'quantity' must be a positive integer (got {qty}).")
            return None
    except ValueError:
        logger.warning(f"Row {row_num} (ID: {event_id}) skipped: 'quantity' is not a valid integer ('{qty_str}').")
        return None

    return {
        "event_id": event_id,
        "symbol": symbol,
        "transaction_type": tx_type,
        "quantity": qty
    }

def process_csv(file_path: str, target_url: str, rate_limit: float = 50.0):
    if not os.path.exists(file_path):
        logger.error(f"Input file not found: {file_path}")
        sys.exit(1)

    min_interval = 1.0 / rate_limit
    endpoint = f"{target_url.rstrip('/')}/events"

    logger.info(f"Starting stream processing of '{file_path}' -> {endpoint} (Max {rate_limit} req/s)")

    total_rows = 0
    accepted_rows = 0
    rejected_rows = 0
    successfully_sent = 0

    with open(file_path, mode="r", encoding="utf-8") as f:
        reader = csv.DictReader(f)

        for row_num, row in enumerate(reader, start=2):
            total_rows += 1
            start_time = time.time()

            event = validate_row(row, row_num)
            if event is None:
                rejected_rows += 1
                continue

            accepted_rows += 1

            try:
                response = requests.post(endpoint, json=event, timeout=5)
                if response.status_code == 200:
                    successfully_sent += 1
                    logger.info(f"Successfully sent event: {event['event_id']}")
                else:
                    logger.error(f"Failed to send {event['event_id']} | Status: {response.status_code} | Body: {response.text}")
            except requests.exceptions.RequestException as e:
                logger.error(f"Connection error sending {event['event_id']}: {e}")

            elapsed = time.time() - start_time
            sleep_needed = min_interval - elapsed
            if sleep_needed > 0:
                time.sleep(sleep_needed)

    logger.info("================ Processing Summary ================")
    logger.info(f"Total Rows Read: {total_rows}")
    logger.info(f"Valid Rows: {accepted_rows}")
    logger.info(f"Invalid/Skipped Rows: {rejected_rows}")
    logger.info(f"Successfully Transmitted: {successfully_sent}")
    logger.info("Input processing complete.")

def main():
    parser = argparse.ArgumentParser(description="Order Update Streamer Service")
    parser.add_argument("--file", type=str, default="order_updates.csv", help="Path to input CSV file")
    parser.add_argument("--target-url", type=str, default="http://127.0.0.1:8000", help="Base URL of Position Service")
    parser.add_argument("--rate-limit", type=float, default=50.0, help="Max events emitted per second")
    args = parser.parse_args()

    process_csv(args.file, args.target_url, args.rate_limit)

if __name__ == "__main__":
    main()