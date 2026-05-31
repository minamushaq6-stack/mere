{
    "name": "Return Six Month Warning",
    "summary": "Show an admin approval warning for return records older than 6 months",
    "version": "19.0.1.0.0",
    "category": "Inventory/Inventory",
    "website": "https://github.com/mustafa327",
    "author": "Mustafa Thaeer",
    "license": "LGPL-3",
    "depends": ["stock", "mail"],
    "data": [
        "security/ir.model.access.csv",
        "wizard/return_six_month_warning_wizard_views.xml",
        "views/stock_picking_views.xml",
    ],
    "installable": True,
    "application": False,
}
