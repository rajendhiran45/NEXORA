from decimal import Decimal, ROUND_HALF_UP

CENT = Decimal('0.01')


def money(value):
    return Decimal(value).quantize(CENT, rounding=ROUND_HALF_UP)


def calculate_bill(subtotal, discount_percent, points, business):
    discount = money(subtotal * discount_percent / 100)
    point_value = business.loyalty_point_value
    step = business.loyalty_earn_step
    if point_value <= 0 or step <= 0 or not 0 <= business.tax_rate <= 100:
        raise ValueError('The owner must configure valid tax and loyalty settings.')
    redemption = money(points * point_value)
    if redemption > subtotal - discount:
        raise ValueError('Redeemed points exceed the discounted subtotal.')
    taxable = subtotal - discount - redemption
    tax = money(taxable * business.tax_rate / 100)
    earned = int(taxable // step)
    return discount, redemption, tax, earned, money(taxable + tax)
