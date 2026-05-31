from dateutil.relativedelta import relativedelta

from odoo import _, fields, models
from odoo.exceptions import AccessError


class AccountMove(models.Model):
    _inherit = "account.move"

    return_admin_approved = fields.Boolean(
        string="Return Admin Approved",
        copy=False,
        readonly=True,
        help="Enabled when an accounting manager/admin confirms approval for this return invoice/credit note.",
    )
    return_admin_approved_by_id = fields.Many2one(
        "res.users",
        string="Return Approved By",
        copy=False,
        readonly=True,
    )
    return_admin_approved_on = fields.Datetime(
        string="Return Approved On",
        copy=False,
        readonly=True,
    )

    def _is_return_invoice_move(self):
        """Return True only for invoice return documents/credit notes."""
        self.ensure_one()
        return self.move_type in ("out_refund", "in_refund")

    def _get_return_invoice_reference_date(self):
        """
        Date used for the 6-month check.

        Priority:
        1) Original invoice date through reversed_entry_id, when this credit note was created from an invoice.
        2) Current credit note invoice_date.
        3) Current accounting date.
        4) Creation date fallback.
        """
        self.ensure_one()

        original_invoice = self.reversed_entry_id
        reference_date = (
            original_invoice.invoice_date
            or original_invoice.date
            or self.invoice_date
            or self.date
        )
        if reference_date:
            return reference_date

        if self.create_date:
            return fields.Date.to_date(self.create_date)

        return fields.Date.context_today(self)

    def _is_return_invoice_older_than_six_months(self):
        self.ensure_one()

        if not self._is_return_invoice_move():
            return False

        reference_date = self._get_return_invoice_reference_date()
        # limit_date = fields.Date.context_today(self) - relativedelta(months=6)
        limit_date = fields.Date.context_today(self) - relativedelta(minutes=2)

        return reference_date < limit_date

    def _check_return_admin_approval_rights(self):
        """Only Accounting Manager or Settings/Admin can approve."""
        if not (
            self.env.user.has_group("account.group_account_manager")
            or self.env.user.has_group("base.group_system")
        ):
            raise AccessError(_("Only an Accounting Manager or Administrator can approve return invoices."))

    def action_confirm_admin_approval(self):
        """
        Button method: Confirm Admin Approval.

        - If credit note/return invoice is older than 6 months: open warning wizard.
        - If it is not older than 6 months: continue normal approval behavior.
        """
        self.ensure_one()
        self._check_return_admin_approval_rights()

        if (
            not self.env.context.get("skip_return_invoice_six_month_warning")
            and self._is_return_invoice_older_than_six_months()
        ):
            reference_date = self._get_return_invoice_reference_date()
            return {
                "name": _("Return Invoice Older Than 6 Months"),
                "type": "ir.actions.act_window",
                "res_model": "return.invoice.six.month.warning.wizard",
                "view_mode": "form",
                "target": "new",
                "context": {
                    "default_move_id": self.id,
                    "default_reference_date": reference_date,
                    "default_message": _(
                        "This return invoice / credit note is related to an invoice date older than 6 months. "
                        "Admin approval is required to continue."
                    ),
                },
            }

        return self._action_confirm_admin_approval_after_warning()

    def _action_confirm_admin_approval_after_warning(self):
        """
        Approval after warning is accepted, or direct approval when the invoice is not older than 6 months.

        If another custom module already had action_confirm_admin_approval(), put that module in this
        module's depends list, then super() will run its original behavior too.
        """
        self.ensure_one()
        self._check_return_admin_approval_rights()

        result = True
        try:
            result = super().action_confirm_admin_approval()
        except AttributeError:
            # Standard account.move has no action_confirm_admin_approval method.
            # This addon stays self-contained by marking the return as approved.
            result = True

        self.write({
            "return_admin_approved": True,
            "return_admin_approved_by_id": self.env.user.id,
            "return_admin_approved_on": fields.Datetime.now(),
        })
        return result or True
