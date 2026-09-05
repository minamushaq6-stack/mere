# -*- coding: utf-8 -*-

from odoo import api, fields, models, _
from odoo.exceptions import ValidationError


class SaleOrderLine(models.Model):
    _inherit = "sale.order.line"

    # Odoo's default "Discount" decimal accuracy is 2 digits.  A fixed amount
    # often needs a repeating percentage (for example 1,000 / 1,681,300), so
    # two digits changes the amount that is actually applied.  Keep enough
    # percentage precision for the final currency rounding to preserve the
    # amount entered by the user.
    discount = fields.Float(digits=(16, 12))

    fixed_discount_enabled = fields.Boolean(
        string="Fixed Discount",
        copy=True,
        help="If enabled, this sale order line uses a fixed discount amount "
             "instead of manually entering the discount percentage.",
    )

    fixed_discount_amount = fields.Monetary(
        string="Fixed Discount Amount per Unit",
        currency_field="currency_id",
        copy=True,
        help="Fixed discount amount for each unit on this sale order line. "
             "This is converted automatically to Odoo's discount percentage.",
    )

    fixed_discount_note = fields.Text(
        string="Fixed Discount Note",
        copy=True,
    )

    fixed_discount_base_amount = fields.Monetary(
        string="Discount Base Amount",
        currency_field="currency_id",
        compute="_compute_fixed_discount_base_amount",
        store=True,
        help="Line amount before discount. Used to calculate the discount percentage.",
    )

    fixed_discount_applied_amount = fields.Monetary(
        string="Applied Fixed Discount",
        currency_field="currency_id",
        compute="_compute_fixed_discount_applied_amount",
        store=True,
        help="Total fixed discount applied to the line: the per-unit discount "
             "multiplied by quantity and capped at the line amount.",
    )

    @api.depends("price_unit", "product_uom_qty")
    def _compute_fixed_discount_base_amount(self):
        for line in self:
            if line.display_type:
                line.fixed_discount_base_amount = 0.0
            else:
                line.fixed_discount_base_amount = (line.price_unit or 0.0) * (line.product_uom_qty or 0.0)

    @api.depends(
        "fixed_discount_enabled",
        "fixed_discount_amount",
        "price_unit",
        "product_uom_qty",
    )
    def _compute_fixed_discount_applied_amount(self):
        for line in self:
            base_amount = (line.price_unit or 0.0) * (line.product_uom_qty or 0.0)
            if line.display_type or not line.fixed_discount_enabled or base_amount <= 0:
                line.fixed_discount_applied_amount = 0.0
            else:
                quantity = line.product_uom_qty or 0.0
                total_discount = max(line.fixed_discount_amount or 0.0, 0.0) * quantity

                # The percentage is only Odoo's internal representation. Show
                # the total per-unit discount applied across the line quantity.
                line.fixed_discount_applied_amount = min(
                    total_discount,
                    base_amount,
                )

    @api.constrains("fixed_discount_amount")
    def _check_fixed_discount_amount(self):
        for line in self:
            if line.fixed_discount_amount < 0:
                raise ValidationError(_("Fixed Discount Amount cannot be negative."))

    def _get_fixed_discount_base_amount(self):
        self.ensure_one()
        if self.display_type:
            return 0.0
        return (self.price_unit or 0.0) * (self.product_uom_qty or 0.0)

    def _get_discount_percent_from_fixed_amount(self):
        self.ensure_one()

        base_amount = self._get_fixed_discount_base_amount()
        if base_amount <= 0:
            return 0.0

        quantity = self.product_uom_qty or 0.0
        total_fixed_amount = (self.fixed_discount_amount or 0.0) * quantity

        # Do not allow discount percentage to go below 0 or above 100.
        if total_fixed_amount <= 0:
            return 0.0

        if total_fixed_amount >= base_amount:
            return 100.0

        return (total_fixed_amount / base_amount) * 100.0

    def _apply_fixed_discount_amount(self):
        """Convert the fixed per-unit amount into Odoo's discount percent."""
        for line in self:
            if not line.fixed_discount_enabled:
                continue

            if line.display_type:
                continue

            line.discount = line._get_discount_percent_from_fixed_amount()

    @api.depends(
        "product_id",
        "product_uom_id",
        "product_uom_qty",
        "price_unit",
        "fixed_discount_enabled",
        "fixed_discount_amount",
    )
    def _compute_discount(self):
        """
        Keep normal Odoo discount computation, then override discount percent
        only for lines where Fixed Discount is enabled.
        """
        super()._compute_discount()

        fixed_lines = self.filtered(lambda line: line.fixed_discount_enabled)
        fixed_lines._apply_fixed_discount_amount()

    @api.onchange("fixed_discount_enabled")
    def _onchange_fixed_discount_enabled(self):
        for line in self:
            if line.fixed_discount_enabled:
                # Convert the current percentage to a per-unit discount amount.
                # Example: unit price 100, qty 2, discount 10% => amount 10.
                if not line.fixed_discount_amount and line.discount:
                    line.fixed_discount_amount = (line.price_unit or 0.0) * (
                        (line.discount or 0.0) / 100.0
                    )

                line._apply_fixed_discount_amount()
            else:
                # Disable fixed discount and let normal Odoo discount behavior work again.
                line.fixed_discount_amount = 0.0
                if line.product_id and line.product_uom_id:
                    line.with_context(force_price_recomputation=True)._compute_discount()

    @api.onchange("fixed_discount_amount")
    def _onchange_fixed_discount_amount(self):
        for line in self:
            if not line.fixed_discount_enabled:
                continue

            # A per-unit discount cannot exceed the unit price.
            unit_price = line.price_unit or 0.0
            if unit_price > 0 and line.fixed_discount_amount > unit_price:
                line.fixed_discount_amount = unit_price

            line._apply_fixed_discount_amount()

    @api.onchange(
        "price_unit",
        "product_uom_qty",
        "product_uom_id",
        "product_id",
        "tax_ids",
    )
    def _onchange_keep_fixed_discount_after_line_changes(self):
        """
        If user changes product, quantity, UoM, price, or taxes,
        keep the fixed per-unit discount amount and recalculate the percentage.
        """
        for line in self:
            if not line.fixed_discount_enabled:
                continue

            unit_price = line.price_unit or 0.0
            if unit_price > 0 and line.fixed_discount_amount > unit_price:
                line.fixed_discount_amount = unit_price

            line._apply_fixed_discount_amount()

    @api.model_create_multi
    def create(self, vals_list):
        """
        Server-side safety:
        If line is created with fixed_discount_enabled=True and no amount,
        convert the provided percentage into a fixed per-unit amount when possible.
        """
        for vals in vals_list:
            if vals.get("fixed_discount_enabled") and "fixed_discount_amount" not in vals:
                price_unit = vals.get("price_unit") or 0.0
                discount = vals.get("discount") or 0.0
                vals["fixed_discount_amount"] = price_unit * (discount / 100.0)

        lines = super().create(vals_list)

        fixed_lines = lines.filtered(lambda line: line.fixed_discount_enabled)
        fixed_lines._apply_fixed_discount_amount()

        return lines

    def write(self, vals):
        """
        Server-side safety:
        If fixed discount changes from import/server action,
        re-apply the calculated discount percentage.
        """
        res = super().write(vals)

        if any(
            field_name in vals
            for field_name in [
                "fixed_discount_enabled",
                "fixed_discount_amount",
                "price_unit",
                "product_uom_qty",
                "product_uom_id",
                "product_id",
                "tax_ids",
            ]
        ):
            fixed_lines = self.filtered(lambda line: line.fixed_discount_enabled)
            fixed_lines._apply_fixed_discount_amount()

        return res
