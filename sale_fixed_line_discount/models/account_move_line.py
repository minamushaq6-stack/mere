# -*- coding: utf-8 -*-

from odoo import fields, models


class AccountMoveLine(models.Model):
    _inherit = "account.move.line"

    # Preserve the precise percentage when a fixed-discount sale line is
    # copied to an invoice.  Without this, the invoice rounds back to Odoo's
    # default two decimal places and changes its subtotal.
    discount = fields.Float(digits=(16, 12))
