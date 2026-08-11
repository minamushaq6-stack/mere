# Sale Fixed Line Discount

Odoo 19 addon.

## What it does

Adds fixed discount amount per sale order line.

The sale order line grid shows these fields directly beside `Disc.%`:

- Fixed Disc.
- Disc. Amount
- Applied Disc.

Example:

- Unit Price: 100,000
- Quantity: 2
- Fixed Discount Amount: 50,000

The module calculates:

- Base amount = 200,000
- Discount % = 25%

Odoo continues using the normal discount percentage internally, so subtotal, taxes, total, and invoice creation work normally.

The percentage is stored with 12 decimal places so the entered fixed amount is
preserved exactly at the currency's rounding precision. For example, a fixed
discount of 1,000 on a base of 1,681,300 remains 1,000 instead of becoming
1,009 after the percentage conversion.

## Install / Upgrade

1. Copy `sale_fixed_line_discount` into your custom addons path.
2. Restart Odoo.
3. Upgrade the module `Sale Fixed Line Discount`.
4. Hard refresh the browser.

## Notes

This is a fixed discount amount per sale order line, not per unit.
