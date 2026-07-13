from odoo import models, fields, api


class AccountMove(models.Model):
    _inherit = 'account.move'

    commercial_broker = fields.Many2one(
        "hr.employee",
        string="\u0627\u0644\u0645\u0646\u062F\u0648\u0628 \u0627\u0644\u062A\u062C\u0627\u0631\u064A",
        compute="_compute_brokers_from_sale_order",
        readonly=True,
    )
    science_broker = fields.Many2one(
        "hr.employee",
        string="\u0627\u0644\u0645\u0646\u062F\u0648\u0628 \u0627\u0644\u0639\u0644\u0645\u064A",
        compute="_compute_brokers_from_sale_order",
        readonly=True,
    )
    bpt_amount_paid = fields.Monetary(
        string="\u0627\u0644\u0645\u0628\u0644\u063A \u0627\u0644\u0645\u062F\u0641\u0648\u0639",
        compute="_bpt_compute_amount_paid",
        currency_field="currency_id",
        store=False,
    )

    @api.depends('amount_total', 'amount_residual')
    def _bpt_compute_amount_paid(self):
        for move in self:
            move.bpt_amount_paid = move.amount_total - move.amount_residual

    @api.depends(
        "invoice_origin",
        "invoice_line_ids.sale_line_ids.order_id.commercial_broker",
        "invoice_line_ids.sale_line_ids.order_id.science_broker",
    )
    def _compute_brokers_from_sale_order(self):
        SaleOrder = self.env["sale.order"]
        for move in self:
            sale_order = move.invoice_line_ids.mapped("sale_line_ids.order_id")[:1]
            if not sale_order and move.invoice_origin:
                origin_names = [
                    name.strip()
                    for name in move.invoice_origin.split(",")
                    if name.strip()
                ]
                if origin_names:
                    sale_order = SaleOrder.search([("name", "in", origin_names)], limit=1)

            move.commercial_broker = sale_order.commercial_broker if sale_order else False
            move.science_broker = sale_order.science_broker if sale_order else False
