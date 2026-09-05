import logging

from odoo import Command, fields
from odoo.addons.purchase_stock.tests.common import PurchaseTestCommon
from odoo.tests import tagged


_logger = logging.getLogger(__name__)

@tagged("post_install", "-at_install")
class TestPurchaseBonus(PurchaseTestCommon):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.product_bonus = cls.product_fifo_auto.copy({
            "name": "Vitera Tablet",
            "purchase_method": "receive",
        })

    def _create_purchase(self, quantity, price_unit, bonus=0.0, discount=0.0, currency=None):
        order = self.env["purchase.order"].create({
            "partner_id": self.vendor.id,
            "currency_id": (currency or self.company.currency_id).id,
            "order_line": [Command.create({
                "product_id": self.product_bonus.id,
                "product_qty": quantity,
                "product_uom_id": self.product_bonus.uom_id.id,
                "price_unit": price_unit,
                "discount": discount,
                "bonus_qty": bonus,
                "batch_ref": "H00226536" if bonus else False,
                "tax_ids": [Command.clear()],
            })],
        })
        order.button_confirm()
        return order

    def _receive_and_bill(self, order, received_quantity):
        stock_move = self._receive(order, quantity=received_quantity).ensure_one()
        bill = self._create_bill(purchase_order=order, post=False)
        bill.invoice_date = fields.Date.today()
        return stock_move, bill

    def _assert_move_balanced(self, move):
        self.assertEqual(
            move.company_currency_id.round(sum(move.line_ids.mapped("balance"))),
            0.0,
        )

    def _log_move_lines(self, move):
        for line in move.line_ids:
            _logger.info(
                "account.move=%s type=%s state=%s line=%s account=%s "
                "debit=%s credit=%s amount_currency=%s currency=%s "
                "quantity=%s price_unit=%s product=%s",
                move.id,
                move.move_type,
                move.state,
                line.id,
                line.account_id.display_name,
                line.debit,
                line.credit,
                line.amount_currency,
                line.currency_id.display_name,
                line.quantity,
                line.price_unit,
                line.product_id.display_name,
            )

    def test_bonus_changes_stock_quantity_not_vendor_payable(self):
        order = self._create_purchase(5700.0, 2.0, bonus=700.0)

        self.assertEqual(order.amount_untaxed, 11400.0)
        self.assertEqual(order.picking_ids.move_ids.product_uom_qty, 6400.0)

        stock_move, bill = self._receive_and_bill(order, 6400.0)
        bill_line = bill.invoice_line_ids.filtered(lambda line: line.display_type == "product").ensure_one()

        self.assertEqual(order.order_line.qty_received, 6400.0)
        self.assertEqual(bill_line.quantity, 5700.0)
        self.assertEqual(bill_line.price_subtotal, 11400.0)
        payable = bill.line_ids.filtered(
            lambda line: line.account_id.account_type == "liability_payable"
        ).ensure_one()
        self.assertEqual(bill_line.debit, 11400.0)
        self.assertEqual(bill_line.credit, 0.0)
        self.assertEqual(bill_line.amount_currency, 11400.0)
        self.assertEqual(payable.debit, 0.0)
        self.assertEqual(payable.credit, 11400.0)
        self.assertEqual(payable.amount_currency, -11400.0)
        self._log_move_lines(bill)
        self._assert_move_balanced(bill)

        bill.action_post()
        self.assertEqual(bill.amount_total, 11400.0)
        self.assertEqual(stock_move.value, 11400.0)
        self._assert_move_balanced(bill)

    def test_purchase_without_bonus_keeps_standard_behavior(self):
        order = self._create_purchase(5700.0, 2.0)
        stock_move, bill = self._receive_and_bill(order, 5700.0)
        bill_line = bill.invoice_line_ids.filtered(lambda line: line.display_type == "product").ensure_one()

        self.assertEqual(order.order_line.qty_received, 5700.0)
        self.assertEqual(bill_line.quantity, 5700.0)
        self.assertEqual(bill_line.price_subtotal, 11400.0)

        bill.action_post()
        self.assertEqual(stock_move.value, 11400.0)
        self._assert_move_balanced(bill)

    def test_bonus_purchase_in_usd_with_iqd_company_currency(self):
        usd = self.env.ref("base.USD")
        iqd = self.env.ref("base.IQD")
        usd.active = True
        iqd.active = True
        self.company.currency_id = iqd

        self.env["res.currency.rate"].search([
            ("company_id", "=", self.company.id),
            ("currency_id", "=", usd.id),
        ]).unlink()
        self.env["res.currency.rate"].create({
            "name": fields.Date.today(),
            "company_id": self.company.id,
            "currency_id": usd.id,
            "rate": 1.0 / 1320.0,
        })

        order = self._create_purchase(5700.0, 2.0, bonus=700.0, currency=usd)
        stock_move, bill = self._receive_and_bill(order, 6400.0)
        bill_line = bill.invoice_line_ids.filtered(lambda line: line.display_type == "product").ensure_one()

        self.assertEqual(bill_line.quantity, 5700.0)
        self.assertEqual(bill_line.price_subtotal, 11400.0)
        self.assertEqual(bill_line.debit, 15048000.0)
        self.assertEqual(bill_line.credit, 0.0)
        self.assertEqual(bill_line.amount_currency, 11400.0)
        self.assertEqual(bill_line.currency_id, usd)

        self._log_move_lines(bill)
        bill.action_post()
        payable = bill.line_ids.filtered(
            lambda line: line.account_id.account_type == "liability_payable"
        ).ensure_one()
        self.assertEqual(payable.debit, 0.0)
        self.assertEqual(payable.credit, 15048000.0)
        self.assertEqual(payable.amount_currency, -11400.0)
        self.assertEqual(payable.currency_id, usd)
        self.assertEqual(stock_move.value, 15048000.0)
        self._assert_move_balanced(bill)

    def test_complete_po_balances_after_foreign_currency_line_rounding(self):
        usd = self.env.ref("base.USD")
        iqd = self.env.ref("base.IQD")
        usd.active = True
        iqd.active = True
        self.company.currency_id = iqd
        self.company.account_discount_income_allocation_id = self.account_income
        iqd.decimal_places = 0
        self.assertEqual(iqd.decimal_places, 0)
        iqd._compute_decimal_places()
        self.assertEqual(iqd.decimal_places, 3)
        self.env["res.currency.rate"].search([
            ("company_id", "=", self.company.id),
            ("currency_id", "=", usd.id),
        ]).unlink()
        self.env["res.currency.rate"].create({
            "name": fields.Date.today(),
            "company_id": self.company.id,
            "currency_id": usd.id,
            "rate": 1.0 / 1320.0,
        })
        line_values = [
            (7300.0, 10.30, 30.0, 0.0, "21926677"),
            (6260.0, 2.00, 0.0, 0.0, "H00226534"),
            (5700.0, 2.00, 0.0, 700.0, "H00226536"),
            (6415.0, 2.00, 0.0, 0.0, "H00226535"),
            (9193.0, 11.20, 30.0, 0.0, "07526419"),
            (2241.0, 4.53, 30.0, 0.0, "07326417"),
            (2276.0, 9.33, 30.0, 0.0, "25626516"),
            (4566.0, 6.90, 30.0, 0.0, "24126517"),
            (1799.0, 4.81, 30.0, 0.0, "25526514"),
            (6733.0, 6.66, 30.0, 0.0, "10226585"),
        ]
        order = self.env["purchase.order"].create({
            "partner_id": self.vendor.id,
            "currency_id": usd.id,
            "order_line": [Command.create({
                "product_id": self.product_bonus.id,
                "product_qty": quantity,
                "product_uom_id": self.product_bonus.uom_id.id,
                "price_unit": price_unit,
                "discount": discount,
                "bonus_qty": bonus,
                "batch_ref": batch_ref,
                "tax_ids": [Command.clear()],
            }) for quantity, price_unit, discount, bonus, batch_ref in line_values],
        })
        order.button_confirm()
        for move in order.picking_ids.move_ids:
            move.quantity = move.product_uom_qty
        order.picking_ids.button_validate()

        self.assertEqual(order.amount_total, 242927.15)
        bill = self._create_bill(purchase_order=order, post=False)
        bill.invoice_date = fields.Date.today()
        self._log_move_lines(bill)
        self.assertEqual(bill.amount_total, 242927.15)
        bonus_line = bill.invoice_line_ids.filtered(
            lambda line: line.purchase_line_id.batch_ref == "H00226536"
        ).ensure_one()
        payable = bill.line_ids.filtered(
            lambda line: line.account_id.account_type == "liability_payable"
        ).ensure_one()
        self.assertEqual(bonus_line.quantity, 5700.0)
        self.assertEqual(bonus_line.price_subtotal, 11400.0)
        self.assertEqual(bonus_line.debit, 15048000.0)
        self.assertEqual(bonus_line.amount_currency, 11400.0)
        self.assertAlmostEqual(payable.credit, 320663832.72, places=3)
        self.assertEqual(payable.amount_currency, -242927.15)
        self.assertAlmostEqual(
            sum(bill.line_ids.mapped("debit")), 437301184.32, places=3
        )
        self.assertAlmostEqual(
            sum(bill.line_ids.mapped("credit")), 437301184.32, places=3
        )
        self._assert_move_balanced(bill)
        bill.action_post()
        self._assert_move_balanced(bill)

    def test_price_change_updates_bonus_cost_without_stale_value(self):
        order = self._create_purchase(5700.0, 1.78, bonus=700.0)
        line = order.order_line.ensure_one()
        stock_move = order.picking_ids.move_ids.ensure_one()

        old_subtotal = line.price_subtotal
        self.assertEqual(old_subtotal, 10146.0)
        line.price_unit = 2.0

        self.assertEqual(line.price_subtotal, 11400.0)
        self.assertEqual(line.price_subtotal - old_subtotal, 1254.0)
        self.assertAlmostEqual(stock_move.price_unit, 1.78125)

        stock_move, bill = self._receive_and_bill(order, 6400.0)
        bill_line = bill.invoice_line_ids.filtered(
            lambda move_line: move_line.display_type == "product"
        ).ensure_one()
        self.assertEqual(bill_line.quantity, 5700.0)
        self.assertEqual(bill_line.price_subtotal, 11400.0)

        bill.action_post()
        self.assertEqual(stock_move.value, 11400.0)
        self._assert_move_balanced(bill)

    def test_discount_and_bonus_are_both_applied_to_paid_quantity(self):
        order = self._create_purchase(7300.0, 10.30, bonus=700.0, discount=30.0)
        stock_move, bill = self._receive_and_bill(order, 8000.0)
        bill_line = bill.invoice_line_ids.filtered(lambda line: line.display_type == "product").ensure_one()

        self.assertEqual(order.amount_untaxed, 52633.0)
        self.assertEqual(order.order_line.effective_price_unit, 6.58)
        self.assertEqual(bill_line.quantity, 7300.0)
        self.assertEqual(bill_line.price_subtotal, 52633.0)

        bill.action_post()
        self.assertEqual(stock_move.value, 52633.0)
        self._assert_move_balanced(bill)

    def test_bonus_stock_valuation_entry_balances(self):
        self.supplier_location.valuation_account_id = self.account_expense
        order = self._create_purchase(5700.0, 2.0, bonus=700.0)

        stock_move = self._receive(order, quantity=6400.0).ensure_one()
        valuation_move = stock_move.account_move_id.ensure_one()

        self._log_move_lines(valuation_move)
        self.assertEqual(stock_move.value, 11400.0)
        self.assertEqual(sum(valuation_move.line_ids.mapped("debit")), 11400.0)
        self.assertEqual(sum(valuation_move.line_ids.mapped("credit")), 11400.0)
        self._assert_move_balanced(valuation_move)

    def test_reconfirm_received_bonus_order_does_not_duplicate_receipt(self):
        order = self._create_purchase(5700.0, 2.0, bonus=700.0)
        self._receive(order, quantity=6400.0)

        order.button_cancel()
        order.button_draft()
        order.order_line.product_qty = 5200.0
        order.order_line.product_qty = 5700.0
        order.button_confirm()

        self.assertEqual(len(order.picking_ids), 1)
        self.assertEqual(order.order_line.qty_received, 6400.0)
        self.assertEqual(order.order_line.qty_to_invoice, 5700.0)

    def test_bill_before_receipt_values_the_bonus_units_at_zero_extra_cost(self):
        self.product_bonus.purchase_method = "purchase"
        order = self._create_purchase(5700.0, 2.0, bonus=700.0)
        bill = self._create_bill(purchase_order=order, post=False)
        bill.invoice_date = fields.Date.today()

        bill_line = bill.invoice_line_ids.filtered(
            lambda line: line.display_type == "product"
        ).ensure_one()
        self.assertEqual(bill_line.quantity, 5700.0)
        self.assertEqual(bill_line.price_subtotal, 11400.0)
        bill.action_post()

        stock_move = self._receive(order, quantity=6400.0).ensure_one()

        self.assertEqual(stock_move.quantity, 6400.0)
        self.assertEqual(stock_move.value, 11400.0)
        self._assert_move_balanced(bill)

    def test_standard_discount_line_without_bonus(self):
        order = self._create_purchase(7300.0, 10.30, discount=30.0)
        stock_move, bill = self._receive_and_bill(order, 7300.0)
        bill_line = bill.invoice_line_ids.filtered(
            lambda line: line.display_type == "product"
        ).ensure_one()

        self.assertEqual(order.amount_untaxed, 52633.0)
        self.assertEqual(bill_line.quantity, 7300.0)
        self.assertEqual(bill_line.price_subtotal, 52633.0)

        bill.action_post()
        self.assertEqual(stock_move.value, 52633.0)
        self._assert_move_balanced(bill)
