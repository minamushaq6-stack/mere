{
    "name": "Return Invoice Six Month Warning",
    "summary": "Show approval warning for invoice returns older than six months",
    "version": "19.0.1.0.0",
    "category": "Accounting",
    "author": "Mustafa Thaeer",
    "website": "https://github.com/mustafa327",
    "license": "LGPL-3",
    "depends": ["account"],
    "data": [
        "security/ir.model.access.csv",
        "views/account_move_views.xml",
        "wizards/return_invoice_six_month_warning_wizard_views.xml",
    ],
    "installable": True,
    "application": False,
}
