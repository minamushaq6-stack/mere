from odoo import fields, models


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    commercial_broker = fields.Many2one("hr.employee", string="\u0627\u0644\u0645\u0646\u062F\u0648\u0628 \u0627\u0644\u062A\u062C\u0627\u0631\u064A")
    science_broker = fields.Many2one("hr.employee", string="\u0627\u0644\u0645\u0646\u062F\u0648\u0628 \u0627\u0644\u0639\u0644\u0645\u064A")
