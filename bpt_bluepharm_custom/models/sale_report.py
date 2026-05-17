from odoo import models, fields

class SaleReport(models.Model):
    _inherit = 'sale.report'

    commercial_broker = fields.Many2one('hr.employee', string="المندوب التجاري", readonly=True)
    science_broker = fields.Many2one('hr.employee', string="المندوب العلمي", readonly=True)
    
    bpt_warehouse_id = fields.Many2one('stock.warehouse', string="المخزن", readonly=True)

    def _select_additional_fields(self):
        """Inject fields into the SELECT clause of the SQL query."""
        res = super()._select_additional_fields()
        res['commercial_broker'] = "s.commercial_broker"
        res['science_broker'] = "s.science_broker"
        res['bpt_warehouse_id'] = "s.warehouse_id"
        return res

    def _group_by_additional_fields(self):
        """Inject fields into the GROUP BY clause of the SQL query."""
        res = super()._group_by_additional_fields()
        res['commercial_broker'] = "s.commercial_broker"
        res['science_broker'] = "s.science_broker"
        res['bpt_warehouse_id'] = "s.warehouse_id"
        return res