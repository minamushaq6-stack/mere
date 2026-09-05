# -*- coding: utf-8 -*-

from odoo.tests.common import TransactionCase


class TestSaleFixedLineDiscount(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.partner = cls.env["res.partner"].create({"name": "Fixed Discount Customer"})
        cls.product = cls.env["product.product"].create({
            "name": "Fixed Discount Product",
            "list_price": 1.0,
        })

    def _create_line(self, price_unit, quantity, fixed_amount):
        order = self.env["sale.order"].create({
            "partner_id": self.partner.id,
        })
        return self.env["sale.order.line"].create({
            "order_id": order.id,
            "product_id": self.product.id,
            "product_uom_id": self.product.uom_id.id,
            "name": self.product.name,
            "price_unit": price_unit,
            "product_uom_qty": quantity,
            "fixed_discount_enabled": True,
            "fixed_discount_amount": fixed_amount,
        })

    def test_fixed_per_unit_amount_is_applied_to_each_quantity(self):
        samples = (
            (16_813.0, 100.0, 1_000.0),
            (11_015.0, 100.0, 2_015.0),
            (2_269.0, 100.0, 269.0),
        )
        for price_unit, quantity, fixed_amount in samples:
            with self.subTest(fixed_amount=fixed_amount):
                line = self._create_line(price_unit, quantity, fixed_amount)
                expected_discount = fixed_amount * quantity
                expected_subtotal = (price_unit * quantity) - expected_discount

                self.assertEqual(line.fixed_discount_applied_amount, expected_discount)
                self.assertEqual(line.price_subtotal, expected_subtotal)

    def test_quantity_change_keeps_discount_per_unit(self):
        line = self._create_line(100.0, 2.0, 10.0)

        self.assertEqual(line.fixed_discount_applied_amount, 20.0)
        self.assertEqual(line.price_subtotal, 180.0)

        line.product_uom_qty = 5.0

        self.assertEqual(line.fixed_discount_amount, 10.0)
        self.assertEqual(line.fixed_discount_applied_amount, 50.0)
        self.assertEqual(line.price_subtotal, 450.0)


    def test_invoice_discount_keeps_high_precision(self):
        self.assertEqual(
            self.env["sale.order.line"]._fields["discount"].get_digits(self.env),
            (16, 12),
        )
        self.assertEqual(
            self.env["account.move.line"]._fields["discount"].get_digits(self.env),
            (16, 12),
        )
