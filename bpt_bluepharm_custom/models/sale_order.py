from odoo import models, fields, api

class AccountMove(models.Model):
    _inherit = 'sale.order'

    commercial_broker = fields.Many2one("hr.employee", string="المندوب التجاري")
    science_broker = fields.Many2one("hr.employee", string="المندوب العلمي")