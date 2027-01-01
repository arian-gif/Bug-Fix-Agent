def parse_price(text):
    """Turn a price typed as text, such as "19.99", into a number."""
    return float(text)


def format_price(amount):
    """Turn a number into display text, such as "$1,299.00"."""
    return f"${amount:,.2f}"
