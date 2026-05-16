from odoo import models, fields, api

class AccountMove(models.Model):
    _inherit = 'account.move'

    bpt_amount_paid = fields.Monetary(
        string="المبلغ المدفوع", 
        compute="_bpt_compute_amount_paid",
        currency_field="currency_id",
        store=False # Set to True if you need to group/filter by this field in the tree view
    )

    @api.depends('amount_total', 'amount_residual')
    def _bpt_compute_amount_paid(self):
        for move in self:
            # Paid Amount = Total - Remaining Due
            move.bpt_amount_paid = move.amount_total - move.amount_residual