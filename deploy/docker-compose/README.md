See the [documentation](https://microservices-demo.github.io/deployment/docker-compose.html) on how to deploy Sock Shop using Docker Compose.

## Rust backends

`carts`, `orders`, `shipping` and `queue-master` run as Rust services built
from sibling checkouts (`docker compose build`, override the location with
`SOCKSHOP_SRC`). See [docs/rust-migration](docs/rust-migration/README.md) for
the MongoDB 4.4 upgrade note, end-to-end check and load test results.
