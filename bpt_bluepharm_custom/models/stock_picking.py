from markupsafe import Markup, escape

from odoo import api, fields, models


class StockPicking(models.Model):
    _inherit = 'stock.picking'

    purchase_note = fields.Html(
        string="PO Notes",
        compute="_compute_purchase_note",
        readonly=True,
    )
    sale_note = fields.Html(
        string="Sale Notes",
        compute="_compute_sale_note",
        readonly=True,
    )

    @api.depends(
        "purchase_id.note",
        "purchase_id.order_line.display_type",
        "purchase_id.order_line.name",
    )
    def _compute_purchase_note(self):
        line_separator = Markup("<br/>")
        note_separator = Markup("<br/><br/>")
        for picking in self:
            line_notes = []
            for line in picking.purchase_id.order_line:
                if line.display_type == "line_note" and line.name:
                    formatted_note = line_separator.join(
                        escape(part) for part in line.name.splitlines()
                    )
                    line_notes.append(Markup("<em>") + formatted_note + Markup("</em>"))

            if line_notes:
                picking.purchase_note = note_separator.join(line_notes)
            else:
                picking.purchase_note = picking.purchase_id.note or False

    @api.depends(
        "sale_id.note",
        "sale_id.order_line.display_type",
        "sale_id.order_line.name",
        "move_ids.location_dest_id.usage",
        "location_dest_id.usage",
        "picking_type_code",
    )
    def _compute_sale_note(self):
        line_separator = Markup("<br/>")
        note_separator = Markup("<br/><br/>")
        for picking in self:
            if not picking._is_last_out_sale_picking():
                picking.sale_note = False
                continue

            line_notes = []
            for line in picking.sale_id.order_line:
                if line.display_type == "line_note" and line.name:
                    formatted_note = line_separator.join(
                        escape(part) for part in line.name.splitlines()
                    )
                    line_notes.append(Markup("<em>") + formatted_note + Markup("</em>"))

            if line_notes:
                picking.sale_note = note_separator.join(line_notes)
            else:
                picking.sale_note = picking.sale_id.note or False

    def _is_last_out_sale_picking(self):
        self.ensure_one()
        if self.picking_type_code != "outgoing" or not self.sale_id:
            return False

        if self.move_ids.filtered(lambda move: move.location_dest_id.usage == "customer"):
            return True

        return self.location_dest_id.usage == "customer"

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
