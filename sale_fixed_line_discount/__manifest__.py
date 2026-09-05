# -*- coding: utf-8 -*-

{
    "name": "Sale Fixed Line Discount",
    "version": "19.0.1.2.0",
    "author": "Mustafa Thaeer",
    "category": "Sales/Sales",
    "summary": "Fixed discount amount per unit on sale order lines",
    "description": """
Sale Fixed Line Discount
========================

Adds fixed per-unit discount amount control on sale order lines.

When Fixed Discount is enabled:
- User enters a discount amount in currency for each unit.
- The total applied discount is the entered amount multiplied by the quantity.
- Odoo converts it to the standard discount percentage.
- Subtotal, taxes, total, and invoice creation keep using normal Odoo logic.
- Product, quantity, price, or pricelist recomputation keeps the same per-unit discount amount.
    """,
    "depends": [
        "sale",
    ],
    "data": [
        "views/sale_order_views.xml",
    ],
    "installable": True,
    "application": False,
    "license": "LGPL-3",
}
