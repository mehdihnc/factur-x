param(
  [string]$template = "pdf\invoice_template_pdfa.pdf",
  [string]$xml      = "xml\factur-x.xml",
  [string]$outdir   = "pdf",
  [string]$invoice  = $(Get-Date -Format "'INV-'yyyyMMdd-HHmmss"),
  [string]$journal  = "audit\journal.csv"
)

$ErrorActionPreference = "Stop"
New-Item -ItemType Directory -Force -Path $outdir, "audit" | Out-Null

# 1) Génération
$out = Join-Path $outdir "$invoice.pdf"
if (Test-Path $out) { Remove-Item $out -Force }
.\.venv\Scripts\facturx-pdfgen.exe $template $xml $out | Write-Host

# 2) Validation (veraPDF) — capture sortie -> fichier (évite -o et les problèmes d'accents)
$vera   = "$env:USERPROFILE\verapdf\verapdf.bat"
$report = "audit\verapdf_report.txt"
$result = & $vera --format text $out
$result | Out-File -Encoding utf8 $report

# 3) Journal CSV
if (-not (Test-Path $journal)) {
  "invoice_id,statut,motif,horodatage,retries,pdf_url" | Out-File -Encoding utf8 $journal
}
# PowerShell 5.1 n'a pas l'opérateur ternaire
$pass = ($result -match 'isCompliant\s*=\s*true')
if ($pass) { $statut = "OK";      $motif = "" }
else       { $statut = "ERREUR";  $motif = "veraPDF non conforme" }

$ts = (Get-Date).ToString("s")
"$invoice,$statut,$motif,$ts,0,$out" | Add-Content -Encoding utf8 $journal

if ($pass) { Write-Host "OK -> $out (PDF/A-3 conforme)"; exit 0 }
else       { Write-Error "Non conforme. Voir $report";   exit 1 }
