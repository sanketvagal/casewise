# Post payments and insurance remittances to accounts

Recording patient payments and electronic remittance advices (ERAs) ensures accurate ledger balances. Only users with the Billing Specialist role can apply or adjust remittance entries.

1. Go to **Billing > Payment Processing**.
2. Select the **Unposted Remittances** tab and choose the desired ERA or paper check batch.
3. Click **Match Invoices** to auto-allocate funds, or manually enter amounts against specific service lines.
4. Review the remaining balance and click **Post & Close** to finalize.

**Limits:** Adjustments cannot exceed the original invoice line balance. Fully closed billing periods will reject new postings.

**Troubleshooting:** If a payment is misapplied to the wrong invoice line, navigate to **Billing > Ledger History**, locate the transaction, and click **Reverse Allocation**. You can then reapply the funds using the steps above.

### Correcting misapplied insurance remittance payments

If an electronic remittance advice distributes funds to incorrect invoice lines, you can reallocate them without harming month-end reconciliation.

1. Go to **Billing > Ledger History**.
2. Locate the posted payment transaction, click the row menu, and select **Reverse Allocation**.
3. Navigate to **Billing > Payment Processing** and open the **Posted Batches** tab.
4. Select the batch, click **Reallocate**, and manually assign the correct amounts to the proper service lines before clicking **Save & Re-post**.

**Limits:** Reallocations are restricted to open billing periods. Fully closed periods prevent historical edits.

**Troubleshooting:** If the **Reverse Allocation** option is grayed out, verify that the associated accounting period is still open under **Settings > Accounting Periods**. If the period is locked, contact your practice administrator to temporarily reopen it.
