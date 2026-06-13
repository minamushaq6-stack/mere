from odoo import models

class StockPicking(models.Model):
    _inherit = 'stock.picking'

    def action_open_attachment_validate_wizard(self):
        self.ensure_one()
        return {
            'name': 'Upload Attachment & Validate',
            'type': 'ir.actions.act_window',
            'res_model': 'stock.picking.attachment.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {'default_picking_id': self.id},
        }