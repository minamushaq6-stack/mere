from odoo import fields, models


class ReturnInvoiceSixMonthWarningWizard(models.TransientModel):
    _name = "return.invoice.six.month.warning.wizard"
    _description = "Return Invoice Six Month Warning Wizard"

    move_id = fields.Many2one(
        "account.move",
        string="Return Invoice / Credit Note",
        required=True,
        readonly=True,
    )
    reference_date = fields.Date(
        string="Reference Invoice Date",
        readonly=True,
    )
    message = fields.Text(
        string="Warning",
        readonly=True,
    )

    def action_approve_anyway(self):
        self.ensure_one()
        return self.move_id.with_context(
            skip_return_invoice_six_month_warning=True
        )._action_confirm_admin_approval_after_warning()
