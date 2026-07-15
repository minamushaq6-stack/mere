{
    "name": "Account Invoice Customizations",
    "version": "19.0.1.0.0",
    "summary": "Customer invoice customizations: custom RTL Arabic invoice PDF "
               "layout, and a foundation for additional invoice-header and "
               "line-level fields (medical rep, commercial rep, account type, "
               "governorate/district/area, batch, expiry, free qty, etc.).",
    "category": "Accounting",
    "license": "LGPL-3",
    "author": "Al-Qawsan",
    "depends": ["account", "hr", "sale_stock", "stock_account", "bpt_sale_refund", "Expiry_Date"],
    "data": [
        # "data/res_groups_data.xml",
        # "views/account_move_views.xml",
        # "views/res_partner_views.xml",
        "views/sale_order_views.xml",
        # "reports/invoice_report.xml",
        
    ],
    "installable": True,
    "application": False,
}
