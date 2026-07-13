from odoo import fields, models


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    commercial_broker = fields.Many2one("hr.employee", string="المندوب التجاري")
    science_broker = fields.Many2one("hr.employee", string="المندوب العلمي")

    def _prepare_invoice(self):
        invoice_vals = super()._prepare_invoice()
        invoice_vals.update({
            "commercial_broker": self.commercial_broker.id,
            "science_broker": self.science_broker.id,
        })
        return invoice_vals
