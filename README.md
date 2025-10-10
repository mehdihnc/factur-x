# fx-demo Starter Kit

CLI and assets to deliver the "last mile" of Factur-X compliance: embed EN-16931 XML into PDF/A-3, validate with VeraPDF + Schematron, and emit evidence packs ready for audits or downstream integrations.

## Features
- x-cli generate: builds a PDF/A-3 with XML embedded, runs VeraPDF + Schematron, writes reports and a manifest (hashes, timestamps, results) and can package an evidence ZIP.
- x-cli bulk: processes a CSV (invoice_id, pdf, xml by default) to industrialise the workflow in batches.
- Evidence artefacts: PDF, detached XML, VeraPDF report, Schematron SVRL, manifest JSON, optional ZIP bundle.
- Dockerfile ships a reproducible environment (Python, VeraPDF CLI, Saxon HE).

## Requirements
- Python ≥ 3.10 (venv recommended).
- VeraPDF CLI available on PATH, or set VERAPDF_CLI / VERAPDF_HOME.
- Java 11+ plus Saxon HE jar. Provide it via SAXON_JAR, SAXON_HOME, or the --saxon-jar option.
- (Optional) Docker if you prefer the container image.

## Setup
`
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e .
fx-cli --help
`
If the Schematron check warns about Saxon, run with --saxon-jar C:\path\to\saxon-he.jar or export SAXON_JAR once.

## Quick start
Generate a single invoice with the demo template:
`
fx-cli generate pdf/invoice_template_pdfa.pdf xml/factur-x.xml deliver/demo_facturx.pdf \
    --reports-dir deliver/reports \
    --saxon-jar C:\path\to\saxon-he.jar   # optional if auto-detected
`

Process a batch (example CSV provided):
`
fx-cli bulk data/orders_embed.csv --out-dir deliver/bulk_out \
    --saxon-jar C:\path\to\saxon-he.jar   # optional
`
The sample data/orders_embed.csv ships ready for the CLI. To reuse data/orders_demo.csv, add pdf and xml columns or pass --pdf-col / --xml-col flags.

Examine outputs in deliver/ (single) or deliver/bulk_out/ (batch):
- *_facturx.pdf (PDF/A-3 with XML embedded)
- eports/*_verapdf.txt and eports/*_schematron.svrl.xml
- *_manifest.json with SHA-256 hashes and tool results
- Optional *_evidence.zip bundles (PDF, XML, reports, manifest)

## Docker usage
`
docker build -t fx-cli .
docker run --rm -v C:\Freelance\fx-demo-starter-kit\fx-demo:/app fx-cli generate \
    pdf/invoice_template_pdfa.pdf xml/factur-x.xml /app/deliver/demo_facturx.pdf
`
The image already embeds VeraPDF and Saxon HE; mount your workspace to access inputs/outputs.

## Legacy scripts
PowerShell/Python utilities under scripts/legacy/ demonstrate older automation flows (journal CSV, VeraPDF checks). The CLI supersedes them but they remain for reference.