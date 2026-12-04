# Insights report: weeks 1–2

153 tickets were escalated to a human. 124 of them fall into 20 recurring problems, listed largest first; 29 fit no group.

Tickets are grouped by meaning (HDBSCAN on `sentence-transformers/all-MiniLM-L6-v2` embeddings, at least 3 tickets a group). Each group is named and labeled by `openai/gpt-oss-120b`. See ADR 11.

## 1. Out-of-Stock Medication Alert & Substitution Workflow (20 tickets)

**Likely cause:** knowledge-base gap

**Summary:** Customers cannot find or execute the correct steps to process pharmacy out-of-stock alerts and substitute medications, resulting in confusion and duplicate prescriptions. The product lacks clear UI guidance and documentation for this workflow.

**Recommended action:** Create a new help-center article titled "Handling Out-of-Stock Medication Alerts and Pharmacy Substitution Workflow" that provides a step‑by‑step guide and screenshots for processing substitution requests.

**Article to write:** Handling Out-of-Stock Medication Alerts and Pharmacy Substitution Workflow

**Escalated by:** safety rule `prescription_error` 15, safety rule `patient_data_exposure` 4, no close article 1

**Example tickets:**

- `gen-122` **Inquiry regarding medication out-of-stock alerts and substitution workflows**: Hello, I am writing to inquire about the standard procedure for handling out-of-stock medication alerts and updating prescription orders with alternative therapeutic agents. Could you please provide guidance on the correct workflow for pharmacy substitution messaging?
- `gen-127` **Pharmacy substitution workflow for out of stock medications**: We need assistance with the out-of-stock medication alert workflow. Specifically, when a pharmacy notifies us that a drug is unavailable, we are unsure how to correctly route the substitution request through the system to an alternative therapeutic agent without creating duplica…
- `gen-140` **Inquiry regarding medication out-of-stock substitution workflows**: Dear Support, we are writing to inquire about the standard workflow for handling medication substitutions when a prescribed drug is out of stock at the local pharmacy. Please advise on how to properly transmit alternative therapeutic agent notifications.

## 2. Routing abnormal lab results to covering physicians (14 tickets)

**Likely cause:** knowledge-base gap

**Summary:** Customers are unable to locate instructions for forwarding abnormal lab results to a covering provider when the primary clinician is out of office. Engineering should verify that the routing functionality is accessible and consider adding UI cues to streamline the workflow.

**Recommended action:** Create a detailed help-center article that walks users through the steps to route abnormal lab results to a covering physician, including screenshots and any required permission settings.

**Article to write:** How to route abnormal lab results to covering physicians

**Escalated by:** no close article 11, safety rule `patient_data_exposure` 3

**Example tickets:**

- `gen-148` **Routing labs to covering physicians**: Can you tell me how to forward abnormal lab results over to a covering doctor? The current setup is confusing and I need it handled quickly.
- `gen-150` **Routing abnormal lab results**: How do we route abnormal lab results to a covering provider when the primary doctor is out? Please provide instructions.
- `gen-196` **Routing abnormal labs to covering physician**: I cannot figure out how to route abnormal lab results to my covering physician when I am out. This is driving me crazy, please fix or tell me where the button is.

## 3. External Lab Report Upload Failures (10 tickets)

**Likely cause:** product defect

**Summary:** Clinics are unable to reliably upload scanned external lab PDFs to patient charts, encountering generic errors, size limit issues, and even incorrect patient attachment. The existing help article does not address these error scenarios or provide clear file size and format guidance.

**Recommended action:** Escalate to engineering to investigate and fix the upload service bugs (including size limit handling and patient association errors) and then update the help article with accurate file size and format limits.

**Escalated by:** safety rule `patient_data_exposure` 10

**Example tickets:**

- `gen-113` **Help with uploading outside lab reports**: Hello, we need a little guidance on attaching scanned paper files to patient records. When we try to upload oversized outside PDF reports, the system throws a generic processing error. Could you let us know what the maximum file size limit is and the best way to handle these doc…
- `gen-118` **Attaching scanned paper reports to charts**: Hello, we are trying to get some outside paper lab reports attached to patient charts today. Every time we try to bring in the scanned PDF files, the upload seems to stall out. Is there a specific size limit we should be aware of?
- `gen-183` **Uploading outside lab reports to patient charts**: Hello, I am trying to attach some scanned outside lab result PDFs to patient charts for review. Could you let me know what the maximum file size limit is and what the recommended format is for uploading these external paper documents smoothly? Thanks.

## 4. Accessing and exporting security audit logs / configuring compliance archives (8 tickets)

**Likely cause:** knowledge-base gap

**Summary:** Support tickets indicate administrators cannot locate the menus to view or export security audit logs and to configure data backup and compliance archive settings, despite existing documentation for backups. They need clear, step‑by‑step guidance on where these controls reside and how to generate export files for compliance reviews.

**Recommended action:** Create a comprehensive help‑center article that walks users through locating the security audit log section, configuring retention, exporting logs to CSV, and adjusting data backup and compliance archive schedules, including screenshots and navigation tips.

**Article to write:** Exporting security audit logs and configuring compliance archive settings

**Escalated by:** no close article 4, safety rule `patient_data_exposure` 4

**Example tickets:**

- `gen-012` **Finding security audit logs**: Hi there, I am trying to find where we can pull the logs showing who looked at patient charts recently for our annual checkup, but I am totally lost in the menus. Can you point me to the right section or send instructions on how to export this data?
- `gen-053` **Inquiry regarding compliance archives and backup configurations**: Please provide the necessary documentation and instructions for configuring our automated data backup schedules and establishing compliance archive settings under our current tier.
- `gen-120` **So sorry - urgent need to access security audit logs with patients waiting**: I am terribly sorry to drop this on you right now while my waiting room is completely full, but I desperately need to pull the security audit logs to see who accessed a specific patient chart this morning. Patients are waiting and I am under immense pressure. Could you please wa…

## 5. Duplicate subscription charge on invoice (8 tickets)

**Likely cause:** knowledge-base gap

**Summary:** Customers are seeing duplicate charges for their monthly software subscription tier, resulting in billing discrepancies and repeated refund requests. This indicates a gap in self‑service guidance for handling duplicate billing events.

**Recommended action:** Create a help‑center article that explains how users can verify duplicate subscription charges, request refunds, and contact billing support if needed.

**Article to write:** Resolving duplicate subscription charges and requesting a refund

**Escalated by:** safety rule `billing_dispute` 8

**Example tickets:**

- `gen-062` **Incorrect subscription charge on recent invoice**: Hi there, I am terribly sorry to bother you with this, but I noticed our latest monthly software subscription invoice has a duplicate charge on it. We are only a solo practice and should not be billed twice for the professional tier. Could you please look into our account histor…
- `gen-072` **Duplicate subscription charge on invoice**: We noticed that our monthly billing subscription was charged twice for this invoice period. I checked our account statements and there is a duplicate charge. Please reverse this incorrect fee and credit our account back right away.
- `gen-132` **Duplicate subscription charge on recent invoice**: Hello, we noticed a duplicate charge on our latest subscription invoice and would like to request a refund for the extra amount.

## 6. Misapplied insurance remittance payments (7 tickets)

**Likely cause:** knowledge-base gap

**Summary:** Customers report that when posting electronic remittance advice batches, the system distributes payment amounts to incorrect invoice lines, causing billing errors. They need clear, step‑by‑step guidance on how to undo and correctly reallocate these payments without disrupting month‑end reconciliation.

**Recommended action:** Create a detailed help‑center article that walks users through undoing and reallocating misapplied insurance remittance payments, and link it from the payment posting interface.

**Article to write:** Correcting misapplied insurance remittance payments on invoice lines

**Escalated by:** no close article 6, safety rule `urgent_clinician` 1

**Example tickets:**

- `gen-030` **Help with misapplied insurance remittance payments**: Hello, I am so sorry to reach out with a billing issue, but I made a mistake while posting an electronic remittance advice batch this morning and accidentally applied a large insurance payment across the wrong invoice lines for a couple of accounts. Could someone please help me…
- `gen-083` **Fixing misapplied insurance payments on multiple invoice lines**: I am so tired of fighting with this billing module every time a remittance comes in. When I post payments across multiple lines for a single claim, the system keeps shifting the amounts to random line items instead of matching what is on the actual remittance advice. I tried bac…
- `gen-102` **Question about moving misapplied insurance remittance lines**: Hello, sorry to bother you with this, but could you please point me to the steps for fixing an insurance payment that got posted to the wrong invoice lines? We just need a quick pointer when you have a moment.

## 7. Medication favorites lost after system update (6 tickets)

**Likely cause:** product defect

**Summary:** Providers report that their custom medication favorite lists are completely missing after each software patch, halting prescribing workflows across the practice. This appears to be a regression where the update process fails to retain or correctly migrate user-specific medication preferences.

**Recommended action:** Investigate the update routine for a regression that clears or fails to persist medication favorite data, implement a fix to preserve these settings during upgrades, and provide a hotfix to restore lost favorites from recent backups.

**Escalated by:** safety rule `prescription_error` 6

**Example tickets:**

- `gen-019` **Missing medication favorites after update**: All of our providers lost their custom medication favorite lists following the latest system patch. This is completely disrupting our prescribing workflow during patient visits. We need these preference lists restored immediately or clear instructions on how to rebuild them with…
- `gen-089` **Lost all my medication favorites again**: Every time there's an update, all my custom medication favorites vanish from my profile. It takes forever to rebuild them manually while patients are waiting. Can you please restore my list and tell me why this keeps happening?
- `gen-151` **Inquiry Regarding Missing Personal Medication Preference Lists**: Dear Support Team, I am writing to inquire about my personal medication favorites list, which appears to have disappeared following the recent software update. Saving frequently prescribed drugs and sigs is essential for my daily workflow efficiency here at the clinic. Could you…

## 8. Add custom pharmacy entries to the pharmacy directory (5 tickets)

**Likely cause:** knowledge-base gap

**Summary:** Users are unable to locate newly opened pharmacies in the built‑in directory and need a way to manually add custom entries so electronic prescriptions can be sent. The product supports custom pharmacy additions, but there is no current help‑center article guiding staff through the process.

**Recommended action:** Create a detailed help‑center article that walks users through searching the pharmacy directory, handling missing results, and adding a custom pharmacy entry.

**Article to write:** How to add custom pharmacy entries to the pharmacy directory

**Escalated by:** safety rule `prescription_error` 4, safety rule `urgent_clinician` 1

**Example tickets:**

- `gen-088` **Pharmacy directory search failure and custom entry options**: The directory search is not finding newly opened local pharmacies. How do we manually add a custom pharmacy entry so we can send our electronic prescriptions without further delay?
- `gen-091` **Pharmacy directory search and custom additions**: Hi, one of our patients wants to use a brand new local pharmacy that just opened up down the street, but it's not showing up when we try to look it up in the system directory. Can you tell us how we can manually add this custom pharmacy entry so we can send their prescriptions t…
- `gen-187` **Adding custom pharmacy entries to the directory**: Hello, I am writing to ask about managing our preferred pharmacy list for patients. When searching the directory for a local compounding pharmacy that recently opened near our clinic, it did not appear in the search results using either the zip code or the name. Could you please…

## 9. Electronic lab order rejections due to missing or mismatched ICD-10 codes (5 tickets)

**Likely cause:** knowledge-base gap

**Summary:** Support tickets show users receiving generic failure messages when electronic lab orders are rejected because required ICD-10 diagnosis codes are missing or incorrect. The current documentation does not explain how to attach these codes or interpret the errors, leading to repeated transmission failures.

**Recommended action:** Create a detailed help-center article that explains the workflow for adding ICD-10 diagnosis codes to electronic lab orders, clarifies the specific rejection error messages, and provides step‑by‑step instructions for correcting and re‑submitting rejected orders.

**Article to write:** How to add ICD-10 diagnosis codes to electronic lab orders and resolve rejection errors

**Escalated by:** no close article 5

**Example tickets:**

- `gen-016` **Troubleshooting electronic lab requisition rejections**: Good morning, I am working on getting our electronic lab ordering workflow sorted out across the practice, but I hit a roadblock with some rejected requisitions. When I navigate to the diagnostic orders tab and click into the failed transmission queue, the error codes just say g…
- `gen-050` **Lab orders getting rejected due to missing diagnosis codes**: We are getting so tired of lab orders getting rejected because the system isn't making it clear where to attach the required ICD-10 diagnosis codes. Every time we try to submit an electronic lab order to our reference lab, it bounces back with an error. Can someone please explai…
- `gen-119` **Lab order rejections and diagnosis codes**: We keep getting rejections on electronic lab orders due to ICD-10 code mismatches. How do we quickly fix and re-transmit these orders without rebuilding the entire test panel from scratch? Please advise.

## 10. Patient portal password reset and account lockout issues (5 tickets)

**Likely cause:** knowledge-base gap

**Summary:** Front desk staff cannot successfully reset patient portal passwords or unlock locked accounts, often seeing grayed‑out controls and expiration of reset links. The lack of clear guidance on where to manage these settings is causing high support volume.

**Recommended action:** Create a comprehensive help‑center article that walks users through unlocking patient portal accounts, resetting passwords, configuring lockout policies, and the required admin permissions.

**Article to write:** Managing patient portal password resets and account unlocks

**Escalated by:** no close article 3, safety rule `suspected_outage` 1, safety rule `urgent_clinician` 1

**Example tickets:**

- `gen-052` **Confused about patient portal account unlocking and password help**: Hi there, I am really struggling to understand how we are supposed to help patients who get locked out of their online portal accounts. Yesterday and today, several people called the front desk because they forgot their passwords or couldn't get their dependent profiles to link…
- `gen-131` **Portal password resets and locked accounts failing constantly**: It is completely ridiculous that my patients can't log in to see their visit notes without jumping through endless hoops. Every single day I have multiple people calling my front desk because their password reset links are either expiring immediately or locking their accounts al…
- `gen-191` **Portal login failures and account locks**: Hi there, I am really confused about what is happening right now. Several patients are calling our front desk saying they cannot log into their online accounts or reset their passwords, and our staff are locked out of helping them unlock their profiles too. Is the whole system e…

## 11. External gateway integration failures (5 tickets)

**Likely cause:** product defect

**Summary:** Customers are experiencing complete failures of the online portal credit card payment processing and real-time insurance eligibility verification services. Both issues appear to stem from broken external gateway integrations, causing transaction declines and timeout errors.

**Recommended action:** Escalate to the integration team to investigate and restore the payment and eligibility gateway connections, and implement monitoring alerts for external service outages.

**Escalated by:** article didn't answer 2, no close article 2, safety rule `suspected_outage` 1

**Example tickets:**

- `gen-077` **Portal credit card payments failing**: Patients are complaining that their credit card copay payments are failing on the portal checkout page. Fix this error now.
- `gen-092` **Portal credit card processing is down**: The online payment screen on the portal is completely broken right now and none of our patients can pay their balances. Please fix this outage immediately so we can process transactions again.
- `gen-110` **CRITICAL: Portal payment gateway failing for all credit card transactions**: We are currently unable to process any patient payments through the online portal system. Front desk staff report that every credit card attempt results in an immediate processing decline error across multiple different banking institutions. Given that this affects all incoming…

## 12. Online booking provider/visit type restriction not persisting (4 tickets)

**Likely cause:** product defect

**Summary:** Practices are unable to limit online appointment booking to specific providers or visit types; the configuration resets and opens all slots after saving. This leads to patients booking unavailable times and providers receiving unexpected appointments.

**Recommended action:** Investigate the online scheduling settings persistence logic, fix the bug causing provider and visit type restrictions to reset, and release a hotfix. Add automated regression tests to verify that restriction settings are saved correctly.

**Escalated by:** no close article 3, safety rule `urgent_clinician` 1

**Example tickets:**

- `gen-013` **Online booking rules resetting on their own**: This online scheduling configuration is driving me crazy. We are trying to let patients book routine slots through the web portal, but every time I save the settings, it opens up every single appointment type for all of our providers instead of just the ones we selected. I have…
- `gen-040` **Sorry to ask - online booking provider restrictions**: I'm so sorry to bother support with this, but we are trying to set up our online booking portal and want to restrict certain visit types. Could you please send over a quick walkthrough on how to limit bookings to specific providers?
- `gen-103` **Can't figure out how to stop patients from booking our procedure rooms online**: I've spent an hour trying to restrict our online web booking so patients stop scheduling restricted visit types with the wrong doctors, but the settings just don't make sense. Why is it so difficult to limit certain appointment categories to specific providers? Please let us kno…

## 13. Custom permission role auditing and financial data access control (4 tickets)

**Likely cause:** knowledge-base gap

**Summary:** Customers need guidance on auditing existing user roles and configuring custom permission tiers to restrict access to sensitive financial information while preserving clinical functionality. The current help article on assigning roles does not cover detailed auditing steps or financial data segregation.

**Recommended action:** Create a comprehensive knowledge‑base article that walks users through auditing current permissions, setting up custom security roles, and restricting financial ledger visibility, including screenshots and best‑practice recommendations.

**Article to write:** Audit and configure custom permission levels for financial data access

**Escalated by:** no close article 2, safety rule `patient_data_exposure` 2

**Example tickets:**

- `gen-023` **Question regarding user role adjustments and permissions audit**: Hello support team, I am terribly sorry to bother you with this administrative task, but we are currently reviewing our internal security setup across our large provider network. I need to restrict access to certain sensitive financial ledgers and make sure our billing staff onl…
- `gen-061` **Adjusting staff permission tiers for financial data**: Hello, I am reviewing our current user access settings and would like to set up some custom security roles for our administrative team. We need to make sure that front desk staff cannot view sensitive payroll and financial records while still retaining scheduling access. Could s…
- `gen-195` **Configure custom security roles and permission levels**: Hello, I am reviewing our current security posture for our solo practice and need guidance on configuring advanced role-based access permissions. I want to ensure that any future billing staff or temporary helpers have strictly limited visibility into sensitive financial reports…

## 14. Denied claim appeal attachment and reporting workflow (4 tickets)

**Likely cause:** knowledge-base gap

**Summary:** Customers are unable to locate the upload button for attaching clinical notes to denied claim appeals and are confused by the denial reporting filters. Product and Engineering should be aware that the functionality exists but is not documented, leading to support overload.

**Recommended action:** Create a detailed help-center article that walks users through attaching clinical documentation to denied claim appeals and generating denial trend reports, including screenshots of the relevant UI elements and filter settings.

**Article to write:** Attaching Clinical Notes to Denied Claim Appeals and Generating Denial Reports

**Escalated by:** no close article 4

**Example tickets:**

- `gen-054` **Denied claims reporting and appeal attachments**: I need help with denied claims. Several recent submissions were rejected by the payer and I cannot figure out how to attach the supporting clinical notes to the appeal form. I tried opening the billing ledger, clicking the denied line item, and looking under attachments, but the…
- `gen-149` **Help with tracking insurance claim denials and pulling reports**: Hi team, I am looking at our denial management tools and I am a bit lost. We are trying to figure out how to pull reports on specific denial reason codes so we can address recurring billing issues with a few major payers, but the reporting dashboard has so many filters that I'm…
- `gen-176` **Attaching clinical notes to denied insurance claim appeals**: Reviewing our recent remittance advice, we have several insurance claim denials that need to be appealed with accompanying clinical notes. I pulled up the denial tracking report in the billing module, but I need instructions on how to attach the documentation directly to the ele…

## 15. Lab interface feed not populating charts (4 tickets)

**Likely cause:** product defect

**Summary:** Customers report that incoming electronic lab results from their reference labs are no longer appearing in patient charts, with the interface status indicator stuck loading. They have attempted basic troubleshooting such as restarting the gateway but the feed remains inactive.

**Recommended action:** Escalate to the integration engineering team to investigate the lab interface logs, verify authentication tokens, and restart the backend connector; if needed, coordinate with the external lab to confirm service availability and apply any required updates.

**Escalated by:** no close article 3, safety rule `patient_data_exposure` 1

**Example tickets:**

- `gen-078` **Incoming lab interface feed not populating charts**: Hello support team, I am terribly sorry to bother you with this, but our diagnostic feed seems to have stopped working sometime late yesterday afternoon. We noticed this morning that incoming electronic results from our primary reference lab are not populating into patient chart…
- `gen-144` **Missing lab feed connection**: Our lab feed from Quest has stopped populating as of this morning. Please check the interface connection.
- `gen-172` **Lab interface connection down**: Our lab feed stopped connecting this morning. Please reset the integration.

## 16. Billing statement template editing (3 tickets)

**Likely cause:** knowledge-base gap

**Summary:** Support tickets indicate users cannot locate or correctly edit the text and variable syntax for monthly billing statement notifications. Engineering should verify that the template editor UI surfaces the correct fields and that error messages are clear.

**Recommended action:** Create a help-center article that explains where to edit billing statement templates, the allowed syntax tags, and how to map variables, with step‑by‑step screenshots.

**Article to write:** Editing billing statement and monthly reminder templates

**Escalated by:** no close article 3

**Example tickets:**

- `gen-004` **Confused about notification template syntax and formatting**: I am completely turned around trying to fix our automated appointment reminders and billing notice texts. I went into the messaging setup area and tried tweaking the template text, but now the syntax tags look completely broken and I keep getting error messages when I try to sav…
- `gen-039` **Editing monthly billing statement templates**: We need to update the text template used for monthly patient statements. Can you point me to where we edit the reminder language before the next batch goes out?
- `gen-194` **Update monthly statement reminder language**: Please advise how we can update the reminder language on our monthly patient billing statements. We need to send out the next batch soon and want to make sure the text is correct.

## 17. Cross‑patient data exposure in medication substitution, pharmacy directory, and lab order workflows (3 tickets)

**Likely cause:** product defect

**Summary:** Multiple users reported that screens displaying medication substitution alerts, pharmacy directory updates, and lab order transmissions briefly showed another patient's information, creating a serious privacy breach. The issue appears to stem from improper patient context handling during these operations.

**Recommended action:** Escalate to engineering for a root‑cause investigation and fix of the patient context isolation in substitution alerts, pharmacy directory, and lab order modules; add automated regression tests and deploy a hotfix to prevent cross‑patient data leakage.

**Escalated by:** safety rule `patient_data_exposure` 3

**Example tickets:**

- `gen-036` **URGENT: Cross-patient data visibility during medication substitution alert**: I am writing because we had a serious incident involving medication substitution alerts. Earlier today, while trying to handle an out-of-stock pharmacy notification, a screen popped up that appeared to display another patient's active medication history and pharmacy profile inst…
- `gen-058` **CONCERN: Patient saw wrong pharmacy/location data in directory**: I am extremely frustrated right now because it looks like a patient might have seen another person's pharmacy preferences or location notes due to some strange glitch in the directory search. When we tried updating a local pharmacy entry that recently closed, the screen refreshe…
- `gen-117` **URGENT: Potential cross-patient data exposure during lab order transmission**: To Support, I am writing to report a serious privacy concern regarding an electronic lab order sent out this morning. During the transmission process for patient J.D., the interface appeared to briefly display demographic and diagnostic details belonging to a completely differen…

## 18. Digital intake form validation errors (3 tickets)

**Likely cause:** knowledge-base gap

**Summary:** Customers are encountering validation errors on fields such as date of birth and emergency contact when publishing or submitting custom digital intake forms. They need clear guidance on configuring validation rules to allow successful form deployment and patient submission.

**Recommended action:** Create a help-center article that explains how to set up and troubleshoot validation rules for digital intake forms, including common field requirements and error resolution steps.

**Article to write:** How to configure and troubleshoot validation rules for digital intake forms

**Escalated by:** no close article 3

**Example tickets:**

- `gen-114` **Inquiry Regarding Digital Intake Form Field Validation Errors**: To Whom It May Concern, We are currently in the process of building custom intake forms and medical history questionnaires for our patients to complete prior to their scheduled appointments. However, when publishing the form layout, we encounter persistent field validation error…
- `gen-126` **Digital intake forms validation error**: Need instructions to set up custom digital intake forms and fix validation errors when patients submit online.
- `gen-175` **Validation error on digital intake form fields**: We are trying to set up our new online medical history questionnaire for patients, but we keep running into a strange validation error on the birthdate field. I'm not sure which settings to adjust so patients can actually submit the form successfully without getting blocked. Cou…

## 19. Waiting Room Queue Column Customization (3 tickets)

**Likely cause:** knowledge-base gap

**Summary:** Front desk staff cannot locate the settings to modify which columns appear in the waiting room view, including arrival time, check‑in time, and custom status fields. The existing UI does not clearly expose these controls, leading to confusion about how to adjust the display.

**Recommended action:** Create a help‑center article that walks users through locating and using the waiting room column customization settings, including screenshots of the settings gear, toggle options for arrival/check‑in timestamps, and steps to add custom status columns.

**Article to write:** How to Customize Waiting Room Queue Columns and Display Settings

**Escalated by:** no close article 3

**Example tickets:**

- `gen-124` **Confused about customizing waiting room columns**: Hi there, I was looking at our check-in screen this morning and I am a bit confused about how to change the columns in the waiting room view. I clicked around the settings gear near the top right, but I could not figure out where we customize the arrival and rooming status heade…
- `gen-186` **Waiting room queue status columns and check-in time display**: Hi support, we are trying to get our front desk waiting room queue configured properly, but I am a bit confused by how the check-in timestamps are displaying. When a patient arrives and we mark them as checked in, the column sometimes shows the arrival time and sometimes shows t…
- `gen-193` **Customize waiting room status columns**: I am trying to figure out how our waiting room queue functions during busy clinic hours. Currently, the arrival times and rooming status columns are cluttered, and I need to know how to customize which columns appear on my screen. I tried looking in the settings menu next to the…

## 20. Pharmacy directory routing and prescription transmission errors (3 tickets)

**Likely cause:** product defect

**Summary:** Multiple users report that the pharmacy directory is either stale or completely unavailable, causing e‑prescriptions to be sent to closed or incorrect locations and even altering dosage information. Engineering should treat this as a product defect affecting the pharmacy lookup service and prescription routing pipeline.

**Recommended action:** Prioritize a root‑cause investigation of the pharmacy directory sync and prescription routing modules, fix the bugs causing stale data and dosage mutation, and deploy hotfixes with added health monitoring for the pharmacy service.

**Escalated by:** safety rule `prescription_error` 3

**Example tickets:**

- `gen-133` **Rx sent to closed pharmacy location**: We tried sending a prescription for a patient this morning and it went to a pharmacy location that closed months ago despite our directory updates. The system completely ignored the patient's preferred pharmacy on file and we need this corrected and re-transmitted immediately.
- `gen-143` **Apologies, but pharmacy directory is completely down for us**: Hello, I am so sorry to bother you, but our entire office is completely dead in the water right now regarding pharmacy searches. Every time we try to look up a local pharmacy or update a patient's preferred location, the system spins indefinitely or throws a blank error screen.…
- `gen-184` **CRITICAL: Prescription sent to wrong pharmacy with altered dosage**: This is completely unacceptable. We just tried to transmit a routine maintenance prescription for a patient, but the system routed the entire order to a completely incorrect pharmacy location across town instead of the pharmacy listed in their favorites. To make matters worse, t…

## Not in any group

29 escalated tickets: `gen-010`, `gen-014`, `gen-029`, `gen-033`, `gen-038`, `gen-043`, `gen-044`, `gen-047`, `gen-048`, `gen-057`, `gen-065`, `gen-068`, `gen-071`, `gen-073`, `gen-075`, `gen-079`, `gen-084`, `gen-094`, `gen-095`, `gen-097`, `gen-104`, `gen-107`, `gen-125`, `gen-136`, `gen-142`, `gen-160`, `gen-166`, `gen-177`, `gen-179`
