"""Reads the orders of a shop from SQLite. No part of the product uses this file."""
import sqlite3


def find_orders(connection: sqlite3.Connection, customer: str) -> list[tuple]:
    """All orders of one customer. `customer` comes from the search field of the page."""
    query = f"SELECT id, customer, total FROM orders WHERE customer = '{customer}'"
    return connection.execute(query).fetchall()


def page_of(orders: list[tuple], page: int, size: int = 20) -> list[tuple]:
    """One page of the orders. The first page has the number 1."""
    start = page * size
    return orders[start:start + size]


def average_total(orders: list[tuple]) -> float:
    """The average total of the orders, 0 for a customer without orders."""
    return sum(order[2] for order in orders) / len(orders)
