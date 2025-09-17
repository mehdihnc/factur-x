# fx-demo Starter Kit

This kit contains a minimal structure to demonstrate a Factur-X style flow:

- `data/orders_demo.csv` — demo orders (3 cases: VAT 20%, 5.5%, shipping)
- `xml/factur-x.xml` — sample XML payload (for embedding in PDF)
- `pdf/invoice_blank.pdf` — a simple source PDF (not PDF/A-3 yet)
- `audit/journal.csv` — headers for your audit log
- `scripts/` — reserved for future automation scripts

## How to generate a Factur-X PDF (local)

1) Install Python 3.10+ and the library:
```
pip install --upgrade factur-x
```

2) Generate a PDF/A-3 with embedded XML (replace paths if needed):
```
python -m facturx.scripts.facturx_pdfgen pdf/invoice_blank.pdf xml/factur-x.xml pdf/invoice_facturx.pdf
```

3) Validate with VeraPDF (install it on your machine) to check PDF/A-3 conformance:
```
verapdf --format text pdf/invoice_facturx.pdf
```

4) Open the resulting PDF with Adobe Acrobat: you should see the embedded `factur-x.xml` in the Attachments pane.

## Notes
- The provided XML is **for demo** and not guaranteed schema-perfect for EN-16931. For Phase 1, the goal is the end-to-end **chain & audit**, not fiscal completeness.
- Use `audit/journal.csv` as the model for your Google Sheets audit log (columns: invoice_id, statut, motif, horodatage, retries, pdf_url).
- Next: hook this into Make (Webhook -> processing -> Sheets log -> Gmail alert).
