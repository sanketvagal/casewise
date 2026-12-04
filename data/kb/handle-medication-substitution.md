# Handling Out-of-Stock Medication Alerts and Pharmacy Substitution Workflow

When a pharmacy reports an unavailable medication, process the substitution request correctly to avoid duplicate active orders in the patient chart.

1. Go to **Patients > Chart > Medications** and locate the pending pharmacy alert.
2. Click **Review Alert** to open the substitution message details.
3. Select **Discontinue Original Order** to void the out-of-stock prescription.
4. Click **Prescribe Alternative**, select the therapeutic equivalent from the formulary, and sign using your credentials.

**Limits & Conditions:**
Substitutions must be processed within 72 hours of the pharmacy notification. Controlled substances cannot use standard substitution workflows and require a brand-new prescription order.

**Troubleshooting:**
If the alternative prescription fails to transmit or remains stuck in the queue, verify that the patient's active pharmacy is correctly synced in **Patients > Demographics**. If duplicates appear in the chart, manually archive the erroneous entry via **Medications > History**.
