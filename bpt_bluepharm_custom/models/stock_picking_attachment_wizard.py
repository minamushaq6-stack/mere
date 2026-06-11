from odoo import models, fields

class StockPickingAttachmentWizard(models.TransientModel):
    _name = 'stock.picking.attachment.wizard'
    _description = 'Upload Attachment and Validate Wizard'

    picking_id = fields.Many2one('stock.picking', required=True)
    attachment_name = fields.Char(string='File Name')
    attachment_data = fields.Binary(string='Attachment', required=True)

    def action_confirm(self):
        self.ensure_one()
        
        # 1. Create the ir.attachment record
        attachment = self.env['ir.attachment'].create({
            'name': self.attachment_name,
            'type': 'binary',
            'datas': self.attachment_data,
            'res_model': 'stock.picking',
            'res_id': self.picking_id.id,
        })

        # 2. Post the attachment to the stock.picking's chatter
        self.picking_id.message_post(
            body="Attachment uploaded during validation.",
            attachment_ids=[attachment.id]
        )

        # 3. Call the standard validate method. 
        # We return this because button_validate() might return an action 
        # (like opening the backorder or immediate transfer wizard).
        return self.picking_id.button_validate()