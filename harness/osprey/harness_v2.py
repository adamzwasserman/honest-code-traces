# osprey: flavor=python
# Trace harness v2 (Osprey Python flavor): the Honest Code order scenario.
#
# Measures the plain-function ("honest") order/coupon/tax scenario across 256
# pre-built input variants (identical math to harness/python/harness_v2.py and
# harness/cpp/harness_v2.cpp; single-pass checksum_256 = 22419.14112).
#
# Note: The mutable-class ("dishonest") Order scenario cannot be expressed in
# Osprey's Python flavor because Osprey forbids mutable objects, class methods,
# and null at compile time.
#
# Run (Osprey 0.47.0, commit 3aefb6d0):
#   osprey harness/osprey/harness_v2.py --compile --memory=arc -o /tmp/bench_osprey_arc && /tmp/bench_osprey_arc
#   osprey harness/osprey/harness_v2.py --compile --memory=gc  -o /tmp/bench_osprey_gc  && /tmp/bench_osprey_gc
#
# Same-machine reference (Apple M2, macOS 15.3.2, 2026-12-19, plain functions):
#   CPython 3.15.2 (no JIT):             266 ns/call  (class no-stamp: 639 ns)
#   C++ (Apple clang++ 17.0.0 -O0):      331 ns/call  (class no-stamp: 804 ns)
#   Osprey 0.47.0 (--memory=gc):          32 ns/call  (median 66 ms / 2,048,000 calls)
#   Osprey 0.47.0 (--memory=arc):         29 ns/call  (median 60 ms / 2,048,000 calls)
#   C++ (Apple clang++ 17.0.0 -O2):       20 ns/call  (class no-stamp: 88 ns)

class Item:
    name: str
    price: float

class DiscountedOrder:
    total: float
    discount: float
    subtotal: float

class FinalOrder:
    total: float
    discount: float
    subtotal: float
    tax: float
    grand_total: float

def sum_items(items: list[Item]) -> float:
    return foldList(items, 0.0, lambda acc, it: acc + it.price)

def lookup_rate(m: dict[str, float], key: str) -> float:
    match mapGet(m, key):
        case Success(value=v):
            return v
        case Error(message=_):
            return 0.0

def apply_coupon(items: list[Item], code: str, coupons: dict[str, float]) -> DiscountedOrder:
    total = sum_items(items)
    discount = total * lookup_rate(coupons, code)
    return DiscountedOrder(total=total, discount=discount, subtotal=total - discount)

def calculate_tax(order: DiscountedOrder, region: str, tax_rates: dict[str, float]) -> FinalOrder:
    tax = order.subtotal * lookup_rate(tax_rates, region)
    return FinalOrder(
        total=order.total,
        discount=order.discount,
        subtotal=order.subtotal,
        tax=tax,
        grand_total=order.subtotal + tax,
    )

def honest_scenario(items: list[Item], region: str, tax_rates: dict[str, float], coupons: dict[str, float]) -> float:
    result = apply_coupon(items, "SAVE10", coupons)
    final = calculate_tax(result, region, tax_rates)
    return final.grand_total

def make_input(v: int) -> list[Item]:
    return [
        Item(name="Widget", price=29.99 + toFloat(v) * 0.001),
        Item(name="Gadget", price=39.99),
        Item(name="Doohickey", price=19.99),
    ]

def run_passes(inputs: list[list[Item]], region: str, tax_rates: dict[str, float], coupons: dict[str, float], passes: int) -> float:
    return fold(
        range(0, passes),
        0.0,
        lambda acc, _: foldList(inputs, acc, lambda a, items: a + honest_scenario(items, region, tax_rates, coupons)),
    )

def time_one(inputs: list[list[Item]], region: str, tax_rates: dict[str, float], coupons: dict[str, float], passes: int, idx: int) -> float:
    t0 = monotonicMillis()
    s = run_passes(inputs, region, tax_rates, coupons, passes)
    dt = wrapSub(monotonicMillis(), t0)
    calls = wrapMul(passes, 256)
    print(f"batch_{idx}: calls={calls} ms={dt}")
    return s

def main():
    inputs = mapList(toList(range(0, 256)), make_input)
    tax_rates = {"NY": 0.08, "CA": 0.0725}
    coupons = {"SAVE10": 0.10}
    region = "NY"

    # Single-pass numerical checksum across all 256 variants (must match CPython: 22419.14112)
    chk = run_passes(inputs, region, tax_rates, coupons, 1)
    print(f"checksum_256={chk}")

    # Warmup (8,000 passes = 2,048,000 calls)
    w = run_passes(inputs, region, tax_rates, coupons, 8000)

    # Linearity check: 4,000 passes (1,024,000 calls) vs 8,000 passes (2,048,000 calls)
    sa = time_one(inputs, region, tax_rates, coupons, 4000, 0)

    # 15 timed batches of 8,000 passes (2,048,000 calls each)
    s_all = fold(range(1, 16), w + sa, lambda acc, rep: acc + time_one(inputs, region, tax_rates, coupons, 8000, rep))
    print(f"sink={s_all}")
