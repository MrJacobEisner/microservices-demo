# End-to-end validation: Rust backends + redesigned home page

Date: 2026-11-29. Environment: Ubuntu 24.04, 4 CPU / 7.8 GB, Docker 29.

The full Sock Shop stack was brought up with `deploy/docker-compose/docker-compose.yml`
(`docker compose up -d`) where **carts, orders, shipping and queue-master are the new Rust
services** and the **front-end serves the redesigned home page**. The Go services
(catalogue, payment, user), MySQL, MongoDB 3.4 and RabbitMQ 3.6.8 are unchanged.

All validation below ran against this stack through the edge-router on http://localhost.

## Real data in the databases

The catalogue comes from the seeded MySQL `socksdb` (9 products, 11 tags). During testing
the following real data was created through the UI/API and verified in the databases:

- carts: items added/merged/updated for the seeded `user` account (`db.cart` in `carts-db`)
- orders: order `ObjectId("6b0b7b19b5d49f21e23a85ae")` for customer
  `57a98d98e4b00679b4a830b2`, total 34.96, verified with `mongo data --eval 'db.customerOrder.find()'`
  in `orders-db`
- shipments: the order produced a shipment that went through RabbitMQ queue `shipping-task`
  and was consumed by the Rust queue-master (`Received shipment task` in its logs, queue
  depth back to 0 with 1 consumer)

## End-to-end flows exercised (see screenshots/)

1. Home page renders with live catalogue data (desktop + mobile, no console errors).
2. Login as `user`/`password` via the modal - navbar shows "Logged in as User Name".
3. Add to cart from the home page - basket counter increments.
4. Cart contents and quantity merge behaviour via the Rust carts service.
5. `POST /orders` end to end: Rust orders fetched customer/address/card from user, items
   from Rust carts, called payment (authorised; an earlier 217 GBP cart was correctly
   declined with 406 "amount exceeds 100.00"), posted the shipment to Rust shipping,
   persisted to Mongo, returned 201.
6. Order visible in `GET /orders/search/customerId?custId=...` (HAL) and on the
   customer-orders page.
7. Payment decline path verified (406 + Spring-shaped error body).
8. All four Rust services report `GET /health` OK (incl. mongo/rabbit checks).

## Load test (oha, through the edge-router, 100% success)

| Scenario | Duration | Conc. | Req/s | Avg | Slowest |
|---|---|---|---|---|---|
| `GET /` (home page) | 30 s | 50 | 7,279 | 6.9 ms | 59.3 ms |
| `GET /catalogue?size=9` | 30 s | 50 | 1,553 | 32.2 ms | 183.1 ms |
| `GET /cart` (authenticated) | 30 s | 20 | 435 | 45.9 ms | 68.2 ms |

Raw oha output: `oha-home.txt`, `oha-catalogue.txt`, `oha-cart.txt`.

Memory after load (`docker stats --no-stream`):

| Service | Memory |
|---|---|
| carts (Rust) | 2.95 MiB |
| orders (Rust) | 1.52 MiB |
| shipping (Rust) | 2.63 MiB |
| queue-master (Rust) | 1.25 MiB |
| front-end (Node) | 119.5 MiB |

The four Rust services together use ~8.4 MiB; the Java services they replace each used
250-880 MiB in the same tests (see the per-service migration docs in each repo).

## Compose changes

- `carts`, `orders`, `shipping`, `queue-master`, `front-end` now point at
  `${SOCKSHOP_IMAGE_PREFIX:-sockshop-rs}/<svc>:${SOCKSHOP_TAG:-dev}` and can be built from
  sibling checkouts via `SOCKSHOP_SRC` (default `../../..`).
- Java `JAVA_OPTS` environment blocks removed from the three ex-Java services.
- `queue-master` sets `SPAWN_WORKERS=false` to match the Java service, which shipped its
  worker-spawn code commented out (the Rust port can enable it).

## Screenshots

- `home-desktop.png`, `home-desktop-full.png` - redesigned home page, 1440px
- `home-mobile.png` - 390px
- `logged-in.png` - after login, basket count populated
- `added-to-cart.png` - add-to-cart toast from the home page
- `basket.png` - cart with real items, order summary
- `orders.png` - customer orders page
