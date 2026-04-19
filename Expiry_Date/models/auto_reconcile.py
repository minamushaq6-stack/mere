# -*- coding: utf-8 -*-
from odoo import models, fields, api
from odoo.tools.float_utils import float_is_zero


class AccountPayment(models.Model):
    _inherit = "account.payment"

    auto_allocate = fields.Boolean(string="Auto Allocate To Invoices", default=True)

    mandoub_employee_id = fields.Many2one(
        "hr.employee",
        string="مندوب",
        tracking=True,
    )

    matched_invoice_ids = fields.Many2many(
        "account.move",
        compute="_compute_matched_invoice_ids",
        string="Matched Invoices",
        store=False,
    )

    @api.depends("move_id.line_ids.matched_debit_ids", "move_id.line_ids.matched_credit_ids")
    def _compute_matched_invoice_ids(self):
        for pay in self:
            invoices = self.env["account.move"]
            if pay.move_id:
                lines = pay.move_id.line_ids.filtered(
                    lambda l: l.account_id.account_type in ("asset_receivable", "liability_payable")
                )
                partials = (lines.matched_debit_ids | lines.matched_credit_ids)
                moves = (partials.debit_move_id.move_id | partials.credit_move_id.move_id)
                invoices = moves.filtered(lambda m: m.move_type in ("out_invoice", "out_refund", "out_receipt"))
            pay.matched_invoice_ids = invoices

    def _sync_mandoub_to_invoice(self, invoice_move):
        """Copy payment mandoub into invoice x_studio... field (if exists)."""
        self.ensure_one()
        if not self.mandoub_employee_id or not invoice_move:
            return

        field_name = "x_studio_related_field_56v_1j9ka90tr"
        if field_name not in invoice_move._fields:
            return  # الحقل غير موجود على الفاتورة

        # إذا تريد دائماً override احذف شرط "if not ..."
        if not invoice_move[field_name]:
            invoice_move.sudo().write({field_name: self.mandoub_employee_id.id})

    def action_post(self):
        res = super().action_post()
        for pay in self:
            if not pay.auto_allocate:
                continue
            if pay.partner_type != "customer" or pay.payment_type != "inbound":
                continue
            if not pay.partner_id or not pay.move_id:
                continue

            pay._auto_reconcile_customer_payment()
        return res

    def _auto_reconcile_customer_payment(self):
        self.ensure_one()

        company = self.company_id
        rounding = company.currency_id.rounding

        pay_lines = self.move_id.line_ids.filtered(
            lambda l: l.account_id.account_type == "asset_receivable"
                      and l.partner_id == self.partner_id
                      and not l.reconciled
        )
        if not pay_lines:
            return

        # credit line in receivable on inbound customer payment
        pay_lines = pay_lines.filtered(lambda l: l.balance < 0)
        if not pay_lines:
            return

        MoveLine = self.env["account.move.line"].sudo()

        for pay_line in pay_lines:
            if float_is_zero(abs(pay_line.amount_residual), precision_rounding=rounding):
                continue

            inv_lines = MoveLine.search([
                ("partner_id", "=", self.partner_id.id),
                ("company_id", "=", company.id),
                ("account_id", "=", pay_line.account_id.id),
                ("parent_state", "=", "posted"),
                ("reconciled", "=", False),
                ("balance", ">", 0),
                ("move_id.move_type", "in", ["out_invoice", "out_refund", "out_receipt"]),
            ], order="date_maturity asc, date asc, id asc")

            for inv_line in inv_lines:
                if float_is_zero(abs(pay_line.amount_residual), precision_rounding=rounding):
                    break

                # ✅ هنا ننسخ المندوب إلى الفاتورة قبل/مع التسوية
                self._sync_mandoub_to_invoice(inv_line.move_id)

                (pay_line + inv_line).reconcile()

    def action_draft(self):
        for pay in self:
            if pay.move_id:
                rec_lines = pay.move_id.line_ids.filtered(
                    lambda l: l.account_id.account_type in ("asset_receivable", "liability_payable")
                )
                rec_lines.remove_move_reconcile()
        return super().action_draft()
