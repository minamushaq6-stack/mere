# Return Six Month Warning - Odoo 19

This addon adds a dynamic confirmation warning to the **Confirm Admin Approval** button on stock return pickings.

## Behavior

- If the picking is a return and the original picking date is older than 6 months, a warning wizard opens.
- The wizard contains **Approve** and **Cancel** buttons.
- If the return is not older than 6 months, approval continues normally.
- Access is limited to Inventory Managers and Administrators.

## Date used for the 6-month rule

The module checks this order:

1. Original returned picking `date_done`
2. Original returned picking `scheduled_date`
3. Current return `create_date`

Override `_get_six_month_warning_reference_date()` if your business rule should use invoice date or sale order date instead.

## Odoo version

Manifest version: `19.0.1.0.0`
