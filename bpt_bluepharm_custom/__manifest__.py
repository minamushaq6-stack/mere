{
    'name': 'BPT BLUEPHARM CUSTOM',
    'version': '1.0',
    'author': 'Mustafa Thaeer',
    'category': 'Sales',
    'summary': 'BPT BLUEPHARM CUSTOM',
    'depends': ['purchase_stock', 'account', 'sale', 'hr', 'sale_stock', 'Expiry_Date'],
    'data': [
        'security/ir.model.access.csv',
        'views/customer_invoice_views.xml',
        'views/sale_order_views.xml',
        'views/sale_report_views.xml',
        'views/stock_picking_views.xml',
        'views/account_payment_views.xml',
        'views/paper_format.xml',

        'views/stock_picking_wizard_views.xml',
        'reports/sale_analysis_report.xml',
        'reports/bluepharm_invoice_report.xml',
    ],
    'assets': {
        'web.assets_backend': [
            'bpt_bluepharm_custom/static/src/js/custom_control_panel.js',
            'bpt_bluepharm_custom/static/src/xml/custom_control_panel.xml',
        ],
    },
    'installable': True,
    'application': False,
    'license': 'LGPL-3',
}