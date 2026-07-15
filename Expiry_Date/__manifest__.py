{
    "name": "Purchase Order Expiry Date",
    "version": "19.0.1.0.0",
    "summary": "Adds an expiry date field to purchase orders and propagates it to stock operations",
    "category": "Purchase",
    "license": "LGPL-3",
    "author": "Mustafa Thaeer",
    "website": "https://github.com/mustafa327",
    "depends": ["analytic", "purchase", "stock", "stock_account", "sale"],
    "data": [
        "views/view.xml",
    ],
    "installable": True,
    "auto_install": False,
}
