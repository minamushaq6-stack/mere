from odoo import models, fields, api, _

class SaleOrder(models.Model):
    _inherit = 'sale.order'

    # Add the new states to the existing selection
    state = fields.Selection(
        selection_add=[
            ('refund', 'طلب ارجاع مبيعات'),
            ('refund_confirmed', 'امر ارجاع مبيعات مأكد')
        ],
        ondelete={'refund': 'set default', 'refund_confirmed': 'set default'}
    )

    def action_confirm_refund(self):
            # 1. Clean the context to prevent 'default_state' from bleeding into other models
            self = self.with_context(default_state=False)

            for order in self:
                if order.state != 'refund':
                    continue

                # 2. Create Stock Receipt (Incoming)
                picking_type = self.env['stock.picking.type'].search([
                    ('code', '=', 'incoming'),
                    ('company_id', '=', order.company_id.id)
                ], limit=1)

                if picking_type:
                    picking_vals = {
                        'partner_id': order.partner_shipping_id.id or order.partner_id.id,
                        'picking_type_id': picking_type.id,
                        'location_id': self.env.ref('stock.stock_location_customers').id,
                        'location_dest_id': picking_type.default_location_dest_id.id,
                        'origin': order.name,
                        'company_id': order.company_id.id,
                    }
                    picking = self.env['stock.picking'].create(picking_vals)

                    # Create ONLY the stock moves
                    for line in order.order_line.filtered(lambda l: l.product_id.is_storable or l.product_id.type == 'consu'):
                        self.env['stock.move'].create({
                            'product_id': line.product_id.id,
                            'product_uom_qty': line.product_uom_qty,
                            'product_uom': line.product_uom_id.id, 
                            'picking_id': picking.id,
                            'location_id': picking.location_id.id,
                            'location_dest_id': picking.location_dest_id.id,
                            'sale_line_id': line.id,
                            'company_id': order.company_id.id,
                        })
                    
                    # Confirm the picking to set the moves to 'confirmed'
                    picking.action_confirm()

                    # Explicitly create the move lines to populate "Detailed Operations"
                    # This bypasses Odoo's (non-existent for incoming) reservation logic.
                    for move in picking.move_ids:
                        self.env['stock.move.line'].create({
                            'move_id': move.id,
                            'picking_id': picking.id,
                            'product_id': move.product_id.id,
                            'product_uom_id': move.product_uom.id,
                            'location_id': move.location_id.id,
                            'location_dest_id': move.location_dest_id.id,
                            'company_id': move.company_id.id,
                        })
                    
                    picking.action_assign()

                    # for some stupid fucking reason, We can't validate the order unless we write the quantities AFTER
                    # The fucking move lines have been created.
                    for move in picking.move_ids:
                        for line in move.move_line_ids:
                            line.write({'quantity': move.product_uom_qty})

                # 3. Create Customer Credit Note
                invoice_vals = {
                    'move_type': 'out_refund',
                    'partner_id': order.partner_invoice_id.id or order.partner_id.id,
                    'currency_id': order.currency_id.id,
                    'invoice_origin': order.name,
                    'company_id': order.company_id.id,
                    'state': 'draft',

                    'invoice_line_ids': [(0, 0, {
                        'product_id': line.product_id.id,
                        'quantity': line.product_uom_qty,
                        'price_unit': line.price_unit,
                        'sale_line_ids': [(4, line.id)], 
                    }) for line in order.order_line],
                }
                
                self.env['account.move'].create(invoice_vals)

                # 4. Update Order State
                order.write({'state': 'refund_confirmed', 'invoice_status': 'invoiced'})