from odoo import models

class PartnerLedgerCustomHandler(models.AbstractModel):
    _inherit = 'account.partner.ledger.report.handler'

    def _custom_options_initializer(self, report, options, previous_options=None):
        """Keep archived moves out of the Partner Ledger.

        Account reports query ``account.move.line`` directly, so the normal
        ORM active-record filtering is not applied to the related move. Add
        the condition to the report domain instead, which keeps both the
        partner totals and the unfolded journal items consistent.
        """
        super()._custom_options_initializer(
            report, options, previous_options=previous_options
        )

        if 'active' in self.env['account.move']._fields:
            options['forced_domain'] = options.get('forced_domain', []) + [
                ('move_id.active', '=', True),
            ]

    def _custom_line_postprocessor(self, report, options, lines):
        # 1. Get the standard lines from Odoo
        lines = super()._custom_line_postprocessor(report, options, lines)
        
        # 2. Collect all Journal Item IDs from the report lines
        aml_ids = []
        for line in lines:
            aml_id = report._get_res_id_from_line_id(line.get('id', ''), 'account.move.line')
            if aml_id:
                aml_ids.append(aml_id)
                
        # 3. Fetch records once and create a mapping for EVERY journal item
        mandoub_map = {}
        if aml_ids:
            amls = self.env['account.move.line'].browse(aml_ids)
            
            # ---> UPDATED LOGIC HERE <---
            # We map every single AML. If .name exists, it uses it. If it's False, it defaults to 'No mandoub'.
            mandoub_map = {
                aml.id: aml.move_id.bpt_mandoub_id.name or 'No mandoub'
                for aml in amls
            }

        # 4. Build a new list of lines, inserting ONE visual line under matches
        new_lines = []
        for line in lines:
            # Always add the original journal entry line first
            new_lines.append(line)
            
            aml_id = report._get_res_id_from_line_id(line.get('id', ''), 'account.move.line')
            
            # If this entry is in our map (which is now all of them), inject the sub-line
            if aml_id and aml_id in mandoub_map:
                mandoub_name = mandoub_map[aml_id]
                
                # Create empty columns so it doesn't mess up the report's financial data
                num_columns = len(line.get('columns', []))
                empty_columns = [{'name': '', 'no_format': ''} for _ in range(num_columns)]
                
                # Create the purely visual sub-line (retaining the Odoo 19 unpack fix)
                dummy_id = f"{line['id']}|mandoub_dummy~~"
                
                dummy_line = {
                    'id': dummy_id, 
                    'name': f"   ↳ {mandoub_name}",  
                    'class': 'text-muted o_account_reports_style_italic', 
                    'columns': empty_columns,
                    'level': line.get('level', 3) + 1, 
                }
                
                # Add it immediately after the main line
                new_lines.append(dummy_line)

        # Return the newly constructed list
        return new_lines