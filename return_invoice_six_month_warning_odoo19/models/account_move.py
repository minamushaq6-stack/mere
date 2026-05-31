from dateutil.relativedelta import relativedelta

from odoo import _, fields, models
from odoo.exceptions import AccessError, UserError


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
        2) Original invoice accounting date.
        3) Current credit note invoice date.
        4) Current accounting date.
        5) Creation date fallback.
        """
        self.ensure_one()

        original_invoice = self.reversed_entry_id
        # reference_date = (
        #     original_invoice.invoice_date
        #     or original_invoice.date
        #     or self.invoice_date
        #     or self.date
        # )
        reference_date = original_invoice.invoice_date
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
        limit_date = fields.Date.context_today(self) - relativedelta(days=1)

        return reference_date < limit_date

    def _return_invoice_needs_admin_approval(self):
        """True when posting must be blocked until admin approval is accepted."""
        self.ensure_one()
        return (
            self._is_return_invoice_move()
            and self._is_return_invoice_older_than_six_months()
            and not self.return_admin_approved
        )

    def _check_return_admin_approval_rights(self):
        """Only Accounting Manager or Settings/Admin can approve."""
        if not (
            self.env.user.has_group("account.group_account_manager")
            or self.env.user.has_group("base.group_system")
        ):
            raise AccessError(_("Only an Accounting Manager or Administrator can approve return invoices."))

    def _open_return_invoice_six_month_warning_wizard(self):
        self.ensure_one()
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

    def action_post(self):
        """
        Protect the normal Odoo Confirm button too.

        Without this override, users can bypass the custom Confirm Admin Approval button
        by clicking the standard Confirm button on the invoice/credit note form.
        """
        if not self.env.context.get("skip_return_invoice_six_month_warning"):
            moves_need_approval = self.filtered(lambda move: move._return_invoice_needs_admin_approval())
            if moves_need_approval:
                if len(moves_need_approval) > 1:
                    raise UserError(_(
                        "Some return invoices / credit notes are older than 6 months. "
                        "Please open each one and approve it using Confirm Admin Approval."
                    ))
                return moves_need_approval._open_return_invoice_six_month_warning_wizard()

        return super().action_post()

    def action_confirm_admin_approval(self):
        """
        Button method: Confirm Admin Approval.

        - Older than 6 months: show warning wizard first.
        - Not older than 6 months: behave like normal Confirm/Post.
        """
        self.ensure_one()
        self._check_return_admin_approval_rights()

        if (
            not self.env.context.get("skip_return_invoice_six_month_warning")
            and self._return_invoice_needs_admin_approval()
        ):
            return self._open_return_invoice_six_month_warning_wizard()

        return self._action_confirm_admin_approval_after_warning()

    def _action_confirm_admin_approval_after_warning(self):
        """
        Called after the warning is accepted, or directly when no warning is required.
        It marks the approval, then posts the credit note if still in draft.
        """
        self.ensure_one()
        self._check_return_admin_approval_rights()

        if self._is_return_invoice_move() and not self.return_admin_approved:
            self.write({
                "return_admin_approved": True,
                "return_admin_approved_by_id": self.env.user.id,
                "return_admin_approved_on": fields.Datetime.now(),
            })

        # If this module is installed alone, this is the real normal behavior.
        # It also prevents bypass because action_post() itself is protected above.
        if self.state == "draft":
            return self.with_context(skip_return_invoice_six_month_warning=True).action_post()

        return True
