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

    @api.onchange("warehouse_id")
    def _onchange_warehouse_id_reset_invalid_lots(self):
        """Reset sale-line lots that are unavailable in the new warehouse."""
        for order in self:
            order.order_line._reset_invalid_selected_lot()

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

from odoo import api, fields, models, _
from odoo.exceptions import UserError
from odoo.tools.float_utils import float_compare


def _get_selected_lot_standard_price(product, lot, company):
    # A selected lot cost of 0.0 is intentional and must not fall back to product cost.
    return lot.with_company(company).standard_price


class SaleOrderLine(models.Model):
    _inherit = "sale.order.line"

    available_lot_ids = fields.Many2many(
        comodel_name="stock.lot",
        compute="_compute_available_lot_ids",
        string="Available Lots",
    )

    selected_lot_id = fields.Many2one(
        comodel_name="stock.lot",
        string="Lot / Serial",
        copy=False,
        check_company=True,
        help="Lot/Serial selected from the Sale Order. It will be applied to the Delivery Order.",
    )

    selected_lot_expiration_date = fields.Datetime(
        string="Expiration Date",
        related="selected_lot_id.expiration_date",
        readonly=True,
        store=False,
    )

    selected_lot_available_qty = fields.Float(
        string="Lot Available Qty",
        compute="_compute_selected_lot_available_qty",
        readonly=True,
    )
    selected_lot_cost = fields.Float(
        string="Lot Cost",
        compute="_compute_selected_lot_cost",
        readonly=True,
        store=True,
        min_display_digits="Product Price",
        groups="base.group_user",
    )

    @api.depends("product_id", "product_uom_id", "company_id", "currency_id", "selected_lot_id", "selected_lot_id.standard_price")
    def _compute_purchase_price(self):
        super()._compute_purchase_price()
        for line in self.filtered("selected_lot_id"):
            line.purchase_price = line._get_selected_lot_sale_cost()

    @api.depends("product_id", "product_uom_id", "company_id", "currency_id", "selected_lot_id", "selected_lot_id.standard_price")
    def _compute_selected_lot_cost(self):
        for line in self:
            line.selected_lot_cost = line._get_selected_lot_sale_cost() if line.selected_lot_id else 0.0

    def _get_selected_lot_sale_cost(self):
        self.ensure_one()
        if not self.product_id or not self.selected_lot_id:
            return 0.0

        line = self.with_company(self.company_id)
        cost = line._get_selected_lot_unit_cost()

        if line.product_id.uom_id and line.product_uom_id:
            cost = line.product_id.uom_id._compute_price(cost, line.product_uom_id)

        return line._convert_to_sol_currency(cost, line.product_id.cost_currency_id)

    def _get_selected_lot_unit_cost(self):
        self.ensure_one()
        if not self.product_id or not self.selected_lot_id:
            return 0.0

        return _get_selected_lot_standard_price(self.product_id, self.selected_lot_id, self.company_id)

    def _get_weighted_selected_lot_unit_cost(self):
        total_qty = 0.0
        total_value = 0.0

        for line in self.filtered("selected_lot_id"):
            line = line.with_company(line.company_id)
            qty = line.qty_delivered or line.qty_invoiced or line.product_uom_qty or 1.0
            qty = line.product_uom_id._compute_quantity(qty, line.product_id.uom_id)
            total_qty += qty
            total_value += line._get_selected_lot_unit_cost() * qty

        return total_value / total_qty if total_qty else 0.0

    def _apply_selected_lot_cost_values(self):
        for line in self.filtered("selected_lot_id"):
            lot_cost = line._get_selected_lot_sale_cost()
            line.purchase_price = lot_cost
            line.selected_lot_cost = lot_cost

        return True

    def _prepare_procurement_values(self, *args, **kwargs):
        values = super()._prepare_procurement_values(*args, **kwargs)
        if self.selected_lot_id:
            values["sale_selected_lot_id"] = self.selected_lot_id.id

        return values

    @api.depends(
        "product_id",
        "order_id.warehouse_id",
        "company_id",
    )
    def _compute_available_lot_ids(self):
        Quant = self.env["stock.quant"].sudo()

        for line in self:
            line.available_lot_ids = False

            product = line.product_id
            warehouse = line.order_id.warehouse_id

            if not product or not warehouse:
                continue

            if product.tracking == "none":
                continue

            stock_location = warehouse.lot_stock_id
            if not stock_location:
                continue

            domain = [
                ("product_id", "=", product.id),
                ("location_id", "child_of", stock_location.id),
                ("lot_id", "!=", False),
            ]

            if line.company_id:
                domain += [
                    "|",
                    ("company_id", "=", False),
                    ("company_id", "=", line.company_id.id),
                ]

            quants = Quant.search(domain)

            available_lot_ids = []
            rounding = product.uom_id.rounding

            for quant in quants:
                available_qty = quant.quantity - quant.reserved_quantity
                if float_compare(available_qty, 0.0, precision_rounding=rounding) > 0:
                    available_lot_ids.append(quant.lot_id.id)

            line.available_lot_ids = [(6, 0, list(set(available_lot_ids)))]

    @api.depends(
        "selected_lot_id",
        "product_id",
        "product_uom_id",
        "order_id.warehouse_id",
    )
    def _compute_selected_lot_available_qty(self):
        Quant = self.env["stock.quant"].sudo()

        for line in self:
            line.selected_lot_available_qty = 0.0

            if not line.selected_lot_id or not line.product_id or not line.order_id.warehouse_id:
                continue

            stock_location = line.order_id.warehouse_id.lot_stock_id

            available_qty = Quant._get_available_quantity(
                line.product_id,
                stock_location,
                lot_id=line.selected_lot_id,
                strict=False,
            )

            if line.product_uom_id and line.product_uom_id != line.product_id.uom_id:
                available_qty = line.product_id.uom_id._compute_quantity(
                    available_qty,
                    line.product_uom_id,
                )

            line.selected_lot_available_qty = available_qty

    def _reset_invalid_selected_lot(self):
        """Clear a selected lot when it is invalid for the line context."""
        for line in self:
            if not line.selected_lot_id:
                continue

            if line.selected_lot_id.product_id != line.product_id:
                line.selected_lot_id = False
                continue

            if line.selected_lot_id not in line.available_lot_ids:
                line.selected_lot_id = False

    @api.onchange("product_id")
    def _onchange_product_or_warehouse_reset_lot(self):
        self._reset_invalid_selected_lot()

    @api.onchange("selected_lot_id", "product_uom_id")
    def _onchange_selected_lot_id_update_cost(self):
        for line in self.filtered("selected_lot_id"):
            line.purchase_price = line._get_selected_lot_sale_cost()

    def _validate_selected_lot_before_confirm(self):
        Quant = self.env["stock.quant"].sudo()
        errors = []

        for line in self:
            if line.display_type:
                continue

            if not line.selected_lot_id:
                continue

            product = line.product_id
            lot = line.selected_lot_id
            warehouse = line.order_id.warehouse_id

            if not product:
                continue

            if product.tracking == "none":
                errors.append(
                    _("%s: product is not tracked by lot/serial.")
                    % (product.display_name,)
                )
                continue

            if lot.product_id != product:
                errors.append(
                    _("%s: selected lot does not belong to this product.")
                    % (product.display_name,)
                )
                continue

            if product.tracking == "serial":
                qty_in_product_uom = line.product_uom_id._compute_quantity(
                    line.product_uom_qty,
                    product.uom_id,
                )
                if float_compare(
                    qty_in_product_uom,
                    1.0,
                    precision_rounding=product.uom_id.rounding,
                ) > 0:
                    errors.append(
                        _("%s: serial-tracked products can only use quantity 1 per selected serial number.")
                        % (product.display_name,)
                    )
                    continue

            if not warehouse:
                errors.append(
                    _("%s: no warehouse found on the sale order.")
                    % (product.display_name,)
                )
                continue

            stock_location = warehouse.lot_stock_id

            required_qty = line.product_uom_id._compute_quantity(
                line.product_uom_qty,
                product.uom_id,
            )

            available_qty = Quant._get_available_quantity(
                product,
                stock_location,
                lot_id=lot,
                strict=False,
            )

            if float_compare(
                available_qty,
                required_qty,
                precision_rounding=product.uom_id.rounding,
            ) < 0:
                errors.append(
                    _(
                        "%(product)s / Lot %(lot)s: required %(required).2f %(uom)s, available %(available).2f %(uom)s."
                    )
                    % {
                        "product": product.display_name,
                        "lot": lot.name,
                        "required": required_qty,
                        "available": available_qty,
                        "uom": product.uom_id.name,
                    }
                )

        if errors:
            raise UserError(
                _("You cannot confirm this Sale Order because of selected lot issues:\n\n- ")
                + "\n- ".join(errors)
            )
    def _get_related_stock_moves_for_selected_lot(self):
        self.ensure_one()

        moves = self.env["stock.move"]

        # Some Odoo versions have sale.order.line.move_ids
        if "move_ids" in self._fields:
            moves |= self.move_ids

        # Fallback: find moves from the sale order pickings by product
        if not moves and self.order_id:
            candidate_moves = self.order_id.picking_ids.move_ids.filtered(
                lambda move: move.product_id == self.product_id
                and move.state not in ("done", "cancel")
            )

            # Prefer moves without an already selected lot
            moves = candidate_moves.filtered(lambda move: not move.sale_selected_lot_id)

            if not moves:
                moves = candidate_moves

        return moves


    def _apply_selected_lot_to_related_moves(self):
        for line in self:
            if not line.selected_lot_id:
                continue

            moves = line._get_related_stock_moves_for_selected_lot()

            for move in moves:
                if move.product_id != line.product_id:
                    continue

                move.sale_selected_lot_id = line.selected_lot_id.id

            moves._apply_sale_selected_lot_to_move_lines()

        return True


    def write(self, vals):
        res = super().write(vals)

        fields_affecting_lot = {
            "selected_lot_id",
            "product_id",
            "product_uom_qty",
            "product_uom_id",
        }

        if fields_affecting_lot.intersection(vals.keys()):
            confirmed_lines = self.filtered(
                lambda line: line.order_id.state in ("sale", "done")
            )
            if confirmed_lines:
                confirmed_lines._validate_selected_lot_before_confirm()
                confirmed_lines._apply_selected_lot_cost_values()
                confirmed_lines._apply_selected_lot_to_related_moves()

        return res


class SaleOrder(models.Model):
    _inherit = "sale.order"

    def action_confirm(self):
        lot_lines = self.mapped("order_line").filtered("selected_lot_id")
        self.mapped("order_line")._validate_selected_lot_before_confirm()
        lot_lines._apply_selected_lot_cost_values()

        res = super().action_confirm()

        lot_lines._apply_selected_lot_to_related_moves()
        lot_lines._apply_selected_lot_cost_values()

        return res


class StockRule(models.Model):
    _inherit = "stock.rule"

    def _get_stock_move_values(self, *args, **kwargs):
        vals = super()._get_stock_move_values(*args, **kwargs)
        values = kwargs.get("values")
        if values is None and args and isinstance(args[-1], dict):
            values = args[-1]

        selected_lot_id = values.get("sale_selected_lot_id") if values else False
        if selected_lot_id and "sale_selected_lot_id" in self.env["stock.move"]._fields:
            vals["sale_selected_lot_id"] = selected_lot_id

        return vals
