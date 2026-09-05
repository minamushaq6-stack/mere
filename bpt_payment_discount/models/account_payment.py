from odoo import models, fields, api
from odoo.exceptions import ValidationError


class AccountMove(models.Model):
    _inherit = 'account.move'

    active = fields.Boolean(
        string="Active",
        default=True,
        index=True,
        copy=False,
        help="Archived journal entries remain available when archived records are included.",
    )


class AccountPayment(models.Model):
    _inherit = 'account.payment'

    active = fields.Boolean(
        string="Active",
        default=True,
        index=True,
        copy=False,
        help="Archived payments remain available when archived records are included.",
    )

    discount_type = fields.Selection([
        ('percentage', 'Percentage (%)'),
        ('flat', 'Flat Value')
    ], string="Discount Type")
    
    discount_amount = fields.Float(string="Discount Amount")
    
    discount_account_id = fields.Many2one(
        'account.account',
        string="Discount Account",
        domain="[('account_type', 'in', ('expense', 'expense_direct_cost'))]",
        help="The account where the discount expense will be recorded."
    )

    discount_move_id = fields.Many2one(
        'account.move',
        string="Discount Journal Entry",
        readonly=True,
        copy=False,
        check_company=True,
        ondelete='set null',
        help="The separate journal entry created for this payment's discount.",
    )

    calculated_discount = fields.Monetary(
        string="Calculated Discount",
        compute='_compute_calculated_discount',
        currency_field='currency_id',
        store=True
    )

    # --- History Tracking Fields ---
    selected_payment_type = fields.Selection([
        ('percentage', 'Percentage (%)'),
        ('flat', 'Flat Value')
    ], string="Selected Discount Type", readonly=True, copy=False, help="Stores the original discount type selected by the user before posting.")
    
    selected_payment_amount = fields.Monetary(
        string="Original Payment Amount (Before discount)", 
        currency_field='currency_id', 
        readonly=True, 
        copy=False,
        help="Stores the original payment amount entered by the user before applying the discount."
    )
    
    selected_discount_amount = fields.Float(
        string="Original Discount Amount",
        readonly=True,
        copy=False,
        help="Stores the original discount amount (percentage or flat) entered by the user before posting."
    )

    @api.depends('amount', 'discount_type', 'discount_amount')
    def _compute_calculated_discount(self):
        for payment in self:
            if payment.discount_type == 'percentage':
                payment.calculated_discount = payment.amount * (payment.discount_amount / 100.0)
            elif payment.discount_type == 'flat':
                payment.calculated_discount = payment.discount_amount
            else:
                payment.calculated_discount = 0.0

    @api.constrains('discount_type', 'discount_amount')
    def _check_discount_amount(self):
        for payment in self:
            if payment.discount_type == 'percentage':
                if payment.discount_amount < 0 or payment.discount_amount > 100:
                    raise ValidationError("Percentage discount must be between 0 and 100.")
            elif payment.discount_type == 'flat':
                if payment.discount_amount < 0:
                    raise ValidationError("Flat discount amount must be 0 or greater.")

    def _get_discount_moves(self):
        """Return discount entries linked to these payments.

        The explicit relation handles entries created by the current code. The
        reference lookup also finds entries created before that relation existed.
        """
        Move = self.env['account.move']
        moves = self.mapped('discount_move_id')

        for payment in self:
            if not payment.name or payment.name == '/':
                continue
            moves |= Move.search([
                ('move_type', '=', 'entry'),
                ('company_id', '=', payment.company_id.id),
                ('ref', '=', f"Discount for Payment {payment.name}"),
            ])

        return moves.exists()

    def _remove_discount_moves(self, moves=None):
        """Reset and permanently delete the separate discount entries."""
        moves = (moves if moves is not None else self._get_discount_moves()).exists()
        if not moves:
            return

        posted_or_cancelled_moves = moves.filtered(
            lambda move: move.state in ('posted', 'cancel')
        )
        if posted_or_cancelled_moves:
            posted_or_cancelled_moves.button_draft()
        moves.unlink()

    def action_post(self):
        """ Override action_post to adjust payment amount, log history, and generate a separate discount move. """
        
        # Dictionary to store the correct calculated discount before we alter the payment amount
        discount_data = {}

        # Step 1: Pre-process the payments to apply the net amount
        for payment in self:
            if payment.calculated_discount > 0:
                if not payment.discount_account_id:
                    raise ValidationError("You must select a Discount Account to apply a discount.")
                
                net_amount = payment.amount - payment.calculated_discount
                
                if net_amount <= 0:
                    raise ValidationError("Discount cannot be greater than or equal to the payment amount.")
                
                # Save the static discount amount to use in Step 4
                discount_data[payment.id] = payment.calculated_discount
                
                # CRITICAL: Save history and convert percentage discounts to flat. 
                payment.write({
                    'selected_payment_type': payment.discount_type,
                    'selected_payment_amount': payment.amount,
                    'selected_discount_amount': payment.discount_amount,
                    'amount': net_amount,
                    'discount_type': 'flat',
                    'discount_amount': payment.calculated_discount
                })

        # Step 2: FORCE the ORM to flush changes to the database.
        # This guarantees Odoo rebuilds the draft account.move lines to perfectly 
        # reflect the new net_amount BEFORE we trigger the posting process.
        self.env.flush_all()

        # Step 3: Allow Odoo to post the normal payment entry (now correctly at the net amount)
        res = super(AccountPayment, self).action_post()

        # Step 4: Generate the separate journal entry for the discount
        for payment in self:
            discount = discount_data.get(payment.id)
            if discount:
                is_inbound = payment.payment_type == 'inbound'
                currency = payment.currency_id
                company_currency = payment.company_id.currency_id
                
                # Handle multi-currency conversions
                if currency != company_currency:
                    discount_company = currency._convert(
                        discount, company_currency, payment.company_id, payment.date
                    )
                else:
                    discount_company = discount

                # Fetch a "General" journal to house the discount
                journal = self.env['account.journal'].search([
                    ('type', '=', 'general'),
                    ('company_id', '=', payment.company_id.id)
                ], limit=1)
                
                if not journal:
                    raise ValidationError("Please configure at least one 'Miscellaneous/General' operations journal to post discounts.")

                # Build the separate discount move mapping
                move_vals = {
                    'move_type': 'entry',
                    'date': payment.date,
                    'journal_id': journal.id,
                    'ref': f"Discount for Payment {payment.name}",
                    'line_ids': [
                        # AR/AP Line (Balances out the remaining invoice gross)
                        (0, 0, {
                            'name': f"Discount Allocation ({payment.name})",
                            'account_id': payment.destination_account_id.id,
                            'debit': discount_company if not is_inbound else 0.0,
                            'credit': discount_company if is_inbound else 0.0,
                            'amount_currency': -discount if is_inbound else discount,
                            'currency_id': currency.id,
                            'partner_id': payment.partner_id.id,
                        }),
                        # Discount Expense/Income Line
                        (0, 0, {
                            'name': f"Payment Discount ({payment.name})",
                            'account_id': payment.discount_account_id.id,
                            'debit': discount_company if is_inbound else 0.0,
                            'credit': discount_company if not is_inbound else 0.0,
                            'amount_currency': discount if is_inbound else -discount,
                            'currency_id': currency.id,
                            'partner_id': payment.partner_id.id,
                        }),
                    ]
                }
                
                # Create and post the independent discount move
                discount_move = self.env['account.move'].create(move_vals)
                discount_move.action_post()
                payment.discount_move_id = discount_move.id

        return res

    def action_draft(self):
        res = super().action_draft()
        self._remove_discount_moves()
        return res

    def action_cancel(self):
        res = super().action_cancel()
        self._remove_discount_moves()
        return res

    def unlink(self):
        discount_moves = self._get_discount_moves()
        payment_moves = self.mapped('move_id')

        self.write({'active': False})
        payment_moves.write({'active': False})
        self._remove_discount_moves(discount_moves)
        return True
