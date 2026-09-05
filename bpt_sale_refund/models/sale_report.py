from odoo import models, fields

class SaleReport(models.Model):
    _inherit = 'sale.report'

    # Add the new states to the report's selection field
    # so the UI knows how to display and translate them.
    state = fields.Selection(
        selection_add=[
            ('refund', 'طلب ارجاع مبيعات'),
            ('refund_confirmed', 'امر ارجاع مبيعات مأكد')
        ],
    )