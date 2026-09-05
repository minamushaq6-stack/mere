from odoo import models, fields

class AccountMove(models.Model):
    _inherit = "account.move"

    bpt_mandoub_id = fields.Many2one(
        "hr.employee",
        string="المندوب",
        tracking=True,
    )

class AccountPayment(models.Model):
    _inherit = "account.payment"

    def action_post(self):
        res = super().action_post()

        for pay in self:
            pay.move_id.write({"bpt_mandoub_id": self.mandoub_employee_id.id})