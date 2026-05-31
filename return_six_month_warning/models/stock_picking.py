# -*- coding: utf-8 -*-
from dateutil.relativedelta import relativedelta

from odoo import _, api, fields, models
from odoo.exceptions import AccessError


class StockPicking(models.Model):
    _inherit = "stock.picking"

    is_return_picking = fields.Boolean(
        string="Is Return Picking",
        compute="_compute_is_return_picking",
        store=False,
    )
    return_admin_approved = fields.Boolean(
        string="Return Admin Approved",
        copy=False,
        tracking=True,
    )
    return_admin_approved_by_id = fields.Many2one(
        "res.users",
        string="Return Approved By",
        copy=False,
        readonly=True,
        tracking=True,
    )
    return_admin_approved_date = fields.Datetime(
        string="Return Approved Date",
        copy=False,
        readonly=True,
        tracking=True,
    )

    @api.depends("move_ids.origin_returned_move_id", "move_ids.origin_returned_move_id.picking_id")
    def _compute_is_return_picking(self):
        """Detect standard Odoo return pickings.

        Standard stock returns create stock.move lines with origin_returned_move_id
        pointing to the original move. This is safer than checking the name/origin text.
        """
        for picking in self:
            picking.is_return_picking = bool(
                picking.move_ids.filtered(lambda move: move.origin_returned_move_id)
            )

    def _check_return_admin_approval_access(self):
        """Only administrators and inventory managers can approve old returns."""
        user = self.env.user
        if not (
            user.has_group("base.group_system")
            or user.has_group("stock.group_stock_manager")
        ):
            raise AccessError(_("Only an Administrator or Inventory Manager can approve this return."))

    def _get_six_month_warning_reference_date(self):
        """Date used to calculate the 6-month return warning.

        Priority:
        1) Original picking date_done from returned stock moves
        2) Original picking scheduled_date from returned stock moves
        3) Current return create_date

        Override this method if your policy should use invoice date or sale order date.
        """
        self.ensure_one()

        original_pickings = self.move_ids.mapped("origin_returned_move_id.picking_id")
        original_pickings = original_pickings.filtered(lambda p: p.date_done or p.scheduled_date)

        if original_pickings:
            original_pickings = original_pickings.sorted(
                key=lambda p: p.date_done or p.scheduled_date or fields.Datetime.now()
            )
            return original_pickings[0].date_done or original_pickings[0].scheduled_date

        return self.create_date

    def _is_return_older_than_six_months(self):
        self.ensure_one()
        reference_date = self._get_six_month_warning_reference_date()
        if not reference_date:
            return False

        reference_dt = fields.Datetime.to_datetime(reference_date)
        # limit_dt = fields.Datetime.now() - relativedelta(months=6)
        limit_dt = fields.Datetime.now() - relativedelta(minutes=2)

        return reference_dt < limit_dt

    def _open_six_month_warning_wizard(self):
        self.ensure_one()
        reference_date = self._get_six_month_warning_reference_date()
        date_text = fields.Datetime.to_string(reference_date) if reference_date else _("Unknown")

        return {
            "name": _("Return Older Than 6 Months"),
            "type": "ir.actions.act_window",
            "res_model": "return.six.month.warning.wizard",
            "view_mode": "form",
            "target": "new",
            "context": {
                "default_picking_id": self.id,
                "default_message": _(
                    "Warning: this return is older than 6 months.\n\n"
                    "Reference date: %s\n\n"
                    "Admin approval is required before continuing.\n\n"
                    "تنبيه: هذا المرتجع تجاوز مدة 6 أشهر، ويحتاج موافقة الأدمن للاستمرار."
                ) % date_text,
            },
        }

    def action_confirm_admin_approval(self):
        """Button method for Confirm Admin Approval.

        Odoo 19 behavior:
        - If this is a return older than 6 months, open a wizard warning.
        - If it is not older than 6 months, continue normal behavior directly.
        - If another custom module already defines action_confirm_admin_approval and this
          module depends on it, call that original behavior through super().
        - If no original method exists, mark the picking as approved.
        """
        self.ensure_one()
        self._check_return_admin_approval_access()

        if (
            not self.env.context.get("skip_six_month_return_warning")
            and self.is_return_picking
            and self._is_return_older_than_six_months()
        ):
            return self._open_six_month_warning_wizard()

        return self._run_original_or_default_admin_approval()

    def _run_original_or_default_admin_approval(self):
        """Call previous admin approval behavior if available, otherwise use default."""
        self.ensure_one()
        try:
            return super(StockPicking, self).action_confirm_admin_approval()
        except AttributeError:
            return self._action_default_confirm_admin_approval()

    def _action_default_confirm_admin_approval(self):
        """Fallback behavior when the project has no existing admin approval method."""
        self.ensure_one()
        self.write({
            "return_admin_approved": True,
            "return_admin_approved_by_id": self.env.user.id,
            "return_admin_approved_date": fields.Datetime.now(),
        })
        self.message_post(
            body=_("Return admin approval confirmed by %s.") % self.env.user.display_name
        )
        return True
