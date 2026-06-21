# Sale Fixed Line Discount

Odoo 19 addon.

## What it does

Adds fixed discount amount per sale order line.

Example:

- Unit Price: 100,000
- Quantity: 2
- Fixed Discount Amount: 50,000

The module calculates:

- Base amount = 200,000
- Discount % = 25%

Odoo continues using the normal discount percentage internally, so subtotal, taxes, total, and invoice creation work normally.

## Install

1. Copy `sale_fixed_line_discount` into your custom addons path.
2. Restart Odoo.
3. Update Apps List.
4. Install `Sale Fixed Line Discount`.

## Notes

This is a fixed discount amount per sale order line, not per unit.
