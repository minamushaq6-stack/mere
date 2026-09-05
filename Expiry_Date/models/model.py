from odoo import api, fields, models


def _get_lot_standard_price(product, lot, company):
    # A selected lot cost of 0.0 is intentional and must not fall back to product cost.
    return lot.with_company(company).standard_price



class PurchaseOrderLine(models.Model):
    _inherit = 'purchase.order.line'

    expiry_date = fields.Date(
        string="Expiry Date",
        help="Expected expiry date of the goods on this purchase order line."
    )
    batch_ref = fields.Char(string="رقم الدفعة")
    bonus_qty = fields.Float(string="Bonus Qty", default=0.0)
    effective_qty = fields.Float(compute="_compute_effective_cost", store=True)
    effective_price_unit = fields.Float(compute="_compute_effective_cost", store=True, digits="Product Price")

    
    @api.depends("product_qty", "price_unit", "discount", "bonus_qty")
    def _compute_effective_cost(self):
        for line in self:
            paid_qty = line.product_qty or 0.0
            bonus = line.bonus_qty or 0.0
            total_qty = paid_qty + bonus
            line.effective_qty = total_qty
            line.effective_price_unit = (paid_qty * line.price_unit_discounted / total_qty) if total_qty else 0.0

    @api.depends(
        "invoice_lines.move_id.state",
        "invoice_lines.quantity",
        "qty_received",
        "product_uom_qty",
        "order_id.state",
        "bonus_qty",
        "product_id.purchase_method",
    )
    def _compute_qty_invoiced(self):
        """Exclude free received units from received-quantity billing."""
        super()._compute_qty_invoiced()
        for line in self:
            if (
                not line.bonus_qty
                or line.order_id.state != "purchase"
                or line.product_id.purchase_method != "receive"
            ):
                continue
            paid_qty = line.product_qty or 0.0
            total_qty = paid_qty + line.bonus_qty
            if not total_qty:
                continue
            paid_received_qty = line.qty_received * paid_qty / total_qty
            if line.product_uom_id.compare(paid_received_qty, paid_qty) > 0:
                paid_received_qty = paid_qty
            line.qty_to_invoice = paid_received_qty - line.qty_invoiced

    def _prepare_account_move_line(self, move=False):
        self.ensure_one()
        if self.bonus_qty:
            # purchase_stock adds an explicit company-currency balance. Refresh
            # the paid quantity before it derives quantity and balance together.
            self._compute_qty_invoiced()
        return super()._prepare_account_move_line(move=move)

    def _prepare_stock_moves(self, picking):
        moves_vals = super()._prepare_stock_moves(picking)
        for line in self:
            if not line.bonus_qty:
                continue

            paid_qty = line.product_qty or 0.0
            bonus = line.bonus_qty or 0.0
            total_qty = paid_qty + bonus
            if not total_qty:
                continue

            # update only moves belonging to this PO line
            for vals in moves_vals:
                if vals.get("purchase_line_id") == line.id:
                    vals["product_uom_qty"] = total_qty
        return moves_vals

    def _get_stock_move_price_unit(self):
        """This is what FIFO valuation uses for incoming layers."""
        self.ensure_one()
        price = super()._get_stock_move_price_unit()

        paid_qty = self.product_qty or 0.0
        bonus = self.bonus_qty or 0.0
        total_qty = paid_qty + bonus

        # If there is bonus, spread paid value over total received qty
        if total_qty and bonus:
            return price * (paid_qty / total_qty)

        return price

class StockMove(models.Model):
    _inherit = "stock.move"

    def _get_quantity_from_bill(self, aml, quantity):
        """Let a paid bill quantity cover its associated free receipt units."""
        billed_qty = super()._get_quantity_from_bill(aml, quantity)
        purchase_line = self.purchase_line_id
        paid_qty = purchase_line.product_qty or 0.0
        bonus_qty = purchase_line.bonus_qty or 0.0
        if not paid_qty or not bonus_qty:
            return billed_qty
        total_qty = paid_qty + bonus_qty
        return billed_qty * total_qty / paid_qty

    sale_selected_lot_id = fields.Many2one(
        comodel_name="stock.lot",
        string="Selected Sale Lot",
        copy=False,
        check_company=True,
        help="Lot/Serial selected from the Sale Order line.",
    )

    def _apply_sale_selected_lot_to_move_lines(self):
        for move in self:
            lot = move.sale_selected_lot_id

            if not lot:
                continue

            if move.state in ("done", "cancel"):
                continue

            if move.product_id.tracking == "none":
                continue

            if lot.product_id != move.product_id:
                continue

            move_lines = move.move_line_ids.filtered(
                lambda ml: ml.product_id == move.product_id
                and ml.state not in ("done", "cancel")
            )

            if move_lines:
                move_lines.write({
                    "lot_id": lot.id,
                })

        return True

    def _prepare_move_line_vals(self, *args, **kwargs):
        vals = super()._prepare_move_line_vals(*args, **kwargs)

        if (
            self.sale_selected_lot_id
            and self.product_id.tracking != "none"
            and self.sale_selected_lot_id.product_id == self.product_id
        ):
            vals["lot_id"] = self.sale_selected_lot_id.id
        return vals

    def _set_value(self, correction_quantity=None):
        res = super()._set_value(correction_quantity=correction_quantity)
        if correction_quantity:
            return res

        for move in self.filtered(lambda m: m.sale_selected_lot_id and m._is_out()):
            if move.sale_selected_lot_id.product_id != move.product_id:
                continue

            valued_qty = move._get_valued_qty(move.sale_selected_lot_id) or move._get_valued_qty()
            move.value = move._get_sale_selected_lot_unit_cost() * valued_qty

        return res

    def _get_sale_selected_lot_unit_cost(self):
        self.ensure_one()
        return _get_lot_standard_price(self.product_id, self.sale_selected_lot_id, self.company_id)

    def _get_cogs_price_unit(self, quantity=0):
        lot_price_unit = self._get_sale_selected_lot_cogs_price_unit(quantity=quantity)
        if lot_price_unit is not None:
            return lot_price_unit
        return super()._get_cogs_price_unit(quantity=quantity)

    def _get_sale_selected_lot_cogs_price_unit(self, quantity=0):
        lot_moves = self.filtered("sale_selected_lot_id")
        if not lot_moves:
            return None

        total_qty = 0.0
        total_value = 0.0

        for move in lot_moves:
            if move.sale_selected_lot_id.product_id != move.product_id:
                continue

            qty = move._get_valued_qty(move.sale_selected_lot_id) or move._get_valued_qty()
            signed_qty = qty * (-1 if move.is_in else 1)
            total_qty += signed_qty
            total_value += move._get_sale_selected_lot_unit_cost() * signed_qty

        non_lot_moves = self - lot_moves
        if non_lot_moves:
            non_lot_qty = sum(move._get_valued_qty() * (-1 if move.is_in else 1) for move in non_lot_moves)
            if non_lot_qty:
                total_qty += non_lot_qty
                total_value += super(StockMove, non_lot_moves)._get_cogs_price_unit(quantity=quantity) * non_lot_qty

        return total_value / total_qty if total_qty else None

class StockMoveLine(models.Model):
    _inherit = 'stock.move.line'

    purchase_expiry_date = fields.Date(
        string="Expected Expiry Date (PO)",
        compute="_compute_purchase_info",
        store=True,
        help="Expected expiry date coming from the related purchase order line.",
    )
    purchase_batch_ref = fields.Char(
        string="رقم الدفعة (PO)",
        compute="_compute_purchase_info",
        store=True,
    )

    @api.depends(
        'move_id',
        'move_id.purchase_line_id',
    )
    def _compute_purchase_info(self):
        """Pull expiry_date and batch_ref from the related purchase line, and
        prefill standard lot_name / expiration_date used in Inventory."""
        for line in self:
            expiry = False
            batch = False

            pol = False
            move = line.move_id

            # Try purchase_line_id first
            if move and 'purchase_line_id' in move._fields and move.purchase_line_id:
                pol = move.purchase_line_id
            # Fallback to purchase_line_ids if that exists
            elif move and 'purchase_line_ids' in move._fields and move.purchase_line_ids:
                pol = move.purchase_line_ids[:1]

            if pol:
                # These will be read *if they exist* on purchase.order.line
                expiry = getattr(pol, 'expiry_date', False)
                batch = getattr(pol, 'batch_ref', False)

            # store debug copies
            line.purchase_expiry_date = expiry
            line.purchase_batch_ref = batch

            # Push PO values into the standard inventory fields
            if expiry:
                line.expiration_date = fields.Datetime.to_datetime(expiry)
            else:
                line.expiration_date = False

            if batch:
                line.lot_name = batch




class AccountMove(models.Model):
    _inherit = "account.move"

    def _get_billed_lot_values(self):
        """Lots/serials for vendor bills, based on done incoming stock move lines tied to PO lines."""
        self.ensure_one()

        lines = self.invoice_line_ids.filtered(lambda l: l.product_id and l.purchase_line_id)
        purchase_lines = lines.mapped("purchase_line_id")
        if not purchase_lines:
            return []

        smls = self.env["stock.move.line"].sudo().search([
            ("move_id.purchase_line_id", "in", purchase_lines.ids),
            ("state", "=", "done"),
            ("lot_id", "!=", False),
        ])

        # group by product+lot+uom
        grouped = {}
        for ml in smls:
            key = (ml.product_id.id, ml.lot_id.id, ml.product_uom_id.id)
            grouped.setdefault(key, {"product": ml.product_id, "lot": ml.lot_id, "uom": ml.product_uom_id, "qty": 0.0})
            grouped[key]["qty"] += ml.qty_done

        result = []
        for g in grouped.values():
            result.append({
                "product_name": g["product"].display_name,
                "quantity": g["qty"],
                "uom_name": g["uom"].display_name,
                "lot_name": g["lot"].name,
                "expiration_date": g["lot"].expiration_date,
            })
        return result
    

from odoo import fields, models

class SaleReport(models.Model):
    _inherit = "sale.report"

    partner_city = fields.Char(string="Customer City", readonly=True)

    def _select_sale(self):
        return super()._select_sale() + ", partner.city as partner_city"

    def _group_by_sale(self):
        return super()._group_by_sale() + ", partner.city"


class AccountPaymentRegister(models.TransientModel):
    _inherit = "account.payment.register"

    mandoub_employee_id = fields.Many2one(
        "hr.employee",
        string="Mandoub",
    )

    def _create_payment_vals_from_wizard(self, batch_result):
        vals = super()._create_payment_vals_from_wizard(batch_result)
        vals["mandoub_employee_id"] = self.mandoub_employee_id.id or False
        return vals


class AccountAnalyticPlan(models.Model):
    _inherit = "account.analytic.plan"

    def _column_name(self):
        if not self:
            return []
        if len(self) > 1:
            columns = []
            for plan in self:
                column = plan._column_name()
                columns.extend([column] if isinstance(column, str) else column)
            return columns

        root = self.root_id
        if not root:
            self._compute_root_id()
            root = self.root_id
        return root._strict_column_name() if root else self._strict_column_name()


class AccountAnalyticDistributionModel(models.Model):
    _inherit = "account.analytic.distribution.model"

    @api.model
    def _get_distribution(self, vals):
        applicable_models = self._get_applicable_models({
            key: value for key, value in vals.items()
            if key != "related_root_plan_ids"
        })

        res = {}
        applied_plans = vals.get(
            "related_root_plan_ids",
            self.env["account.analytic.plan"],
        )
        for model in applicable_models:
            current_plans = model.distribution_analytic_account_ids.root_plan_id
            if current_plans and not applied_plans & current_plans:
                applied_plans += current_plans
                distribution = model.analytic_distribution or {}
                res = self._merge_distribution(res, distribution | {
                    "__update__": current_plans.mapped(lambda plan: plan._column_name()),
                })
        return res
