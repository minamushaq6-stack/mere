# -*- coding: utf-8 -*-

from odoo import api, SUPERUSER_ID


def migrate(cr, version):
    """Apply the new per-unit discount semantics to existing fixed lines."""
    env = api.Environment(cr, SUPERUSER_ID, {})
    lines = env["sale.order.line"].search([
        ("fixed_discount_enabled", "=", True),
    ])
    lines._apply_fixed_discount_amount()
    lines._compute_fixed_discount_applied_amount()
