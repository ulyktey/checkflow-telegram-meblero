# Feature 18: Project Excel Export and Pagination

## Goal

Let reviewers export parsed project expenses to a clean Excel workbook and keep the project overview usable as the number of projects grows.

## Requirements

- Add a Ukrainian **Експорт** tab.
- Let the reviewer select all projects or any combination of individual projects; show each project's name, creation time, receipt count, and archived state.
- Generate a real `.xlsx` workbook for the selected projects. Include parsed UAH receipts with a known amount, exclude rejected and duplicate image receipts, and include confirmed text-message receipts.
- Workbook sheet **Підсумок** has one row per selected project with creation date, number of included receipts, and total UAH amount, followed by a grand total.
- Workbook sheet **Чеки** lists each included receipt with project, receipt/source identifier, date, amount, source type, document type, payment mark, and source Telegram text.
- Format sheets with clear Ukrainian titles, column headings, currency/date formats, frozen headers, filters, alternating row stripes, and usable column widths.
- Treat Telegram text and project labels as untrusted spreadsheet content; prevent strings from becoming Excel formulas.
- On the project expense overview, display each project's creation date and sort newest-first or oldest-first.
- Provide page sizes of 10, 15, or 20 projects and previous/next pagination with current page and total count.
- Keep archived projects selectable for exports; keep project totals view limited to active projects.

## Acceptance Criteria

1. The Export tab can select all projects, clear all selections, and select or deselect individual projects.
2. Downloading Excel produces a workbook with the two specified worksheets, one summary row per selected project, matching receipt details, and correct UAH subtotals and grand total.
3. A selected project with no parsed receipts appears with zero checks and zero total.
4. Telegram source text that begins with formula-like characters is preserved as text when opened in Excel.
5. Project cards display creation date; changing sort direction produces chronological order.
6. Page-size selection controls 10, 15, or 20 visible projects; pagination navigation and totals match the full list.
7. The UI and workbook labels are in Ukrainian.

## Definition of Done

- API endpoint returns an authenticated `.xlsx` download for selected project IDs.
- React export tab, project sorting, page sizes, and pagination are implemented.
- A database query includes image receipts and text receipts with parsed UAH amounts while omitting rejected/duplicate image receipts.
- Spreadsheet input strings are written safely as text.
- API, worker, and UI container images build successfully.
