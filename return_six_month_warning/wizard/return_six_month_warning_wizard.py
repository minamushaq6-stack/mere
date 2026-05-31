# -*- coding: utf-8 -*-
from odoo import fields, models


class ReturnSixMonthWarningWizard(models.TransientModel):
    _name = "return.six.month.warning.wizard"
    _description = "Return Six Month Warning Wizard"

    picking_id = fields.Many2one(
        "stock.picking",
        string="Return",
        required=True,
        readonly=True,
    )
    message = fields.Text(
        string="Warning",
        readonly=True,
    )

    def action_approve_anyway(self):
        self.ensure_one()
        return self.picking_id.with_context(
            skip_six_month_return_warning=True
        ).action_confirm_admin_approval()
