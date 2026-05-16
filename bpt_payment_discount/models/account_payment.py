from odoo import models, fields, api
from odoo.exceptions import ValidationError

class AccountPayment(models.Model):
    _inherit = 'account.payment'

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

    calculated_discount = fields.Monetary(
        string="Calculated Discount",
        compute='_compute_calculated_discount',
        currency_field='currency_id',
        store=True
    )

    @api.depends('amount', 'discount_type', 'discount_amount')
    def _compute_calculated_discount(self):
        for payment in self:
            if payment.discount_type == 'percentage':
                # e.g., 10% of 1000 = 100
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

    def action_post(self):
        """ Override action_post to inject the discount journal items. """
        for payment in self:
            if payment.calculated_discount > 0:
                if not payment.discount_account_id:
                    raise ValidationError("You must select a Discount Account to apply a discount.")
                
                # We deduct the discount from the main payment amount so the bank gets the net amount,
                # but the customer's invoice gets credited for the full amount.
                net_amount = payment.amount - payment.calculated_discount
                if net_amount <= 0:
                    raise ValidationError("Discount cannot be greater than or equal to the payment amount.")
                
                # Update the payment amount to the net amount hitting the bank
                payment.amount = net_amount

                # Prepare the write-off line for the discount
                write_off_vals = {
                    'name': 'Payment Discount',
                    'amount': payment.calculated_discount,
                    'account_id': payment.discount_account_id.id,
                }
                
                # We pass the write-off into the move generation context
                payment = payment.with_context(default_write_off_line_vals=write_off_vals)

        # Call the standard post method which will now include our adjustments
        return super(AccountPayment, self).action_post()