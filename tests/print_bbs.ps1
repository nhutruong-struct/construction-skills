# Optional Windows regression. Export only isolated copies of the two public fixtures.
param([switch]$Stock)
$prefix = if ($Stock) { 'bbs-stock' } else { 'bbs' }
$expectedSheets = if ($Stock) { 4 } else { 8 }
$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent
$out = New-Item -ItemType Directory -Path (Join-Path $root ('.qa/print-' + [guid]::NewGuid().ToString('N'))) -Force
$out.FullName
$excel = New-Object -ComObject Excel.Application
if ($excel.Visible -or $excel.Workbooks.Count -ne 0) { throw 'Expected a new empty instance' }
try {
    $excel.DisplayAlerts = $false
    $excel.EnableEvents = $false
    $excel.AutomationSecurity = 3
    "Excel $($excel.Version) build $($excel.Build)"
    foreach ($rev in 'A','B') {
        $copy = Join-Path $out.FullName "$prefix-$rev.xlsx"
        Copy-Item -LiteralPath (Join-Path $root "examples/lots/samples/$prefix-$rev.xlsx") -Destination $copy
        $book = $excel.Workbooks.Open($copy, 0, $true)
        try {
            if ($book.FullName -ne $copy -or !$book.ReadOnly -or $book.Worksheets.Count -ne $expectedSheets) { throw 'Unexpected workbook' }
            $book.ExportAsFixedFormat(0, (Join-Path $out.FullName "$prefix-$rev.pdf"), 0, $false, $false)
            foreach ($s in $book.Worksheets) {
                $charts = $s.ChartObjects().Count
                "$rev $($s.Name) area=$($s.PageSetup.PrintArea) used=$($s.UsedRange.Address()) charts=$charts breaks=$($s.HPageBreaks.Count)/$($s.VPageBreaks.Count)"
                if ($charts -ne $(if ($s.Index -eq 8) { 7 } else { 0 })) { throw 'Unexpected chart count' }
                if (!$s.PageSetup.PrintArea -or $s.VPageBreaks.Count -or
                    $s.HPageBreaks.Count -ne $(if ($s.Index -eq 8) { 3 } else { 0 })) {
                    throw "Unexpected print area or page breaks on $($s.Name)"
                }
            }
        } finally { $book.Close($false) }
    }
} finally { $excel.Quit() }
