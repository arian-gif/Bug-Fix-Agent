from shop.prices import format_price, parse_price


def test_parse_simple_price():
    assert parse_price("19.99") == 19.99


def test_format_adds_commas():
    assert format_price(1299) == "$1,299.00"
