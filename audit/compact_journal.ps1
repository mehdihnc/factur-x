param(
  [string]$in  = "audit\journal.csv",
  [string]$out = "audit\journal_latest.csv"
)
$rows   = Import-Csv $in | Sort-Object invoice_id, horodatage
$latest = $rows | Group-Object invoice_id | ForEach-Object { $_.Group | Select-Object -Last 1 }
$latest | Export-Csv -NoTypeInformation -Encoding UTF8 $out
Write-Host "OK -> $out"
