# -*- coding: utf-8 -*-

{
    "name": "Sale Fixed Line Discount",
    "version": "19.0.1.0.0",
    "category": "Sales/Sales",
    "summary": "Fixed discount amount per sale order line",
    "description": """
Sale Fixed Line Discount
========================

Adds fixed discount amount control on sale order lines.

When Fixed Discount is enabled:
- User enters a discount amount in currency per sale order line.
- Odoo converts it to the standard discount percentage.
- Subtotal, taxes, total, and invoice creation keep using normal Odoo logic.
- Product, quantity, price, or pricelist recomputation will keep the same fixed discount amount.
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
