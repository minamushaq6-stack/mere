{
    'name': 'Sale Refund',
    'version': '1.0',
    'author': 'Mustafa Thaeer',
    'category': 'Sales',
    'summary': 'Manage Sale Refunds, automate receipts and credit notes',
    'depends': ['sale_management', 'sale_stock', 'sale_margin', 'stock_account', 'account'],
    'data': [
        'views/sale_order_views.xml',
    ],
    'installable': True,
    'application': False,
    'license': 'LGPL-3',
}
