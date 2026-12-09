# 2. Left-Menu Module Guide

[Documentation home](README.md) | [Walkthroughs](03-workflow-walkthroughs.md)

## Menu and scope map

The left menu has two groups, in this order:

- **PROJECT:** Projects, Overview, Daily site diary, Handover & Warranties, Procurement, Inventory, Cash flow,
  Labor and Wages, Audit Log.
- **COMPANY:** Company Cashbook, Company Audit Log, Users.

The workspace project selector stays above these groups. Project modules still
require a selected project and their existing permissions. Company pages do not
depend on the selected project; the COMPANY group is hidden if no company page is
permitted. In collapsed and mobile navigation, a divider separates the groups.

Browser refresh restores the selected project and page within the same tab.
Project permission checks wait for account/project loading before redirecting;
if access is no longer granted, the workspace falls back to an allowed page.
Changing pages or selecting a different project starts the content at the top;
ordinary data refreshes within the same page do not reset its scroll position.

| Menu | Project required? | Main purpose |
|---|---|---|
| Projects | No | Choose a project; view portfolio; start New Project |
| Overview | Yes | Project health, costs, status and plan documents |
| Daily site diary | Yes | Worker assignments, target dates and site issues |
| Handover & Warranties | Yes | Handover checklist, client acceptance, warranty coverage and follow-up |
| Procurement | Yes | Purchase orders and vendor payments |
| Inventory | Yes | Ordered/received/used materials and stock ledger |
| Cash flow | Yes | Client billing applications and cash receipts |
| Labor and Wages | Yes | Direct workers and subcontract labor |
| Audit Log | Yes | Recorded activity for the selected project |
| Company Cashbook | No | Company capital, spending, loans, cash transfers and approved projected project results |
| Company Audit Log | No | Company Cashbook activities, tab visits, corrections and report requests |
| Users | No | All-user directory, account lifecycle and permissions |

Only permitted project modules appear. Users requires its own page permission;
Audit Log requires separate audit access plus access to the selected project.
Company Cashbook has separate company-wide View/Record/Export grants. See the
[cashbook guide](11-company-cashbook.md) for transaction boundaries, starting
balances and profit/loss interpretation.
Company Audit Log uses its own View and Download Report permissions. Cashbook
contains four financial tabs, with no duplicate History tab. For workflows,
examples and training exercises see the [Cashbook training guide](12-company-cashbook-training.md).

## Projects

**Abstract:** the portfolio is the entry point to project work.

Cards summarize accessible projects, including status, location, contract value,
and actual cost. Status grouping helps locate a project. WORKSPACE provides
another way to switch context. New Project opens the project form; its API requires
Overview write authorization, so button visibility alone does not guarantee creation.

New projects accept name, location, approved budget, contract value, start date,
Planning/Active initial status, and an optional initial plan file/comment.

### Current Projects and Archived Projects

Projects has two archive-scope tabs. **Current Projects** contains every non-archived
project, including Planning, On Hold, Completed and Cancelled. **Archived Projects**
contains only archived projects. Archive is a visibility/read-only setting, not
a replacement status. Within each scope, status tabs filter the project cards.
Project search, status filtering and 10/25/50/100-row pagination run on the server;
summary tiles cover matching projects across all pages.

Archived projects are excluded from the normal WORKSPACE selector. Open them
through Archived Projects; existing project access and read/download permissions
still apply. Their business records are read-only, including project-linked
Company Cashbook entries and result approvals. No project is deleted.

Overview's header actions are ordered **Download Report**, **Project status**,
**Quick entry**, then **Archive project / UnArchive project**, subject to permissions.
The archive action has a distinct background color in day and dark themes.
Use **Archive project / UnArchive project** from Overview with the combined
Overview action permission. A reason is mandatory. Only Completed or Cancelled
projects can be archived; the action is hidden for Planning, Active and On Hold.
Archive checks block unresolved vendor/worker/certified-claim payments,
outstanding client billing, pending claim certification/addendum approval,
remaining or unreceived inventory, and missing or stale projected profit/loss
approval. The popup lists the blockers; resolve them and reopen it to check again.
Approval is currently supported for INR projects only.

UnArchive requires the same action permission and a reason, restores the project
to Current Projects without changing status, and re-enables its normal authorized
actions. Project Audit Log records **Archived project**, **UnArchived project** and
**Archive request blocked** with the user, time, reason, status and any blockers. Archived
projects keep contributing their latest approved projection once to company totals.

## Overview

**Abstract:** a consolidated project snapshot, not a complete accounting statement.

- Contract value, actual cost, open procurement commitments and projected margin.
- Cost composition and monthly cost visualization.
- Client cash information when Cash flow access is available.
- Recent purchase orders when Procurement access is available.
- Plan documents, downloadable through the Download icon.
- Current project status and status-change history.
- Project value history associated with revised plans.
- **Pending actions** summarizes outstanding vendor payments, client billing, worker payments, certified claim payments and pending labor reviews from modules the user can access. Open the corresponding module to act on an item.
- **Budget tracking** compares recorded costs with the project's approved budget and highlights an overrun. It uses the existing cost calculation; it is not a category-level budget or cash-balance calculation.
- **Project documents** stores categorized agreements, drawings, site records and other files separately from plan revisions. Uploading requires the Overview **Upload Plan Document** action and does not change the contract value. The register does not currently link document versions.

Permissioned actions: Download Report, Quick Entry, Upload Plan Document, Update
Status, Archive / UnArchive Project. Quick Entry currently opens purchase-order creation; the actual save
also requires Procurement create/edit permission.

Users allowed only Overview can still export it. Restricted Procurement/Cash flow
sections remain empty; they should not trigger forbidden data requests.

## Daily site diary

Records a worker, start date, work to be completed, target date and optional
issues to resolve before starting. Worker names are entered as text and do not
grant access to labor records. Previously entered worker names are suggested.
Search or filter entries by start date and status in the
table header. Results show 20 entries per page by default,
with 50 and 100 also available. Download Report prints all matching entries,
not just the current page, and requires the Daily site diary Download Report permission.
The page uses Daily site diary access; adding or editing an entry requires the
**Add / Edit Site Diary Entries** action. Existing profiles without a separate
diary setting inherit their Overview permission. Archived projects are
read-only. Earlier diary notes remain available, including their recorded weather;
editing an earlier note requires a worker and target date. Entries do not
currently support photos. New entries start at **Not Started**; use the status
action to set **Pending**, **Partial**, **In Progress**, or **Completed**. Deadline
indicators identify overdue work, work due today, and completion against target.
Entries created before status tracking show **Not recorded** until an authorized
user sets a status; older completed entries without a completion time do not infer one.

## Handover & Warranties

The selected project's closeout register has separate tabs for the handover checklist,
client acceptance, warranties and warranty issues. The summary shows open and overdue
handover items, warranties expiring within 90 days, and open warranty issues. Warranty
issues must reference a warranty in the same project. Coverage and dates come from the
relevant agreement. Action / resolution is required for warranty issues; older issues
without it remain readable and require a value when edited. Evidence fields store
references, not uploaded files. Each row shows its creator and creation time, plus its
latest editor and update time when available. The History action opens the record's
audit trail with 5 rows per page by default and 10 or 20 available; it requires View
access to Handover & Warranties, not separate Audit Log access.

Access is controlled by the Handover & Warranties project permission, including the
Global project permission profile and project overrides. **View Handover &
Warranties** controls access to the module and details; **Add / Edit Handover and
Warranty Records** independently controls changes when View is enabled. Download
Report is separate and prints the current filtered tab. Records and report requests are
audited. Existing profiles are not automatically granted this module except the
initial global administrator during migration; an administrator must grant other
users access. Archived projects are read-only and must be unarchived for changes.
Handover acceptance does not automatically archive a project or close issues.

## Procurement

**Abstract:** records what the project has ordered and what it owes vendors.

KPIs show order count, total ordered, total paid, and outstanding balance. The
register is newest order date first, with search, payment-state filters, and
pagination (10, 20, 50, 100, 200).

- Create a PO with vendor, line items, quantities/prices and supported optional image.
- Edit eligible POs using the same **Create / Edit Purchase Order** grant.
- Add installments through the independent **Add Payment** grant.
- Review payment history even when no write action is granted.
- Open payment evidence from a payment's history. Uploading an attachment requires the Procurement **Attach Payment Evidence** action; PDF, PNG and JPG files are supported.
- Fully paid orders keep the existing edit/payment restrictions.
- Optional PO images accept PNG/JPG/WEBP up to 10 MB.

Do not treat a PO as a stock receipt. Material receipt/use is recorded in Inventory.

## Inventory

**Abstract:** tracks physical material flow separately from purchasing money.

Project material rows show ordered, open-to-receive, received, consumed, and
available quantities, with vendor/unit/cost information. Search, material filtering,
pagination and Stock ledger help trace movement.

- **Receive Stock** records a receipt, optionally against an eligible PO line.
- **Use Stock** records site consumption.
- Receive and Use have separate action grants.
- Stock ledger records type, quantity, cost, reference, notes, recorder and timestamp.
- Stock value is the remaining-stock valuation, not total PO value.

Quantities in different units must not be interpreted as a single meaningful
physical quantity simply because the UI aggregates them.

## Cash flow

**Abstract:** tracks money billed to and received from the client, not vendor payments.

KPIs: approved contract value, billed to client, cash received and billed outstanding.
Separate registers show billing applications and receipts, with independent search
and pagination (10, 20, 50, 100).

- **New Application** records a billing application amount and description.
- **Record Receipt** records a dated amount, payment method, reference/comment,
  and optional allocation to a billing application.
- An allocated receipt cannot exceed that application's outstanding amount.
- An unallocated receipt increases cash received but does not automatically settle
  a specific application's balance.

Do not assume a complete retention-release or invoice-approval engine: the current
summary exposes zero retention values rather than a full retention workflow.

## Labor and Wages

**Abstract:** supports two distinct ways of recording labor cost.

| Direct workers | Subcontract labor |
|---|---|
| Add/edit worker and trade/contact details | Create unit-rate or lump-sum contract |
| Log work quantity, unit, rate and description | Link baseline plan and supporting contract file |
| Record wage payments | Submit progress claims and contract changes |
| Review earned, paid and payable totals | Review/certify claims and approve/reject changes |
| Activate/deactivate workers | Pay eligible certified claims; view history/files |

The screen contains contracts, review items, change history, contract files,
workers, work records and wage payments. Searches and pagination are section-specific.
Worker and certified-claim payment records also provide evidence attachments. Uploading requires the Labor and Wages **Attach Payment Evidence** action.

Permissions cover new contracts, add/edit/deactivate worker, log/pay work, and
contract/history-file downloads. Approval/review actions are mapped to the
related contract/work action, not to business-role names.

## Users

**Abstract:** a standalone, all-user account directory, not the current project's members.

- Search by account details and see contact, status and access scope.
- View opens read-only account details and permission summaries.
- Add/Edit is a two-step wizard; username is read-only on edit.
- Separate actions: Reset Password, Activate/Deactivate, Delete, History.
- Lifecycle changes are confirmed and depend on individual grants.
- Self-account lifecycle actions are blocked.
- Delete hides and disables the account while retaining historical records.

User History starts at 5 rows (10, 20, 50 available), includes readable change
descriptions, and excludes login success/failure activities. It differs from
project Audit Log: it includes actions by or affecting the selected user.

## Audit Log

**Abstract:** a project-scoped investigation trail for recorded user activities.

Columns, in order:
**Username | Date and time | User activity | Record | Details | View**.

- Newest first, with timestamp/ID ordering.
- Search and date/time range filter; 10 rows by default, then 20, 50, 100.
- Select the eye icon in the View column to open readable recorded details in a popup.
- Visits such as "Visited Inventory" and exports such as "Exported report from
  Inventory (export requested)" are recorded.
- Record identifies the entity type. Internal Audit ID and Reference appear only in the details popup and downloaded report.
- Export prepares all matching records for the selected project, not just one page.

Not every legacy event has detailed before/after values. This is application
activity tracking, not a recording of every click, failed request, or saved PDF.
