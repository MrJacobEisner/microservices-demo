# Run the Rust Sock Shop stack

Use Docker Compose 2.24.4 or newer and Python 3. Bring up this stack under a separate Compose project so it gets its own network and databases.

Build the storefront and four services from their corresponding change branches. Run these commands from the parent directory containing the five repositories.

```sh
docker build -t local/sockshop-front-end:modern front-end
docker build -t local/sockshop-carts:rust carts
docker build -t local/sockshop-orders:rust -f orders/docker/orders/Dockerfile orders
docker build -t local/sockshop-shipping:rust -f shipping/docker/shipping/Dockerfile shipping
docker build -t local/sockshop-queue-master:rust queue-master
```

From this repository's root, start the storefront and its dependencies.

```sh
docker compose -p sockshop-rust \
  -f deploy/docker-compose/docker-compose.yml -f deploy/docker-compose/rust.yml \
  up -d edge-router front-end catalogue catalogue-db user user-db payment \
  carts carts-db orders orders-db shipping queue-master rabbitmq
```

Open <http://127.0.0.1:18080/>. The overlay takes image overrides through `FRONT_END_IMAGE`, `CARTS_IMAGE`, `ORDERS_IMAGE`, `SHIPPING_IMAGE`, and `QUEUE_MASTER_IMAGE`. Set `SOCK_SHOP_PORT` to change the loopback port. Carts and orders use MongoDB 7.0 in this project. To adopt the Rust services in a deployment with MongoDB 3.4 data, migrate a copy of the existing data to a compatible MongoDB version and validate it before cutover. MongoDB requires supported intermediate version upgrades when upgrading data files in place.

## Verify checkout

Once the services are ready, exercise checkout through the public storefront routes.

```sh
python3 deploy/docker-compose/validate-checkout.py http://127.0.0.1:18080 \
  --compose-project sockshop-rust --checkouts 40 --workers 8
```

The script reads an in-stock SKU and price from the shop's seeded catalogue database. It creates distinct demo shoppers, carries guest carts into registered accounts, submits demo addresses and cards, places orders through the payment service, and reads each shopper's order history. It verifies the carts and orders in MongoDB and matches shipment IDs against RabbitMQ acknowledgements logged by the worker. Latency and throughput cover the shopper journeys. The database checks and shipment acknowledgement polling run after the timed workload.
