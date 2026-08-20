from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol


class PaymentGateway(Protocol):
    def capture(self, amount: int, key: str) -> str: ...


@dataclass
class Checkout:
    gateway: PaymentGateway

    def charge(self, order_id: str, amount: int) -> str:
        idempotency_key = f"checkout:{order_id}"
        for attempt in range(3):
            try:
                return self.gateway.capture(amount, idempotency_key)
            except ConnectionError:
                if attempt == 2:
                    raise
        raise RuntimeError("unreachable")
