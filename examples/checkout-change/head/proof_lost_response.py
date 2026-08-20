from checkout import Checkout


class LostResponseGateway:
    def __init__(self) -> None:
        self.effects: dict[str, str] = {}
        self.calls = 0

    def capture(self, amount: int, key: str) -> str:
        self.calls += 1
        charge = self.effects.setdefault(key, f"charge-{len(self.effects) + 1}")
        if self.calls == 1:
            raise ConnectionError("response lost after provider committed charge")
        return charge


gateway = LostResponseGateway()
charge = Checkout(gateway).charge("order-1842", 12500)
assert len(gateway.effects) == 1, (
    f"COUNTEREXAMPLE: one checkout created {len(gateway.effects)} charges "
    f"after response loss: {sorted(gateway.effects.values())}"
)
print(f"PROOF: one logical checkout produced exactly one effect ({charge})")
