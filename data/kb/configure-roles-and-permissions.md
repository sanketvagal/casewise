# Assign user roles and configure permission levels

Protect sensitive clinical and financial data by tailoring access for your staff. Only practice managers and primary administrators can modify security credentials.

1. Go to **Settings > Practice Staff > Roles & Permissions**.
2. Click **Create New Role** or select an existing title from the directory.
3. Toggle permissions across categories, including *Billing*, *Patient Charts*, and *System Settings*.
4. Click **Assign Users**, select the staff members who require this profile, and click **Save Changes**.

**Limits & Conditions:** Every active user profile must be assigned to at least one role. Direct permission overrides on individual accounts are not permitted; all restrictions must flow through the assigned role.

**Troubleshooting:** If a staff member cannot view a restricted menu after saving, verify their account status is active and have them clear their browser cache before logging back in.

### Audit and restrict financial ledger visibility

To separate clinical functionality from sensitive financial records, you can isolate ledger permissions within custom roles.

1. Go to **Settings > Security & Compliance > Financial Access**.
2. Review the current matrix of user roles under the **Ledger Audit** tab to identify over-permissioned accounts.
3. Click **Configure Tiers**, select the target custom role, and uncheck *View Daily Summaries* and *Payroll Reports* while keeping *Scheduling & Charts* enabled.
4. Click **Apply Restrictions** to save the updated security profile.

**Limits & Conditions:** Financial segregation rules apply globally to all sub-ledgers. Users cannot retain access to historical billing archives if the primary financial tier is disabled.

**Troubleshooting:** If staff still view restricted financial columns after updating, ensure they are not assigned to a secondary legacy role that overrides the new restrictions. Re-run the audit tool via **Settings > Security & Compliance > Financial Access > Run Diagnostics**.
