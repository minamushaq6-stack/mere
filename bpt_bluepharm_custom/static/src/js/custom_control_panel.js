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
            dateFrom: "",
            dateTo: "",
        });
    }

    applyDateFilter() {
        if (this.state.dateFrom && this.state.dateTo) {
            this.props.onApply(this.state.dateFrom, this.state.dateTo);
        }
        this.props.close();
    }
}

/**
 * Model-specific preferred fields.
 * These are the best business dates for common Odoo models.
 */
const MODEL_DATE_FIELD_MAP = {
    "sale.order": ["date_order"],
    "purchase.order": ["date_order"],
    "account.move": ["invoice_date", "date"],
    "account.payment": ["date"],
    "stock.picking": ["scheduled_date", "date_done", "create_date"],
    "stock.move": ["date"],
    "stock.move.line": ["date"],
    "pos.order": ["date_order"],
    "crm.lead": ["date_deadline", "create_date"],
    "project.task": ["date_deadline", "create_date"],
    "hr.employee": ["create_date"],
    "hr.attendance": ["check_in", "check_out"],
    "hr.leave": ["request_date_from", "request_date_to", "date_from", "date_to"],
};

/**
 * General priority fallback for any model.
 * The code checks if the current model actually has one of these fields.
 */
const GLOBAL_DATE_FIELD_PRIORITY = [
    "date",
    "date_order",
    "invoice_date",
    "scheduled_date",
    "date_done",
    "payment_date",
    "confirmation_date",
    "effective_date",
    "validity_date",
    "date_deadline",
    "deadline",
    "start_date",
    "end_date",
    "request_date_from",
    "request_date_to",
    "date_from",
    "date_to",
    "check_in",
    "check_out",
    "create_date",
    "write_date",
];

function addOneDay(dateStr) {
    const [year, month, day] = dateStr.split("-").map(Number);
    const date = new Date(Date.UTC(year, month - 1, day));
    date.setUTCDate(date.getUTCDate() + 1);
    return date.toISOString().slice(0, 10);
}

function getCurrentModel(env) {
    return env.searchModel?.resModel || env.searchModel?.config?.resModel || false;
}

patch(SearchBar.prototype, {
    setup() {
        super.setup(...arguments);
        this.dialog = useService("dialog");
        this.orm = useService("orm");
        this.notification = useService("notification");

        this._dateRangeFieldsCache = {};
    },

    async getDateFieldForCurrentModel() {
        const resModel = getCurrentModel(this.env);

        if (!resModel) {
            return false;
        }

        if (this._dateRangeFieldsCache[resModel]) {
            return this._dateRangeFieldsCache[resModel];
        }

        const fields = await this.orm.call(
            resModel,
            "fields_get",
            [],
            {
                attributes: ["string", "type", "store", "searchable"],
            }
        );

        const isValidDateField = (fieldName) => {
            const field = fields[fieldName];
            return field && ["date", "datetime"].includes(field.type);
        };

        let selectedFieldName = false;

        const modelPriority = MODEL_DATE_FIELD_MAP[resModel] || [];

        for (const fieldName of modelPriority) {
            if (isValidDateField(fieldName)) {
                selectedFieldName = fieldName;
                break;
            }
        }

        if (!selectedFieldName) {
            for (const fieldName of GLOBAL_DATE_FIELD_PRIORITY) {
                if (isValidDateField(fieldName)) {
                    selectedFieldName = fieldName;
                    break;
                }
            }
        }

        if (!selectedFieldName) {
            const anyDateField = Object.entries(fields).find(([fieldName, field]) => {
                return ["date", "datetime"].includes(field.type);
            });

            if (anyDateField) {
                selectedFieldName = anyDateField[0];
            }
        }

        if (!selectedFieldName) {
            return false;
        }

        const selectedField = {
            name: selectedFieldName,
            label: fields[selectedFieldName].string || selectedFieldName,
            type: fields[selectedFieldName].type,
        };

        this._dateRangeFieldsCache[resModel] = selectedField;
        return selectedField;
    },

    async onCustomDateRangeClick() {
        const dateField = await this.getDateFieldForCurrentModel();

        if (!dateField) {
            this.notification.add(
                "No date or datetime field found for this model.",
                { type: "warning" }
            );
            return;
        }

        this.dialog.add(DateRangeDialog, {
            onApply: (dateFrom, dateTo) => {
                let domain;

                if (dateField.type === "datetime") {
                    const dateToExclusive = addOneDay(dateTo);

                    domain = [
                        [dateField.name, ">=", `${dateFrom} 00:00:00`],
                        [dateField.name, "<", `${dateToExclusive} 00:00:00`],
                    ];
                } else {
                    domain = [
                        [dateField.name, ">=", dateFrom],
                        [dateField.name, "<=", dateTo],
                    ];
                }

                this.env.searchModel.createNewFilters([{
                    description: `${dateField.label}: ${dateFrom} to ${dateTo}`,
                    domain: domain,
                    isCustomDateRangeFilter: true,
                }]);
            },
        });
    },
});
