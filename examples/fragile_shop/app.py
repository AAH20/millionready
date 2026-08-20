import os
import time

import requests
from flask import Flask, jsonify, request

app = Flask(__name__)
DATABASE_URL = os.environ.get("DATABASE_URL", "postgresql://localhost/shop")


def charge_customer(customer_id: str, amount: int) -> dict:
    for attempt in range(3):
        try:
            return requests.post(
                "https://payments.example.test/charges",
                json={"customer": customer_id, "amount": amount},
            ).json()
        except requests.RequestException:
            time.sleep(2**attempt)
    raise RuntimeError("payment service unavailable")


@app.post("/orders")
def create_order():
    payload = request.get_json()
    charge = charge_customer(payload["customer_id"], payload["amount"])
    return jsonify({"status": "created", "charge": charge})
