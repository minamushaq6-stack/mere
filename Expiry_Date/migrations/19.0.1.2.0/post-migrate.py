# -*- coding: utf-8 -*-

from odoo import api, SUPERUSER_ID


def migrate(cr, version):
    """Refresh stored billing quantities for existing bonus purchase lines."""
    env = api.Environment(cr, SUPERUSER_ID, {})
    lines = env["purchase.order.line"].search([
        ("bonus_qty", "!=", 0.0),
        ("order_id.state", "in", ("purchase", "done")),
    ])
    lines._compute_qty_invoiced()
