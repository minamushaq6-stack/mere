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
    return_admin_approval_requested = fields.Boolean(
        string="Return Admin Approval Requested",
        copy=False,
        readonly=True,
        help="Enabled after the employee sends an admin approval notification.",
    )
    return_admin_approval_requested_by_id = fields.Many2one(
        "res.users",
        string="Return Approval Requested By",
        copy=False,
        readonly=True,
    )
    return_admin_approval_requested_on = fields.Datetime(
        string="Return Approval Requested On",
        copy=False,
        readonly=True,
    )
    return_reference_date = fields.Date(
        string="Return Reference Date",
        compute="_compute_return_invoice_approval_flags",
        readonly=True,
    )
    return_is_old_refund = fields.Boolean(
        string="Return Older Than Allowed Period",
        compute="_compute_return_invoice_approval_flags",
        readonly=True,
    )

    def _is_return_invoice_move(self):
        self.ensure_one()
        return self.move_type in ("out_refund", "in_refund")

    def _get_return_invoice_reference_date(self):
        """Use the original invoice date when the credit note reverses an invoice."""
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
            return fields.Date.to_date(reference_date)
        if self.create_date:
            return fields.Date.to_date(self.create_date)
        return fields.Date.context_today(self)

    def _get_return_invoice_limit_date(self):
        """
        Production rule: older than 6 months.

        For quick testing only, temporarily change to:
            return fields.Date.context_today(self) - relativedelta(days=1)
        """
        self.ensure_one()
        # return fields.Date.context_today(self) - relativedelta(months=6)
        return fields.Date.context_today(self) - relativedelta(days=2)


    def _compute_return_invoice_approval_flags(self):
        for move in self:
            reference_date = False
            is_old_refund = False
            if move._is_return_invoice_move():
                reference_date = move._get_return_invoice_reference_date()
                limit_date = move._get_return_invoice_limit_date()
                # <= means the exact limit day is included. Use < if you want strictly before the limit day.
                is_old_refund = bool(reference_date and reference_date <= limit_date)
            move.return_reference_date = reference_date
            move.return_is_old_refund = is_old_refund

    def _return_invoice_needs_admin_approval(self):
        self.ensure_one()
        return (
            self._is_return_invoice_move()
            and self.return_is_old_refund
            and not self.return_admin_approved
        )

    def _check_return_admin_approval_rights(self):
        if not (
            self.env.user.has_group("account.group_account_manager")
            or self.env.user.has_group("base.group_system")
        ):
            raise AccessError(_("Only an Accounting Manager or Administrator can approve return invoices."))

    def _open_return_invoice_warning_wizard(self):
        self.ensure_one()
        return {
            "name": _("Return Invoice Needs Admin Approval"),
            "type": "ir.actions.act_window",
            "res_model": "return.invoice.six.month.warning.wizard",
            "view_mode": "form",
            "target": "new",
            "context": {
                "default_move_id": self.id,
                "default_reference_date": self.return_reference_date,
                "default_message": _(
                    "This credit note is related to an invoice date older than the allowed return period. "
                    "Send a notification to an Accounting Manager / Administrator for approval."
                ),
            },
        }

    def _get_return_admin_approval_users(self):
        self.ensure_one()

        Users = self.env["res.users"].sudo()

        internal_users = Users.search([
            ("active", "=", True),
            ("share", "=", False),
        ])

        admin_users = internal_users.filtered(
            lambda user:
                user.has_group("account.group_account_manager")
                or user.has_group("base.group_system")
        )

        return admin_users
    def _request_return_admin_approval(self):
        self.ensure_one()

        if not self._return_invoice_needs_admin_approval():
            return False

        self.write({
            "return_admin_approval_requested": True,
            "return_admin_approval_requested_by_id": self.env.user.id,
            "return_admin_approval_requested_on": fields.Datetime.now(),
        })

        summary = _("Approve old credit note")
        note = _(
            "Credit note %(name)s needs admin approval because its reference invoice date is %(date)s."
        ) % {
            "name": self.name or self.display_name,
            "date": self.return_reference_date,
        }

        admin_users = self._get_return_admin_approval_users()

        if not admin_users:
            raise UserError(_(
                "No Accounting Manager or Administrator user was found to approve this return invoice."
            ))

        activity_type = self.env.ref("mail.mail_activity_data_todo", raise_if_not_found=False)
        admin_users = self._get_return_admin_approval_users()
        if activity_type and admin_users:
            Activity = self.env["mail.activity"].sudo()
            model_id = self.env["ir.model"]._get_id(self._name)
            for user in admin_users:
                exists = Activity.search_count([
                    ("res_model_id", "=", model_id),
                    ("res_id", "=", self.id),
                    ("activity_type_id", "=", activity_type.id),
                    ("user_id", "=", user.id),
                    ("summary", "=", summary),
                ])
                if not exists:
                    self.activity_schedule(
                        "mail.mail_activity_data_todo",
                        summary=summary,
                        note=note,
                        user_id=user.id,
                    )

        self.message_post(
            body=_(
                "Admin approval was requested for this old credit note by %(user)s. "
                "Reference invoice date: %(date)s."
            ) % {
                "user": self.env.user.display_name,
                "date": self.return_reference_date,
            }
        )
        return True

    def action_post(self):
        """Protect the normal Odoo Confirm button."""
        if not self.env.context.get("skip_return_invoice_admin_approval"):
            moves_need_approval = self.filtered(lambda move: move._return_invoice_needs_admin_approval())
            if moves_need_approval:
                if len(moves_need_approval) > 1:
                    raise UserError(_(
                        "Some credit notes need admin approval. Please open each one and send approval notification."
                    ))

                move = moves_need_approval[0]
                if move.return_admin_approval_requested:
                    raise UserError(_(
                        "Admin approval notification was already sent. "
                        "Please wait for an Accounting Manager / Administrator to approve this credit note."
                    ))
                return move._open_return_invoice_warning_wizard()

        return super().action_post()

    def action_confirm_admin_approval(self):
        """
        Admin button only.

        - Less than the allowed period: normal confirm/post.
        - Older than the allowed period: approve then post.
        """
        self.ensure_one()
        self._check_return_admin_approval_rights()

        if not self._is_return_invoice_move():
            return self.action_post()

        if not self.return_is_old_refund:
            return self.action_post()

        self.write({
            "return_admin_approved": True,
            "return_admin_approved_by_id": self.env.user.id,
            "return_admin_approved_on": fields.Datetime.now(),
            "return_admin_approval_requested": False,
        })
        self.message_post(
            body=_("Old credit note approved by %(user)s.") % {
                "user": self.env.user.display_name,
            }
        )

        if self.state == "draft":
            return self.with_context(skip_return_invoice_admin_approval=True).action_post()
        return True
