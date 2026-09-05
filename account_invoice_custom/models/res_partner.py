from odoo import fields, models


class ResPartner(models.Model):
    _inherit = "res.partner"

    area = fields.Char(string="المنطقة")
