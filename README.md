[![Build Status](https://travis-ci.org/microservices-demo/microservices-demo.svg?branch=master)](https://travis-ci.org/microservices-demo/microservices-demo)

# DEPRECATED: Sock Shop : A Microservice Demo Application

The application is the user-facing part of an online shop that sells socks. It is intended to aid the demonstration and testing of microservice and cloud native technologies.

It is built using [Spring Boot](http://projects.spring.io/spring-boot/), [Go kit](http://gokit.io) and [Node.js](https://nodejs.org/) and is packaged in Docker containers.

You can read more about the [application design](./internal-docs/design.md).

## Deployment Platforms

The [deploy folder](./deploy/) contains scripts and instructions to provision the application onto your favourite platform. 

Please let us know if there is a platform that you would like to see supported.

## Bugs, Feature Requests and Contributing

We'd love to see community contributions. We like to keep it simple and use Github issues to track bugs and feature requests and pull requests to manage contributions. See the [contribution information](.github/CONTRIBUTING.md) for more information.

## Screenshot

![Sock Shop frontend](https://github.com/microservices-demo/microservices-demo.github.io/raw/master/assets/sockshop-frontend.png)

## Visualizing the application

Use [Weave Scope](http://weave.works/products/weave-scope/) or [Weave Cloud](http://cloud.weave.works/) to visualize the application once it's running in the selected [target platform](./deploy/).

![Sock Shop in Weave Scope](https://github.com/microservices-demo/microservices-demo.github.io/raw/master/assets/sockshop-scope.png)

## 

## Running with the Rust services and redesigned front-end

`deploy/docker-compose/docker-compose.local-build.yml` builds the redesigned `front-end` and the Rust
`carts`, `orders`, `shipping` and `queue-master` services from sibling checkouts
(`../front-end`, `../carts`, ... next to this repo) in place of the published Java images:

```
docker compose -f deploy/docker-compose/docker-compose.yml \
  -f deploy/docker-compose/docker-compose.local-build.yml up -d --build
deploy/docker-compose/e2e.sh   # login -> add to cart -> checkout -> list orders (HOST=http://localhost)
docker run --rm --network docker-compose_default weaveworksdemos/load-test:0.1.1 -h edge-router -c 10 -r 3000
```
