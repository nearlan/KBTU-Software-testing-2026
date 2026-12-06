import os

import gevent
from locust import HttpUser, between, events

LIST_W, VIEW_W, SEARCH_W = (int(x) for x in os.environ.get("MIX", "6,3,1").split(","))

WARMUP_S = float(os.environ.get("WARMUP_S", 0))


_env = None


@events.init.add_listener
def _keep_env(environment, **kwargs):
    global _env
    _env = environment


@events.spawning_complete.add_listener
def _reset_after_warmup(user_count, **kwargs):
    if WARMUP_S <= 0:
        return

    def reset():
        gevent.sleep(WARMUP_S)
        _env.runner.stats.reset_all()
        print(f"[warmup] stats reset after {WARMUP_S:.0f}s at {user_count} users", flush=True)

    gevent.spawn(reset)


def list_items(user):
    user.client.get("/items", name="GET /items")


def view_item(user):
    user.client.get("/items/42", name="GET /items/[id]")


def search(user):
    user.client.get("/search?q=widget", name="GET /search")


class PracticeUser(HttpUser):
    wait_time = between(0.5, 1.5)
    tasks = {fn: w for fn, w in ((list_items, LIST_W), (view_item, VIEW_W), (search, SEARCH_W)) if w > 0}
