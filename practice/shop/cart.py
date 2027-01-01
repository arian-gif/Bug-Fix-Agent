from shop.prices import parse_price


def cart_total(prices):
    """Add up a list of prices given as text."""
    return sum(parse_price(price) for price in prices)


def apply_discount(total, percent):
    """Take a percentage off a total."""
    if not 0 <= percent <= 100:
        raise ValueError("percent must be between 0 and 100")
    return round(total * (1 - percent / 100), 2)
