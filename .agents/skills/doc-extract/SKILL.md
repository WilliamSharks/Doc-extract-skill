---
name: doc-extract
description: Use when extracting structured fields or line items from Excel, Word, or PDF files, combining documents, exporting results, or filling a template. Supports Chinese and other source languages. When the source files and the requested fields, column order, or template are available, deliver once in the same invocation. For clear layouts, briefly check which sheets or pages are readable, then parse the structure directly with the workbench tools. List conflicts, corrections, and ambiguities under "To be checked". Never silently choose a value. Leave missing values blank and never invent data.
---

# Document extraction

Use the current workbench's built-in tools to read, interpret, and write files. Apply the same extraction rules to Chinese and other source languages. You may use temporary helper scripts in the workbench. Do not connect an external extraction engine. A script pipeline is optional. Only create extra files, such as a sidecar JSON file, if the user explicitly requests them.

Never ask the user to paste keys or access tokens into chat. Do not read or use tokens for external products. Do not claim an accuracy rate you have not measured or promise a specific completion time.

## Six-step procedure

When the user supplies the source files and the fields, column order, or template, work continuously in the same invocation and deliver everything at once. Do not ask the user to confirm individual items along the way. Do not stop after each step to ask for approval or narrate the procedure in detail.

Always establish what you can read, cite sources, leave missing values blank, flag uncertain values, and include all four delivery categories. Never skip the pre-delivery spot check. For clearly structured sources with complete instructions, go straight from the brief readability check to extraction. For scans, unclear structures, or disordered layouts, read the full relevant content in step 3. Keep steps 1 and 5 equally limited in both cases.

1. **Confirm what you can read.**

   Only confirm that each file opens and which sheets or pages you can read. Do this internally. Do not ask for permission to read the files. Do not read through all the data at this step.

   For encrypted files, missing pages, illegible scans, or files that will not open, identify the affected file, page, or missing material. Work only from verified content. Interrupt the user only if the source or extraction requirements are missing, or if an unreadable file affects delivery. Deliver what you can verify and explain any remaining obstacle. When the materials are complete, proceed directly to extraction and template filling without an extra full read or a pause to describe the check.

2. **Define the extraction requirements before filling any fields.**

   Use the request and template to identify column names and order, data types, units, required fields, and `{field_name}` placeholders. Distinguish single values from repeating line items. Preserve the hierarchy of multilevel headers.

   Use the supplied fields or template as given. Do not rename or reorder columns or ask the user to reconfirm them. When the structure and requirements are clear, apply them as you extract. Skip any lengthy preamble or separate read-through.

3. **Cite the source for every value. Never invent data.**

   When the materials are complete and the structure is clear, parse the structure directly with the workbench tools. Read values by worksheet, table, field label, or cell and write the result in one pass. Reading structured data counts as reading the source. Read the source during this step and cite evidence for every value you enter. Never fill a field without reading the source. For each result, record a page number, paragraph, or sheet name and row number that locates the evidence.

   For unclear structures, scans, or irregular layouts, cover the entire relevant range.

   - In Excel, read the relevant worksheets, headers, units, and all data rows.
   - In Word, read the body text and tables in document order.
   - In PDFs, read text and tables page by page. Use the workbench's available recognition tools to check scanned pages.

   Map equivalent column names only when their meanings clearly match. Preserve leading zeros in identifiers, monetary units, and original values. Normalize dates, units, or formats only when the interpretation is certain. Leave missing values blank. Never guess, even for required fields.

   Look for handwritten changes and labels such as `修正值` ("corrected value") in Chinese documents. When a printed value appears alongside a correction, record every value you see and its source under **To be checked**. Do the same for conflicting values or ambiguous meanings. Explain the issue and leave the disputed field blank. Never silently choose a value.

   Check as you extract. Record sources, identify conflicts, and decide which fields to leave blank during the same pass. Do not compare the entire result with the source again after extraction.

4. **Extract each document before combining results.**

   For one document, use `fields` for single values or `columns` and `rows` for line items. For batches, keep each result tied to its file, then merge in the template or agreed column order. If a single structured pass already preserves file attribution, do not reread each document. Keep the line items even when totals are available. Do not merge apparent duplicates without sufficient evidence.

5. **Spot-check before delivery.**

   Perform this check internally without asking for approval to deliver. Do not reread the source before delivery. Do not go through the output table or the entire result row by row again.

   If there is an output file, only spot-check the row count, key cells, and conflicts already flagged. Do not check every field that should be filled. Do not review the whole table. If you find a discrepancy, return only to the relevant source location to correct it. Never reread the entire source for this check.

   For an export, use the available file tools to create a new file in template column order. Apply the limited spot check before handing it over. If only chat is available, provide a copyable table or JSON. State whether you actually created a file.

6. **Report the results and their limits.**

   Always include all four categories in the delivery checklist.

   | Category | What to report |
   | --- | --- |
   | **Extracted** | Each value and where it appears in the source. |
   | **Left blank** | Which fields lack a source value and why they are blank. |
   | **To be checked** | Every observed alternative, its source, the reason for uncertainty, and what needs confirmation. |
   | **Could not be read** | The affected files or pages and why they were unreadable. |

   List all corrections, conflicts, and ambiguities under **To be checked**. Never silently choose a value. Do not present unread content as fact or claim to have used an external engine. Deliver the completed results with the four categories and the reasons for each unresolved item. Do not delay the entire delivery to ask about individual items.

## Minimal usage example (fictional)

> Extract the document number, recipient, and piece count from `SampleReceipt.pdf`. Return one row in that column order and cite the source.

Page 1 is readable and clearly structured. Page 2 is too blurry to read. Confirm that scope briefly, then extract directly from page 1 and deliver the row and checklist together. Skip any separate read-through.

| Document number | Recipient | Piece count |
| --- | --- | --- |
| S-007 | | |

- **Extracted** — The header on page 1 gives the document number as `S-007`.
- **Left blank** — The recipient field on page 1 is empty.
- **To be checked** — The piece count on page 1 shows a printed `2` and a handwritten `3`. Confirm which count applies. Leave the cell blank until confirmed. Treat a value marked as a correction the same way.
- **Could not be read** — The writing on page 2 is too blurry to decipher.

## Notes on filling a template

- Use the supplied template or `{field_name}` placeholders. Preserve column names and order.
- Read the source before filling any field. Leave missing values blank and never infer a replacement.
- If a correction appears alongside a printed value or any values conflict, list all alternatives under **To be checked**. Never silently choose a value.
- For an output file, only spot-check the row count, key cells, and conflicts already flagged. Do not check every target field or review the whole table.
- If only chat is available, provide a copyable table or JSON and say "No file was generated."
