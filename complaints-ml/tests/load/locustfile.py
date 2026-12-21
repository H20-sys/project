"""Test de charge : 20 utilisateurs simultanés pendant 5 minutes ; objectif p95 < 300 ms et 0 erreur 5xx.

    locust -f tests/load/locustfile.py --headless -u 20 -r 5 -t 5m \
        --host https://localhost/api --csv reports/load/locust --html reports/load/locust.html

Les identifiants viennent des variables LOAD_USERNAME / LOAD_PASSWORD (par défaut USER_USERNAME / USER_PASSWORD).
La limite de 60 requêtes par minute s'applique par compte : pour mesurer la performance
et non le limiteur, lancer l'API avec RATE_LIMIT_PER_MINUTE=100000 (le limiteur a son propre test).
Le script s'arrête en erreur si les seuils ne sont pas tenus.
"""

from __future__ import annotations

import os
import random

from locust import HttpUser, between, events, task

TEXTS = [
    "I was charged a late fee on my credit card even though I paid before the due date.",
    "A debt collector keeps calling me at work about a debt that is not mine.",
    "My mortgage servicer misapplied my escrow payment and now says I am late.",
    "There is an account on my credit report that I never opened and Equifax will not remove it.",
    "The bank charged me three overdraft fees in one day on my checking account.",
    "My student loan servicer put my loans in forbearance without asking me.",
    "I sent a wire transfer and the money never arrived to the recipient.",
]

P95_MAX_MS = 300


class ComplaintUser(HttpUser):
    wait_time = between(0.5, 1.5)

    def on_start(self) -> None:
        username = os.environ.get("LOAD_USERNAME") or os.environ.get("USER_USERNAME", "agent")
        password = os.environ.get("LOAD_PASSWORD") or os.environ.get("USER_PASSWORD", "")
        self.client.verify = False  # certificat auto-signé en test
        response = self.client.post("/v1/auth/token", data={"username": username, "password": password})
        response.raise_for_status()
        self.headers = {"Authorization": f"Bearer {response.json()['access_token']}"}

    @task(10)
    def predict(self) -> None:
        self.client.post("/v1/predict", json={"text": random.choice(TEXTS)}, headers=self.headers, name="/v1/predict")

    @task(1)
    def model_info(self) -> None:
        self.client.get("/v1/model/info", headers=self.headers, name="/v1/model/info")


SERVER_ERRORS = {"count": 0}


@events.request.add_listener
def count_server_errors(response=None, **_kwargs) -> None:
    if response is not None and getattr(response, "status_code", 0) >= 500:
        SERVER_ERRORS["count"] += 1


@events.quitting.add_listener
def enforce_thresholds(environment, **_kwargs) -> None:
    stats = environment.stats.get("/v1/predict", "POST")
    p95 = stats.get_response_time_percentile(0.95) if stats.num_requests else float("inf")
    errors = SERVER_ERRORS["count"]
    print(f"POST /v1/predict : {stats.num_requests} requêtes, p95 = {p95} ms, erreurs 5xx = {errors}")
    if p95 >= P95_MAX_MS or errors:
        environment.process_exit_code = 1
