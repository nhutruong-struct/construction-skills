# Optional Excel desktop smoke test. Only disposable copies of public examples.
param([ValidateSet("link", "handover")][string]$Kit = "link", [switch]$A4)
$ErrorActionPreference = "Stop"
$root = Split-Path $PSScriptRoot -Parent
$config = @{
    link = @{ Source = 'examples/link/review.xlsx'; Sheets = 4 }
    handover = @{ Source = 'examples/handover/review.xlsx'; Sheets = 8 }
}[$Kit]
$out = New-Item -ItemType Directory -Path (Join-Path $root ('.qa/print-' + [guid]::NewGuid().ToString('N')))
$out.FullName
$copy = Join-Path $out.FullName "$Kit.xlsx"
Copy-Item -LiteralPath (Join-Path $root $config.Source) -Destination $copy
$excel = New-Object -ComObject Excel.Application
if ($excel.Visible -or $excel.Workbooks.Count -ne 0) { throw 'Expected a new empty instance' }
try {
    $excel.DisplayAlerts = $false
    $excel.EnableEvents = $false
    $excel.AutomationSecurity = 3
    "Excel $($excel.Version) build $($excel.Build)"
    $book = $excel.Workbooks.Open($copy, 0, $true)
    try {
        if ($book.FullName -ne $copy -or !$book.ReadOnly -or $book.Worksheets.Count -ne $config.Sheets) {
            throw "Unexpected workbook"
        }
        foreach ($sheet in $book.Worksheets) {
            # Optional sheet-local setting on the unsaved copy only. Leave printer and Excel preferences alone.
            $initialPaper = $sheet.PageSetup.PaperSize
            if ($A4) { $sheet.PageSetup.PaperSize = 9 }
            $area = $sheet.PageSetup.PrintArea
            "$($sheet.Name) paper=$initialPaper->$($sheet.PageSetup.PaperSize) area=$area used=$($sheet.UsedRange.Address()) breaks=$($sheet.HPageBreaks.Count)/$($sheet.VPageBreaks.Count)"
            if (!$area -or $sheet.VPageBreaks.Count -or $sheet.HPageBreaks.Count) {
                throw "Unexpected print area or page breaks"
            }
            foreach ($cell in $sheet.UsedRange.Cells) {
                if ($cell.HasFormula -or $cell.Text -match '^#{3,}$') { throw "Formula or overflow in $($sheet.Name) $($cell.Address())" }
            }
        }
        $book.ExportAsFixedFormat(0, (Join-Path $out.FullName "$Kit.pdf"), 0, $false, $false)
    } finally { $book.Close($false) }
} finally { $excel.Quit() }
