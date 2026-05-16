{
    'name': 'BPT BLUEPHARM CUSTOM',
    'version': '1.0',
    'category': 'Sales',
    'summary': 'BPT BLUEPHARM CUSTOM',
    'depends': ['purchase', 'account', 'sale', 'hr', 'sale_stock', 'Expiry_Date'],
    'data': [
        'security/ir.model.access.csv',
        'views/customer_invoice_views.xml',
        'views/sale_order_views.xml',
        'views/sale_report_views.xml',
        'views/account_payment_views.xml',

        'reports/sale_analysis_report.xml',
        'reports/bluepharm_invoice_report.xml',
    ],
    'installable': True,
    'application': False,
    'license': 'LGPL-3',
}