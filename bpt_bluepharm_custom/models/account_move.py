from odoo import models, fields, api

class AccountMove(models.Model):
    _inherit = 'account.move'

    commercial_broker = fields.Many2one(
        "hr.employee",
        string="\u0627\u0644\u0645\u0646\u062F\u0648\u0628 \u0627\u0644\u062A\u062C\u0627\u0631\u064A",
        copy=True,
    )
    science_broker = fields.Many2one(
        "hr.employee",
        string="\u0627\u0644\u0645\u0646\u062F\u0648\u0628 \u0627\u0644\u0639\u0644\u0645\u064A",
        copy=True,
    )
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