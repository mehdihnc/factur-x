param(
  [string]$csv      = "data\orders_demo.csv",
  [string]$template = "pdf\invoice_template_pdfa.pdf",
  [string]$outdir   = "pdf\out",
  [string]$journal  = "audit\journal.csv"
)

$ErrorActionPreference = "Stop"
New-Item -ItemType Directory -Force -Path $outdir, "audit" | Out-Null

# veraPDF
$vera = "$env:USERPROFILE\verapdf\verapdf.bat"
if (!(Test-Path $vera)) { throw "veraPDF introuvable: $vera" }
$env:Path += ';' + $env:USERPROFILE + '\verapdf'

# Python du venv + script
$py = ".\.venv\Scripts\python.exe"
if (!(Test-Path $py)) { throw "Python venv introuvable: $py" }
$gen = ".\scripts\generate_fx.py"
if (!(Test-Path $gen)) { throw "Script de gÃ©nÃ©ration introuvable: $gen" }

# CSV
if (!(Test-Path $csv)) { throw "CSV introuvable: $csv" }
$rows = Import-Csv -Path $csv
if (-not $rows) { throw "CSV vide." }

# Journal (crÃ©ation si absent)
if (-not (Test-Path $journal)) {
  "invoice_id,statut,motif,horodatage,retries,pdf_url" | Out-File -Encoding utf8 $journal
}

$ok=0; $ko=0
for ($i=0; $i -lt $rows.Count; $i++) {
  $row = $rows[$i]
  $id  = ($row.invoice_id) -as [string]
  if ([string]::IsNullOrWhiteSpace($id)) {
    Write-Warning ("Ligne {0}: invoice_id vide, on saute." -f ($i+1))
    continue
  }

  Write-Host ("---- {0} (row {1}) ----" -f $id, ($i+1))

    try {
    # 1) Générer (écrase si existait)
    $pdf = Join-Path $outdir ("{0}.pdf" -f $id)
    if (Test-Path $pdf) { Remove-Item $pdf -Force }

    & $py $gen --csv $csv --row ($i+1) --pdf $template --outdir $outdir | Write-Host

    if (!(Test-Path $pdf)) { throw "PDF non généré: $pdf" }

    # 2) Valider veraPDF
    $result = & $vera --format text $pdf
    $report = "audit\verapdf_{0}.txt" -f $id
    $result | Out-File -Encoding utf8 $report

    # PASS si 'isCompliant = true' OU une ligne qui commence par 'PASS'
    $pass = ($result -match 'isCompliant\s*=\s*true') -or ($result -match '^\s*PASS\b')

    # 3) Journal
    if ($pass) { $statut="OK"; $motif=""; $ok++ } else { $statut="ERREUR"; $motif="veraPDF non conforme"; $ko++ }
    $ts = (Get-Date).ToString("s")
    "$id,$statut,$motif,$ts,0,$pdf" | Add-Content -Encoding utf8 $journal

    if ($pass) { Write-Host ("OK -> {0}" -f $pdf) }
    else       { Write-Warning ("NON CONFORME -> voir {0}" -f $report) }
  }

  catch {
    $ko++
    $ts = (Get-Date).ToString("s")
    "$id,ERREUR,$($_.Exception.Message),$ts,0," | Add-Content -Encoding utf8 $journal
    Write-Warning ("ERREUR {0}: {1}" -f $id, $_.Exception.Message)
  }
}

Write-Host ("TerminÃ©. OK={0}  KO={1}. Journal: {2}" -f $ok,$ko,$journal)
