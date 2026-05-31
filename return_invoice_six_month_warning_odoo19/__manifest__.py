{
    "name": "Return Invoice Admin Approval Warning",
    "summary": "Require admin approval notification for refund invoices older than six months",
    "version": "19.0.1.0.2",
    "category": "Accounting",
    "author": "Mustafa Thaeer",
    "website": "https://github.com/mustafa327",
    "license": "LGPL-3",
    "depends": ["account", "mail"],
    "data": [
        "security/ir.model.access.csv",
        "views/return_invoice_warning_wizard_views.xml",
        "views/account_move_views.xml",
    ],
    "installable": True,
    "application": False,
}
