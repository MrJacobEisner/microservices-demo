# Rust backends: end-to-end and load test results

This compose file now runs the Rust rewrites of `carts`, `orders`, `shipping`
and `queue-master` (one PR per service repo). The Go services (`catalogue`,
`user`, `payment`) and `front-end` are unchanged apart from the home page
redesign in the front-end repo.

## What changed in `docker-compose.yml`

- `carts`, `orders`, `shipping`, `queue-master` use `sockshop/<svc>:rust`.
  `docker compose build` builds them from sibling checkouts; set
  `SOCKSHOP_SRC` if your checkouts are not next to `microservices-demo`.
- `JAVA_OPTS` removed. Security settings (`cap_drop: all`, `read_only`,
  `tmpfs /tmp`) are unchanged; the Rust images run as uid 10001 with a file
  capability to bind port 80.
- `carts-db` and `orders-db` move from `mongo:3.4` to `mongo:4.4` (the Rust
  MongoDB driver needs 3.6+). The document layout is unchanged and Java and
  Rust read each other's documents. mongo:4.4 cannot open 3.4 data files
  in place, so recreate those two containers (`docker compose up -d
  --renew-anon-volumes carts-db orders-db`) or upgrade through 3.6/4.0/4.2.
- `queue-master` no longer mounts `/var/run/docker.sock`. The Java spawner
  was already disabled, so the Rust consumer only logs and acks.

## End-to-end check (real data)

Run against the live stack through the edge router, with a newly registered
customer (stored in user-db) and real catalogue items:

| Step | Result |
| --- | --- |
| Register, login, add address and card | 200 |
| Add 2 catalogue items to cart (Rust carts) | 201, cart shows both with catalogue prices |
| `POST /orders` with total 117.99 | 406 `Payment declined: amount exceeds 105.00` (same as Java; payment limit) |
| Swap to items under the limit, `POST /orders` | 201, total 37.99, shipment created |
| Rust shipping -> RabbitMQ -> Rust queue-master | `Received shipment task: <customer id>` |
| orders-db document | `_class works.weave.socks.orders.entities.CustomerOrder`, 2 items |
| carts-db document | `_class works.weave.socks.cart.entities.Cart` with `DBRef("item", ObjectId)` |

## Full-stack load test

`load-test/locustfile.py` is the user journey from
`weaveworksdemos/load-test` ported to Locust 2.x (the old image segfaults on
current kernels): browse, log in, add a random item to the cart, view the
basket, place an order. Declined payments (items over 105.00) are reported as
`/orders (declined)`, not as failures.

```
locust -f load-test/locustfile.py --host http://localhost --headless -u 20 -r 5 -t 60s
```

Same machine, same Go services and databases, 20 users, 60 s, no think time.
Java run uses the original images/sources (carts 0.4.8, orders/shipping/
queue-master built from master).

| | Java backends | Rust backends |
| --- | --- | --- |
| Total throughput | 435 req/s | **602 req/s** (+38%) |
| Failed requests | 128 (0.49%, `POST /cart` 500s) | **0** |
| `POST /orders` median / p95 / p99 | 130 / 220 / 320 ms | **93 / 120 / 140 ms** |
| `POST /cart` median / p95 / p99 | 54 / 110 / 140 ms | **30 / 45 / 55 ms** |
| `DELETE /cart` median / p95 | 29 / 50 ms | **18 / 29 ms** |
| Orders placed | 2,632 | **3,763** |

Memory of the four services (docker stats):

| Service | Java idle / load | Rust idle / load |
| --- | --- | --- |
| carts | 312 / 322 MiB | 2.4 / 3.4 MiB |
| orders | 324 / 332 MiB | 2.6 / 4.8 MiB |
| shipping | 294 / 302 MiB | 8.8 / 9.4 MiB |
| queue-master | 323 / 317 MiB | 9.1 / 9.4 MiB |
| **Total** | **~1.25 GiB** | **~27 MiB** |

Per-service side-by-side compatibility diffs and isolated load tests are in
each service repo under `docs/rust-migration/`. Raw Locust output and stats
for both runs are in `raw/`.
