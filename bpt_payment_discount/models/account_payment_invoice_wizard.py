from odoo import models, fields, api
from odoo.exceptions import ValidationError

class AccountPaymentRegister(models.TransientModel):
    _inherit = 'account.payment.register'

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
    )

    @api.depends('amount', 'discount_type', 'discount_amount')
    def _compute_calculated_discount(self):
        for wizard in self:
            if wizard.discount_type == 'percentage':
                wizard.calculated_discount = wizard.amount * (wizard.discount_amount / 100.0)
            elif wizard.discount_type == 'flat':
                wizard.calculated_discount = wizard.discount_amount
            else:
                wizard.calculated_discount = 0.0

    @api.constrains('discount_type', 'discount_amount')
    def _check_discount_amount(self):
        for wizard in self:
            if wizard.discount_type == 'percentage':
                if wizard.discount_amount < 0 or wizard.discount_amount > 100:
                    raise ValidationError("Percentage discount must be between 0 and 100.")
            elif wizard.discount_type == 'flat':
                if wizard.discount_amount < 0:
                    raise ValidationError("Flat discount amount must be 0 or greater.")

    def _create_payment_vals_from_wizard(self, batch_result):
        """ 
        Override this core method to pipe the wizard's discount fields 
        directly into the newly created account.payment record. 
        """
        payment_vals = super(AccountPaymentRegister, self)._create_payment_vals_from_wizard(batch_result)
        
        # Inject our custom discount fields into the payload
        payment_vals.update({
            'discount_type': self.discount_type,
            'discount_amount': self.discount_amount,
            'discount_account_id': self.discount_account_id.id,
        })
        
        return payment_vals