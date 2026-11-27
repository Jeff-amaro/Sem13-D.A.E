"""Your cart. Complete every TODO until `python manage.py test` is green.

The rules (money, stock, coupons, checkout) are in README.md and in shop/domain.py. Do not change
shop/domain.py or the tests. Money is Decimal (never float) and the price always comes from the
catalog, never from the request.
"""
from decimal import Decimal  # noqa: F401

from shop.domain import (  # noqa: F401  (you will need most of these)
    COUPONS,
    IGV_RATE,
    CartError,
    InvalidCoupon,
    InvalidQuantity,
    Line,
    OutOfStock,
    UnknownProduct,
    fmt,
    money,
)


class Cart:
    def __init__(self, catalog):
        self._catalog = catalog  # sku -> Product (price Decimal, stock int)
        self._qty = {}  # sku -> quantity, in insertion order
        self._coupon = None  # one coupon per cart

    # --- persistence between requests (already done) ---
    def to_state(self):
        return {"qty": dict(self._qty), "coupon": self._coupon}

    @classmethod
    def from_state(cls, catalog, state):
        cart = cls(catalog)
        cart._qty = {sku: int(q) for sku, q in state.get("qty", {}).items() if sku in catalog}
        cart._coupon = state.get("coupon")
        return cart

    # --- lines ---
    def add(self, sku, qty=1):
        if isinstance(qty, bool) or not isinstance(qty, int) or qty < 1:
            raise InvalidQuantity(f"Invalid quantity: {qty!r}")
        product = self._catalog.get(sku)
        if product is None:
            raise UnknownProduct(f"Unknown product: {sku!r}")
        current = self._qty.get(sku, 0)
        if current + qty > product.stock:
            raise OutOfStock(f"{sku}: requested {current + qty}, stock {product.stock}")
        self._qty[sku] = current + qty

    def remove(self, sku, qty=None):
        if sku not in self._qty:
            raise UnknownProduct(f"Unknown product in cart: {sku!r}")
        if qty is None:
            del self._qty[sku]
            return
        if isinstance(qty, bool) or not isinstance(qty, int) or qty < 1:
            raise InvalidQuantity(f"Invalid quantity: {qty!r}")
        new_qty = self._qty[sku] - qty
        if new_qty <= 0:
            del self._qty[sku]
        else:
            self._qty[sku] = new_qty

    def qty_of(self, sku):
        return self._qty.get(sku, 0)

    def lines(self):
        result = []
        for sku, qty in self._qty.items():
            product = self._catalog[sku]
            result.append(Line(sku, product.name, product.price, qty))
        return result

    # --- coupon and totals ---
    def apply_coupon(self, code):
        code = (code or "").strip().upper()
        if code not in COUPONS:
            raise InvalidCoupon(f"Unknown coupon: {code!r}")
        self._coupon = code

    def subtotal(self):
        raw = sum((line.unit_price * line.qty for line in self.lines()), Decimal("0"))
        return money(raw)

    def discount(self):
        if self._coupon is None:
            return Decimal("0.00")
        kind, amount = COUPONS[self._coupon]
        sub = self.subtotal()
        if kind == "percent":
            return money(sub * amount / 100)
        return min(amount, sub)

    def igv(self):
        base = self.subtotal() - self.discount()
        return money(base * IGV_RATE)

    def total(self):
        base = self.subtotal() - self.discount()
        return money(base) + self.igv()

    def summary(self):
        return {
            "lines": [
                {"sku": l.sku, "name": l.name, "unit_price": fmt(l.unit_price), "qty": l.qty,
                 "line_total": fmt(l.total)}
                for l in self.lines()
            ],
            "coupon": self._coupon,
            "subtotal": fmt(self.subtotal()),
            "discount": fmt(self.discount()),
            "igv": fmt(self.igv()),
            "total": fmt(self.total()),
        }

    # --- checkout ---
    def checkout(self):
        if not self._qty:
            raise CartError("The cart is empty")
        for sku, qty in self._qty.items():
            if qty > self._catalog[sku].stock:
                raise OutOfStock(f"{sku}: requested {qty}, stock {self._catalog[sku].stock}")
        order = self.summary()
        for sku, qty in self._qty.items():
            self._catalog[sku].stock -= qty
        self._qty = {}
        self._coupon = None
        return order


def add_from_payload(cart, payload):
    """TODO: translate the JSON body of POST /api/cart/items/ ({"sku": ..., "qty": ...}) into a cart.add
    call. The body is untrusted: if it is not a dict with a string «sku», raise CartError. The price is
    NOT part of the contract: the catalog is the only source of prices."""
    raise NotImplementedError("TODO: add_from_payload")
