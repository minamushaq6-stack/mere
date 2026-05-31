from odoo import fields, models


class AccountMove(models.Model):
    _inherit = "account.move"

    commercial_rep_id = fields.Many2one(
        "hr.employee",
        string="المندوب التجاري",
        tracking=True,
    )


class SaleOrderLine(models.Model):
    _inherit = "sale.order.line"

    free_qty = fields.Integer(
        string="عدد القطع المجانية",
        default=0,
        help="Additional free units shipped to the customer at no cost. "
             "Added to the delivered quantity but not to the invoice subtotal.",
    )

    def _get_qty_procurement(self, previous_product_uom_qty=False):
        qty = super()._get_qty_procurement(previous_product_uom_qty)
        return qty - (self.free_qty or 0.0)

    def _get_delivered_lot_info(self):
        """Same semantics as AccountMoveLine._get_delivered_lot_info but
        anchored on the SO line itself (used when the custom invoice PDF
        prints SO product lines instead of account.move lines)."""
        self.ensure_one()
        smls = self.env["stock.move.line"].sudo().search([
            ("move_id.sale_line_id", "=", self.id),
            ("state", "not in", ("draft", "cancel")),
            ("lot_id", "!=", False),
        ])
        seen = set()
        result = []
        for sml in smls:
            if sml.lot_id.id in seen:
                continue
            seen.add(sml.lot_id.id)
            exp = sml.lot_id.expiration_date
            result.append({
                "batch": sml.lot_id.name or "",
                "expiration_date": exp.strftime("%Y-%m-%d") if exp else "",
            })
        return result


class AccountMoveLine(models.Model):
    _inherit = "account.move.line"

    def _get_delivered_lot_info(self):
        """Batch number + expiration date from the outgoing stock move lines
        that were delivered against this invoice line's sale lines. Unique per lot.
        Returns a list of dicts with 'batch' and 'expiration_date' (formatted string)."""
        self.ensure_one()
        if not self.sale_line_ids:
            return []
        smls = self.env["stock.move.line"].sudo().search([
            ("move_id.sale_line_id", "in", self.sale_line_ids.ids),
            ("state", "not in", ("draft", "cancel")),
            ("lot_id", "!=", False),
        ])
        seen = set()
        result = []
        for sml in smls:
            if sml.lot_id.id in seen:
                continue
            seen.add(sml.lot_id.id)
            exp = sml.lot_id.expiration_date
            result.append({
                "batch": sml.lot_id.name or "",
                "expiration_date": exp.strftime("%Y-%m-%d") if exp else "",
            })
        return result
