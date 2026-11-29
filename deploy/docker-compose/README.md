See the [documentation](https://microservices-demo.github.io/deployment/docker-compose.html) on how to deploy Sock Shop using Docker Compose.

## Rust service override

`docker-compose.rust.yml` builds the migrated Rust replacements for `carts`, `orders`, `shipping`, and `queue-master`, and bumps `carts-db` / `orders-db` to MongoDB 4.4 (required by the Rust Mongo drivers). It also builds `front-end` from the sibling checkout.

Sibling repos are expected next to this repository (for example `/agent/repos/{front-end,carts,orders,shipping,queue-master,microservices-demo}`).

```bash
cd deploy/docker-compose
docker compose -f docker-compose.yml -f docker-compose.rust.yml up -d --build
```
