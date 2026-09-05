from odoo import _, fields, models


class ReturnInvoiceSixMonthWarningWizard(models.TransientModel):
    _name = "return.invoice.six.month.warning.wizard"
    _description = "Return Invoice Admin Approval Warning Wizard"

    move_id = fields.Many2one(
        "account.move",
        string="Credit Note",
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

    def action_send_admin_notification(self):
        self.ensure_one()
        self.move_id._request_return_admin_approval()
        return {
            "type": "ir.actions.client",
            "tag": "display_notification",
            "params": {
                "title": _("Notification Sent"),
                "message": _("Admin approval notification has been sent."),
                "type": "success",
                "sticky": False,
                "next": {"type": "ir.actions.client", "tag": "reload"},
            },
        }
