# Rust migration and home page redesign: end-to-end verification

This folder holds the evidence that the full Sock Shop works end to end with:

- **carts, orders, shipping and queue-master rewritten from Java/Spring Boot to Rust**
- **the redesigned front-end home page**
- the unchanged Go services (catalogue, user, payment) and their **seeded production data images** (`catalogue-db:0.3.0`, `user-db:0.4.0`)

Every run used `deploy/docker-compose/docker-compose.yml` from this branch, with the image variables pointing at locally built images:

```bash
export FRONT_END_IMAGE=sockshop/front-end:redesign CARTS_IMAGE=sockshop/carts:rust \
       ORDERS_IMAGE=sockshop/orders:rust SHIPPING_IMAGE=sockshop/shipping:rust \
       QUEUE_MASTER_IMAGE=sockshop/queue-master:rust
docker compose -p rust up -d
```

## Deploy changes in this PR

| | Before | After |
|---|---|---|
| carts | `weaveworksdemos/carts:0.4.8` (Java) | `weaveworksdemos/carts:0.5.0` (Rust) |
| orders | `weaveworksdemos/orders:0.4.7` (Java) | `weaveworksdemos/orders:0.5.0` (Rust) |
| shipping | `weaveworksdemos/shipping:0.4.8` (Java) | `weaveworksdemos/shipping:0.5.0` (Rust) |
| queue-master | `weaveworksdemos/queue-master:0.3.1` (Java) | `weaveworksdemos/queue-master:0.5.0` (Rust) |
| front-end | `weaveworksdemos/front-end:0.3.12` | `weaveworksdemos/front-end:0.4.0` |
| orders-db (compose) | `mongo:3.4` | `mongo:4.4` (the Rust MongoDB driver needs ≥ 4.4) |
| `JAVA_OPTS` env / `java.sh` command overrides | present | removed; the Helm chart passes `PORT` instead |

In docker-compose every image can be overridden (`CARTS_IMAGE`, `ORDERS_IMAGE`, `SHIPPING_IMAGE`, `QUEUE_MASTER_IMAGE`, `FRONT_END_IMAGE`). The new tags have to be published by each service repo's CI (on a `0.5.0` / `0.4.0` tag) before the defaults resolve.

## 1. Scripted end-to-end flow (`e2e.sh` → `e2e-output.txt`, run from this folder)

The script goes through the edge router like a browser would:

1. Health of all four Rust services, including their DB and RabbitMQ checks: all `OK`.
2. Real catalogue data from `catalogue-db`.
3. Log in as the seeded user `user`.
4. Empty the cart and add 2× "Colourful" through the front-end (front-end → catalogue → **carts**).
5. Place the order. This goes front-end → **orders** → user (customer, address, card) + **carts** (items) → payment → **shipping** → RabbitMQ → **queue-master**.
6. Read the order back from order history, which uses the HAL search endpoint on **orders**.
7. Check that queue-master logged the shipment. Its shipment id matches the one in the order response.

## 2. Browser flow (Playwright, `screenshots/`)

| | |
|---|---|
| `01-home.jpg` | Redesigned home page rendered from live catalogue data |
| `02-home-logged-in-added.jpg` | Logged in as `user`; two products added from the home page; the cart counter went from `0` to `2 item(s)` |
| `03-basket.jpg` | Basket page served by Rust carts |
| `04-after-checkout.jpg` / `05-orders.jpg` | "Proceed to checkout" created an order through Rust orders; *My orders* lists it as Shipped |

There were no JavaScript page errors.

## 3. Load test (`load-test/`)

The test uses the repo's own `weaveworksdemos/load-test:0.1.1` (Locust). Each of 10 concurrent clients runs login → catalogue → detail → empty cart → add to cart → basket → **place order**, for 2,000 requests per run. Each stack was started fresh and given one warm-up run, then measured. The warm-up matters for the JVM; the cold runs are kept as `*-cold.txt`.

| (warm, same host, same load) | Java (current) | Rust (this PR) |
|---|---|---|
| Throughput (whole flow) | 230.6 req/s | **320.5 req/s** (+39%) |
| `POST /orders` p50 / p95 / p99 | 110 / 160 / 200 ms | **64 / 75 / 82 ms** |
| `POST /cart` p50 / p95 / p99 | 30 / 57 / 73 ms | **12 / 20 / 26 ms** |
| `DELETE /cart` p50 / p95 | 18 / 42 ms | **8 / 14 ms** |
| `GET /login` p50 / p95 | 70 / 97 ms | **57 / 66 ms** |
| Memory after the run: carts / orders / shipping / queue-master | 305 / 290 / 275 / 708 MiB | **1.8 / 3.9 / 1.7 / 1.6 MiB** |
| Cold start (first run) throughput | 151 req/s | 341 req/s |

**About the errors in both runs.** All 10 Locust clients log in as the same customer and share one cart. When a client checks out while others are still adding, the total goes over $100, and the unchanged payment service declines it. That is the `406` on `POST /orders`, at a similar rate on both stacks. The same sharing also causes a race: one client's `DELETE /cart` can land between another client's "find item" and "update quantity". Java and Rust both answer that race with `500 Cannot find item in cart` (Java 3, Rust 1–2 per run). Rust keeps that behaviour on purpose, for parity. There were no other errors.

**Consistency check after the Rust run.** Orders persisted in `orders-db`, payments authorised in the orders log, and shipments consumed by queue-master are all **487**.

## Not tested

The Kubernetes manifests and the Helm chart were updated in the same way. The chart renders with `helm template` (with and without Zipkin) and every manifest parses as YAML, but neither was deployed to a live cluster.
