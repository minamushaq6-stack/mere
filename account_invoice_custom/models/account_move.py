from odoo import models, fields, api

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
        
    selected_lot_id = fields.Many2one(
        "stock.lot",
        string="Lot / Serial",
        compute="_compute_selected_lot_info",
        store=True,
        readonly=True,
        index=True,
    )

    selected_lot_number = fields.Char(
        string="Lot / Serial",
        compute="_compute_selected_lot_info",
        store=True,
        readonly=True,
        index=True,
    )

    selected_lot_expiration_date = fields.Datetime(
        string="Expiration Date",
        compute="_compute_selected_lot_info",
        store=True,
        readonly=True,
    )

    bonus_qty = fields.Float(
        string="BONUS",
        compute="_compute_bonus_qty",
        store=False,
        readonly=True,
        index=True,
    )

    line_refund_amount = fields.Float(
        string="Refund Amount",
        compute="_compute_line_refund_amount",
        store=False,
        readonly=True,
        help="Computes the total refunded amount from posted credit notes related to the same SO/PO line."
    )

    @api.depends(
        "purchase_line_id", 
        "sale_line_ids", 
        "move_id.move_type", 
        "move_id.state"
    )
    def _compute_line_refund_amount(self):
        for line in self:
            refund_amount = 0.0
            
            # We only calculate this for standard invoices, not for the refunds themselves
            if line.move_id.move_type in ('out_invoice', 'in_invoice', 'entry'):
                # Base domain to find posted refund lines
                domain = [
                    ('move_id.move_type', 'in', ('out_refund', 'in_refund')),
                    ('move_id.state', '=', 'posted'),
                    ('id', '!=', line.id), # Exclude the line itself just in case
                ]
                
                refund_lines = self.env['account.move.line']

                # Check if it's related to a Purchase Order
                if line.purchase_line_id:
                    po_domain = domain + [('purchase_line_id', '=', line.purchase_line_id.id)]
                    refund_lines = self.env['account.move.line'].search(po_domain)
                    
                # Check if it's related to a Sale Order
                elif line.sale_line_ids:
                    so_domain = domain + [('sale_line_ids', 'in', line.sale_line_ids.ids)]
                    refund_lines = self.env['account.move.line'].search(so_domain)

                # Sum the untaxed amount (price_subtotal) of the matched refund lines
                if refund_lines:
                    refund_amount = sum(refund_lines.mapped('price_subtotal'))
                    
            line.line_refund_amount = refund_amount

    def _compute_bonus_qty(self):
        for line in self:
            if line.purchase_line_id:
                line.bonus_qty = line.purchase_line_id.bonus_qty
            else:
                sale_line = line.sale_line_ids.filtered(
                    lambda sol: sol.selected_lot_id or sol.selected_lot_expiration_date
                )[:1]
                if sale_line:
                    line.bonus_qty = sale_line.free_qty
                else:
                    line.bonus_qty = 0

    @api.depends(
        "sale_line_ids",
        "sale_line_ids.selected_lot_id",
        "sale_line_ids.selected_lot_expiration_date"
    )
    def _compute_selected_lot_info(self):
        for line in self:
            if line.purchase_line_id and (line.purchase_line_id.batch_ref or line.purchase_line_id.expiry_date):
                line.selected_lot_expiration_date = line.purchase_line_id.expiry_date
                line.selected_lot_number = line.purchase_line_id.batch_ref
                line.selected_lot_id = False
            else:
                sale_line = line.sale_line_ids.filtered(
                    lambda sol: sol.selected_lot_id or sol.selected_lot_expiration_date
                )[:1]
                if sale_line:
                    line.selected_lot_id = sale_line.selected_lot_id
                    line.selected_lot_expiration_date = sale_line.selected_lot_expiration_date
                    line.selected_lot_number = False
                else:
                    line.selected_lot_id = False
                    line.selected_lot_expiration_date = False 
                    line.selected_lot_number = False

