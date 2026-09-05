import math

from odoo import SUPERUSER_ID, api


def migrate(cr, version):
    """Repair stale precision only on currencies used as company currencies."""
    env = api.Environment(cr, SUPERUSER_ID, {})
    company_currencies = env["res.company"].search([]).mapped("currency_id")
    stale_currencies = company_currencies.filtered(
        lambda currency: currency.decimal_places
        != (
            int(math.ceil(math.log10(1 / currency.rounding)))
            if 0 < currency.rounding < 1
            else 0
        )
    )
    stale_currencies._compute_decimal_places()
