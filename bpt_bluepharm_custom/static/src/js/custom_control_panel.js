/** @odoo-module **/

import { SearchBar } from "@web/search/search_bar/search_bar";
import { patch } from "@web/core/utils/patch";
import { useService } from "@web/core/utils/hooks";
import { Dialog } from "@web/core/dialog/dialog";
import { Component, useState } from "@odoo/owl";

export class DateRangeDialog extends Component {
    static template = "mandoub_custom.DateRangeDialog";
    static components = { Dialog };
    
    setup() {
        this.state = useState({ 
            dateFrom: '', 
            dateTo: '' 
        });
    }

    applyDateFilter() {
        this.props.onApply(this.state.dateFrom, this.state.dateTo);
        this.props.close();
    }
}

// Patch SearchBar instead of ControlPanel
patch(SearchBar.prototype, {
    setup() {
        super.setup(...arguments);
        this.dialog = useService("dialog");
    },

    onCustomDateRangeClick() {
        this.dialog.add(DateRangeDialog, {
            onApply: (dateFrom, dateTo) => {
                if (dateFrom && dateTo) {
                    const domain = `[('date', '>=', '${dateFrom}'), ('date', '<=', '${dateTo}')]`;
                    
                    this.env.searchModel.createNewFilters([{
                        description: `Date: ${dateFrom} to ${dateTo}`,
                        domain: domain,
                    }]);
                }
            }
        });
    }
});