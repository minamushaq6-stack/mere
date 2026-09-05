# Sale Fixed Line Discount

Odoo 19 addon.

## What it does

Adds a fixed discount amount for each unit on a sale order line.

The sale order line grid shows these fields directly beside `Disc.%`:

- Fixed Disc.
- Disc. / Unit
- Applied Disc. Total

Example:

- Unit Price: 100,000
- Quantity: 2
- Fixed Discount Amount per Unit: 50,000

The module calculates:

- Base amount = 200,000
- Applied discount total = 100,000
- Discount % = 50%
- Subtotal = 100,000

Odoo continues using the normal discount percentage internally, so subtotal, taxes, total, and invoice creation work normally.

The percentage is stored with 12 decimal places so the entered fixed amount is
preserved exactly at the currency's rounding precision. For example, a discount
of 269 per unit on 100 units at 2,269 applies a total discount of 26,900.

## Install / Upgrade

1. Copy `sale_fixed_line_discount` into your custom addons path.
2. Restart Odoo.
3. Upgrade the module `Sale Fixed Line Discount`.
4. Hard refresh the browser.

## Notes

This is a fixed discount amount per unit. The applied line discount is the
per-unit amount multiplied by the ordered quantity.
