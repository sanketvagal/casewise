# Create and submit an electronic lab order

To electronically transmit diagnostic tests to a reference laboratory, you must attach valid ICD-10 diagnosis codes to every panel. Unassigned codes cause immediate transmission rejections.

### Creating and Submitting an Order
1. Open the patient chart and go to **Clinical > Lab Orders**. Click **New Order**.
2. Select the required test panels and scroll to the **Diagnosis Pointers** section.
3. Search and select the appropriate ICD-10 codes, ensuring every test has at least one valid pointer.
4. Click **Verify and Transmit** to send the requisition.

### Resolving Rejection Errors
If an order fails with a generic rejection code, it indicates a missing or expired ICD-10 code mismatch.
1. Navigate to **Billing > Transmission Queue > Failed Orders**.
2. Click the rejected requisition to open the edit view.
3. Update or re-select the correct ICD-10 code in the highlighting red row.
4. Click **Clear Error and Resubmit**.

### Limits and Conditions
Users must hold Provider or Clinical Staff roles to transmit orders. Expired ICD-10 codes cannot be saved; the system requires updating to current annual code sets before submission.

If the order continues to bounce back after updating diagnosis pointers, verify that the reference lab's directory is synchronized via **Settings > Labs > Integration Status**, then restart the transmission queue.
