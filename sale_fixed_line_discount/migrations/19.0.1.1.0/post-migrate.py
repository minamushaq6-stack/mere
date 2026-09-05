# -*- coding: utf-8 -*-

from odoo import api, SUPERUSER_ID


def migrate(cr, version):
    """Reapply existing fixed discounts after increasing percentage precision."""
    env = api.Environment(cr, SUPERUSER_ID, {})
    lines = env["sale.order.line"].search([
        ("fixed_discount_enabled", "=", True),
    ])
    lines._apply_fixed_discount_amount()
    lines._compute_fixed_discount_applied_amount()
