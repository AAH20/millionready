from __future__ import annotations

import uuid
from dataclasses import dataclass
from typing import Protocol


class PaymentGateway(Protocol):
    def capture(self, amount: int, key: str) -> str: ...


@dataclass
class Checkout:
    gateway: PaymentGateway

    def charge(self, order_id: str, amount: int) -> str:
        for attempt in range(3):
            try:
                token = str(uuid.uuid4())
                return self.gateway.capture(amount, token)
            except ConnectionError:
                if attempt == 2:
                    raise
        raise RuntimeError("unreachable")
