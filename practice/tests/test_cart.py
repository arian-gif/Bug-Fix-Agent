import pytest

from shop.cart import apply_discount, cart_total


def test_empty_cart():
    assert cart_total([]) == 0


def test_small_total():
    assert cart_total(["10.00", "5.50"]) == 15.5


def test_total_with_large_price():
    assert cart_total(["1,299.00", "5.00"]) == 1304.0


def test_discount():
    assert apply_discount(200, 25) == 150


def test_discount_over_100_is_rejected():
    with pytest.raises(ValueError):
        apply_discount(200, 150)
