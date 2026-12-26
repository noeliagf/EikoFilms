"""What a question costs, from the token counts Claude reports.

Prices are the public list prices in USD per million tokens. Cache writes (5-minute cache) cost
1.25 times the input price and cache reads 0.1 times, except where the list says otherwise.
Thinking is billed as output and is already counted in output_tokens.
"""

from dataclasses import dataclass
from decimal import Decimal


@dataclass(frozen=True)
class Price:
    input: Decimal
    output: Decimal
    cache_read: Decimal
    cache_write: Decimal


def _price(input: str, output: str, cache_read: str) -> Price:
    return Price(
        Decimal(input), Decimal(output), Decimal(cache_read), Decimal(input) * Decimal("1.25")
    )


PRICES: dict[str, Price] = {
    "claude-opus-5-5": _price("4", "20", "0.20"),
    "claude-opus-4-8": _price("5", "25", "0.50"),
    "claude-sonnet-5-5": _price("2", "10", "0.10"),
}

MILLION = Decimal(1_000_000)


def cost(model: str, input: int, output: int, cache_read: int, cache_write: int) -> Decimal | None:
    """None for a model without a known price: better no number than a wrong one."""
    price = PRICES.get(model)
    if price is None:
        return None
    total = (
        input * price.input
        + output * price.output
        + cache_read * price.cache_read
        + cache_write * price.cache_write
    )
    return (total / MILLION).quantize(Decimal("0.000001"))
