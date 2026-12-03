from collections.abc import Callable
from decimal import Decimal
from typing import Annotated, Self

from babel.numbers import get_currency_precision, list_currencies
from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    model_validator,
)

MAX_INT64 = 2**63 - 1
UNKNOWN_PRICE = -1
CURRENCIES = frozenset(list_currencies()) - {"XXX"}


def utf8_bytes(limit: int) -> Callable[[str], str]:
    def check(value: str) -> str:
        if len(value.encode("utf-8")) > limit:
            raise ValueError(f"Value exceeds {limit} UTF-8 bytes")
        return value

    return check


Version = Annotated[str, StringConstraints(min_length=1), AfterValidator(utf8_bytes(128))]
Category = Annotated[str, StringConstraints(min_length=1), AfterValidator(utf8_bytes(255))]
Marketplace = Annotated[str, StringConstraints(min_length=1), AfterValidator(utf8_bytes(32))]
Currency = Annotated[str, StringConstraints(pattern=r"^[A-Z]{3}$")]
MinorUnits = Annotated[int, Field(strict=True, ge=0, le=MAX_INT64)]
FilterValue = str | int


def minor_units(price: Decimal | None, currency: str | None) -> int:
    if price is None or currency not in CURRENCIES or not price.is_finite() or price < 0:
        return UNKNOWN_PRICE
    amount = price.scaleb(get_currency_precision(currency))
    if amount != amount.to_integral_value() or amount > MAX_INT64:
        return UNKNOWN_PRICE
    return int(amount)


class ProductFilterFields(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    category: Category | None = None
    marketplace: Marketplace | None = None
    currency: Currency | None = None
    min_price_minor: MinorUnits | None = None
    max_price_minor: MinorUnits | None = None

    @model_validator(mode="after")
    def validate_price_range(self) -> Self:
        if self.currency is not None and self.currency not in CURRENCIES:
            raise ValueError("Unknown currency code")
        if (
            self.min_price_minor is not None or self.max_price_minor is not None
        ) and self.currency is None:
            raise ValueError("Price bounds require an explicit currency")
        if (
            self.min_price_minor is not None
            and self.max_price_minor is not None
            and self.min_price_minor > self.max_price_minor
        ):
            raise ValueError("Minimum price exceeds maximum price")
        return self


class ProductFilters(ProductFilterFields):
    dataset_version: Version

    def expression(self, embedding_version: str) -> tuple[str, dict[str, FilterValue]]:
        terms = ["dataset_version == {dataset_version}", "embedding_version == {embedding_version}"]
        params: dict[str, FilterValue] = {
            "dataset_version": self.dataset_version,
            "embedding_version": embedding_version,
        }
        for field in ("category", "marketplace", "currency"):
            value = getattr(self, field)
            if value is not None:
                terms.append(f"{field} == {{{field}}}")
                params[field] = value
        if self.min_price_minor is not None or self.max_price_minor is not None:
            terms.append("price_minor >= 0")
        if self.min_price_minor is not None:
            terms.append("price_minor >= {min_price_minor}")
            params["min_price_minor"] = self.min_price_minor
        if self.max_price_minor is not None:
            terms.append("price_minor <= {max_price_minor}")
            params["max_price_minor"] = self.max_price_minor
        return " and ".join(terms), params
