# Customize patient notification and message templates

Practice managers can tailor automated patient alerts to match clinic branding. Only administrators and designated managers have permission to edit these settings.

1. Navigate to **Settings > Communications > Templates**.
2. Select the category tab, such as **Appointment Confirmations** or **Billing Notices**.
3. Choose the template you wish to modify and click **Edit**.
4. Draft your message using available placeholder tags from the sidebar (e.g., `{{patient_first_name}}`, `{{appointment_date}}`).
5. Click **Preview** to review the rendered text, then select **Save Changes**.

### Limits and Conditions
* Templates cannot exceed 480 characters to comply with standard SMS gateway limits.
* Custom HTML styling is supported only in email templates.

### Troubleshooting
If placeholder tags fail to populate when sent, verify that the tag syntax matches the exact spelling in the sidebar glossary. Unmatched brackets (like missing the closing `}}`) will trigger a syntax validation error and prevent saving. If emails fail to deliver after updating, check that your sender domain authentication remains active under **Settings > Communications > Domain Setup**.

### Editing Monthly Billing Statement Templates

To update the text and reminder language for monthly patient statements, follow these steps:

1. Go to **Settings > Billing > Statement Templates**.
2. Click on the specific statement schedule or reminder tier you want to update, then select **Edit Template**.
3. Insert approved financial variable tags from the reference panel, such as `{{balance_due}}` and `{{due_date}}`.
4. Click **Test Render** to verify that variables map correctly to patient accounts, then click **Save**.

### Limits and Conditions
* Variable mapping requires exact syntax; custom fields are restricted to predefined financial categories.
* Statement templates apply practice-wide and cannot be customized per individual provider.

### Troubleshooting
If variable mapping fails or displays blank values on generated statements, ensure the underlying ledger balances are fully closed for the billing cycle. If saving is blocked, verify that all curly braces are paired correctly.
