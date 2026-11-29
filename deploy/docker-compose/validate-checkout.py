#!/usr/bin/env python3
"""Run isolated Sock Shop checkout sessions against a local Compose stack."""

import argparse
import concurrent.futures
import http.cookiejar
import json
import math
from pathlib import Path
import subprocess
import sys
import time
import urllib.error
import urllib.request
import uuid


def request(opener, base, path, method="GET", payload=None, expected=200):
    data = None if payload is None else json.dumps(payload).encode()
    headers = {} if data is None else {"Content-Type": "application/json"}
    try:
        with opener.open(
            urllib.request.Request(base + path, data, headers, method=method),
            timeout=15,
        ) as response:
            if response.status != expected:
                raise RuntimeError(f"{method} {path}: HTTP {response.status}, expected {expected}")
            return response.read()
    except urllib.error.HTTPError as error:
        raise RuntimeError(f"{method} {path}: HTTP {error.code}") from error


def checkout(base, sku):
    started = time.monotonic()
    opener = urllib.request.build_opener(
        urllib.request.ProxyHandler({}),
        urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()),
    )
    request(opener, base, "/cart", "POST", {"id": sku["id"]}, 201)
    username = "validation-" + uuid.uuid4().hex
    customer = json.loads(request(opener, base, "/register", "POST", {
        "username": username, "password": uuid.uuid4().hex,
        "email": username + "@example.invalid", "firstName": "Demo", "lastName": "Shopper",
    }))
    cart = json.loads(request(opener, base, "/cart"))
    if not any(item["itemId"] == sku["id"] and item["quantity"] == 1 for item in cart):
        raise RuntimeError("Guest cart item missing after registration")
    request(opener, base, "/addresses", "POST", {
        "number": "1", "street": "Demo Street", "city": "Test City",
        "postcode": "00000", "country": "US",
    })
    request(opener, base, "/cards", "POST", {
        "longNum": "4242424242424242", "expires": "12/30", "ccv": "123",
    })
    order = json.loads(request(opener, base, "/orders", "POST", {}, 201))
    history = json.loads(request(opener, base, "/orders", expected=201))
    if not history or not any(
        any(item["itemId"] == sku["id"] for item in entry["items"])
        for entry in history
    ):
        raise RuntimeError("Purchased catalogue SKU missing from order history")
    if not order["shipment"]["id"] or not math.isclose(
        order["total"], sku["price"] + 4.99, abs_tol=0.01
    ):
        raise RuntimeError("Checkout returned an incomplete order")
    return (time.monotonic() - started) * 1000, {
        "customer_id": customer["id"], "shipment_id": order["shipment"]["id"]
    }



def verify_storage(project, sku, receipts):
    directory = Path(__file__).resolve().parent
    compose = [
        "docker", "compose", "-p", project,
        "-f", str(directory / "docker-compose.yml"), "-f", str(directory / "rust.yml"),
    ]

    def query(service, collection, predicate):
        script = (
            f"db.getSiblingDB('data').{collection}.countDocuments("
            f"{json.dumps(predicate)})"
        )
        result = subprocess.check_output(
            compose + ["exec", "-T", "-e", "HOME=/tmp", service, "mongosh", "--quiet", "--eval", script],
            text=True,
        )
        return int(result.strip())

    customers = [receipt["customer_id"] for receipt in receipts]
    shipments = [receipt["shipment_id"] for receipt in receipts]
    if len(set(customers)) != len(receipts) or len(set(shipments)) != len(receipts):
        raise RuntimeError("Checkout sessions did not produce unique customers and shipments")
    carts = query("carts-db", "cart", {"customerId": {"$in": customers}})
    orders = query("orders-db", "customerOrder", {
        "items.itemId": sku["id"],
        "$or": [
            {"customerId": customer, "shipment._id": shipment}
            for customer, shipment in zip(customers, shipments)
        ],
    })
    deadline = time.monotonic() + 20
    while True:
        queue_logs = subprocess.check_output(
            compose + ["logs", "--no-color", "queue-master"], text=True
        )
        acknowledgement_lines = [
            line for line in queue_logs.splitlines() if "Acknowledged shipment task" in line
        ]
        acknowledged = sum(
            any(shipment in line for line in acknowledgement_lines)
            for shipment in shipments
        )
        if acknowledged == len(shipments) or time.monotonic() >= deadline:
            break
        time.sleep(0.5)
    return {"mongo_carts": carts, "mongo_orders": orders, "queue_acknowledgements": acknowledged}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base", help="Local storefront origin, e.g. http://127.0.0.1:18080")
    parser.add_argument("--checkouts", type=int, default=1)
    parser.add_argument("--workers", type=int, default=1)
    parser.add_argument("--compose-project", help="Check MongoDB and queue in this local Rust project")
    args = parser.parse_args()
    if args.checkouts < 1 or args.workers < 1:
        parser.error("checkouts and workers must be positive")
    base = args.base.rstrip("/")
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    request(opener, base, "/")
    products = json.loads(request(opener, base, "/catalogue"))
    sku = min((product for product in products if product["count"] > 0),
              key=lambda product: product["price"])
    samples, receipts, errors = [], [], []
    started = time.monotonic()
    with concurrent.futures.ThreadPoolExecutor(max_workers=args.workers) as pool:
        tasks = [pool.submit(checkout, base, sku) for _ in range(args.checkouts)]
        for task in concurrent.futures.as_completed(tasks):
            try:
                latency, receipt = task.result()
                samples.append(latency)
                receipts.append(receipt)
            except (RuntimeError, urllib.error.URLError, ValueError, KeyError) as error:
                errors.append(str(error))
    elapsed = time.monotonic() - started
    samples.sort()
    report = {
        "catalogue_rows": len(products),
        "sku": {field: sku[field] for field in ("id", "name", "price")},
        "workers": args.workers,
        "attempted_checkouts": args.checkouts,
        "successful_checkouts": len(samples),
        "failed_checkouts": len(errors),
        "elapsed_s": round(elapsed, 3),
        "successful_checkouts_per_s": round(len(samples) / elapsed, 3),
        "p50_ms": round(samples[math.ceil(len(samples) * .50) - 1], 1) if samples else None,
        "p95_ms": round(samples[math.ceil(len(samples) * .95) - 1], 1) if samples else None,
        "receipts": receipts,
        "errors": errors,
    }
    if args.compose_project and receipts:
        try:
            storage = verify_storage(args.compose_project, sku, receipts)
            report["storage_and_shipping"] = storage
            if any(result != len(receipts) for result in storage.values()):
                errors.append("Stored carts, stored orders, or shipment acknowledgements are missing")
        except (RuntimeError, subprocess.CalledProcessError, ValueError) as error:
            errors.append(f"Storage and shipping verification failed: {error}")
    print(json.dumps(report, indent=2))
    return bool(errors)


if __name__ == "__main__":
    sys.exit(main())
