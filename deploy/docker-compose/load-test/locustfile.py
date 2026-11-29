"""Sock Shop user journey for Locust 2.x.

Same flow as the weaveworksdemos/load-test image (which no longer runs on
current kernels): browse, log in as the seeded "user" account, add a random
catalogue item to the cart and place an order. Items priced above the payment
service's 105.00 limit are declined with 406, as in the original stack, so
those responses are counted separately rather than as failures.
"""
from random import choice

from locust import HttpUser, constant, task


class WebUser(HttpUser):
    wait_time = constant(0)

    @task
    def journey(self):
        catalogue = self.client.get("/catalogue").json()
        item_id = choice(catalogue)["id"]

        self.client.get("/")
        self.client.get("/login", auth=("user", "password"))
        self.client.get("/category.html")
        self.client.get(f"/detail.html?id={item_id}", name="/detail.html?id=[id]")
        self.client.delete("/cart")
        self.client.post("/cart", json={"id": item_id, "quantity": 1})
        self.client.get("/basket.html")
        with self.client.post("/orders", catch_response=True) as resp:
            if resp.status_code == 201:
                resp.success()
            elif resp.status_code == 406 and "Payment declined" in resp.text:
                resp.success()
                resp.request_meta["name"] = "/orders (declined)"
            else:
                resp.failure(f"unexpected {resp.status_code}")
