{
    'name': 'BPT Payment Discount',
    'version': '1.0',
    'author': 'Mustafa Thaeer',
    'category': 'Accounting',
    'summary': 'Add percentage or flat discount on payments',
    'depends': ['account'],
    'data': [
        'views/account_payment_views.xml',
        'views/account_payment_invoice_wizard.xml',
    ],
    'installable': True,
    'application': False,
    'license': 'LGPL-3',
}