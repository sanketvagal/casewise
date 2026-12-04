# Create and publish digital intake forms for patients

Custom intake questionnaires streamline the check-in process by letting patients submit information securely before arrival.

### Steps to Create and Publish a Form
1. Go to **Patient Portal > Form Builder**.
2. Click **New Form** and select a template type, such as *Medical History* or *Consent*.
3. Drag and drop desired fields into the layout area. Required fields must have the **Mandatory** toggle enabled.
4. Click **Save Draft**, then select **Publish to Portal**.
5. Navigate to **Patient Portal > Settings** to assign the form to specific appointment types.

### Limits and Conditions
- Forms can only be published if all required field validation checks pass without errors.
- Patients must have an active portal account to receive and complete assigned questionnaires.
- Maximum file upload size within a single form is 25 MB.

### Troubleshooting
If form fields trigger validation errors upon publication, check for duplicate field IDs or unassigned dropdown options. Clear your browser cache and reload **Form Builder** if changes do not appear on the live patient portal immediately. Contact support if validation errors persist after correcting all flagged items.

### How to Configure Field Validation Rules

### Configuring Validation Rules
1. Go to **Patient Portal > Form Builder** and open the affected form.
2. Click the gear icon on the date of birth or emergency contact field to open **Field Properties**.
3. Set the date format to match ISO standards (YYYY-MM-DD) and ensure past dates are allowed for birthdates.
4. For emergency contact fields, verify that the phone number pattern mask matches standard 10-digit input.
5. Click **Apply**, then select **Save Draft** and **Publish to Portal**.

### Limits and Conditions
- Date fields reject future dates by default unless the *Allow Future Dates* toggle is explicitly enabled.
- Custom validation regex patterns cannot exceed 250 characters.

### Troubleshooting
If validation errors persist after updating rules, remove the problematic field entirely, save the draft, and add a fresh field instance. Ensure your browser zoom is at 100% if modal settings fail to save.
