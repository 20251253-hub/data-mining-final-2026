param(
    [string]$InputPath = (Join-Path $PSScriptRoot '../report/final_report.docx'),
    [string]$OutputPath = (Join-Path $PSScriptRoot '../report/final_report.pdf'),
    [string]$HtmlPath = (Join-Path $PSScriptRoot '../report/final_report_print.html'),
    [switch]$UseWord
)

$ErrorActionPreference = 'Stop'
if ($UseWord) { $HtmlPath = '' }
$sourcePath = if ($HtmlPath) { $HtmlPath } else { $InputPath }
$inputFile = (Resolve-Path -LiteralPath $sourcePath).ProviderPath
$outputFile = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($OutputPath)
$expectedExtension = if ($HtmlPath) { '.html' } else { '.docx' }
if ([IO.Path]::GetExtension($inputFile) -ne $expectedExtension -or [IO.Path]::GetExtension($outputFile) -ne '.pdf') {
    throw "Provide a $expectedExtension input and a .pdf output."
}

$outputDirectory = [IO.Path]::GetDirectoryName($outputFile)
[void][IO.Directory]::CreateDirectory($outputDirectory)
$tempPdf = Join-Path $outputDirectory ('.report-' + [guid]::NewGuid().ToString('N') + '.pdf')
$word = $null
$documents = $null
$document = $null
$chromeProfile = $null

try {
    $wordPages = $null
    if ($HtmlPath) {
        $locations = @($env:ProgramFiles, ${env:ProgramFiles(x86)}, $env:ProgramW6432, $env:LOCALAPPDATA)
        $locations = $locations | Where-Object { $_ } | Select-Object -Unique
        $browserCandidates = foreach ($relativePath in @('Google/Chrome/Application/chrome.exe', 'Microsoft/Edge/Application/msedge.exe')) {
            foreach ($location in $locations) {
                Join-Path $location $relativePath
            }
        }
        $browser = $browserCandidates | Where-Object { Test-Path -LiteralPath $_ -PathType Leaf } | Select-Object -First 1
        if (-not $browser) {
            throw 'Install Chrome or Edge in a standard Windows machine or per-user location to print the report PDF.'
        }
        $chromeProfile = [IO.Directory]::CreateDirectory((Join-Path $outputDirectory ('.report-browser-' + [guid]::NewGuid().ToString('N')))).FullName
        $inputUri = ([uri]$inputFile).AbsoluteUri
        $arguments = @(
            '--headless', '--disable-gpu', '--no-first-run', '--no-default-browser-check',
            '--disable-background-networking', '--no-pdf-header-footer', '--timeout=10000',
            ('--user-data-dir="{0}"' -f $chromeProfile), ('--print-to-pdf="{0}"' -f $tempPdf),
            ('"{0}"' -f $inputUri)
        )
        $browserProcess = Start-Process -FilePath $browser -ArgumentList $arguments -WindowStyle Hidden -PassThru
        try {
            # Chromium can take additional time to shut down after writing the PDF.
            if (-not $browserProcess.WaitForExit(75000)) {
                if (-not $browserProcess.HasExited) {
                    $browserProcess.Kill()
                    [void]$browserProcess.WaitForExit(5000)
                }
                throw 'The isolated browser exceeded its 75-second PDF print and exit timeout.'
            }
            if ($browserProcess.ExitCode -ne 0) {
                throw "The isolated browser exited with code $($browserProcess.ExitCode)."
            }
        } finally {
            $browserProcess.Dispose()
        }
        $renderer = [IO.Path]::GetFileNameWithoutExtension($browser) + '-headless-html'
    } else {
        # Word automation creates a separate instance. Never attach to an existing instance.
        $word = New-Object -ComObject Word.Application
        $word.Visible = $false
        $word.DisplayAlerts = 0
        $word.AutomationSecurity = 3
        $documents = $word.Documents
        $document = $documents.Open($inputFile, $false, $true, $false)
        $document.Repaginate()
        $wordPages = $document.ComputeStatistics(2)
        $document.ExportAsFixedFormat($tempPdf, 17, $false)
        $renderer = 'microsoft-word'
    }
    $pages = & python -c 'import sys; from pypdf import PdfReader; print(len(PdfReader(sys.argv[1]).pages))' $tempPdf
    if ($LASTEXITCODE -ne 0 -or $pages -notmatch '^\d+$') {
        throw 'Could not read the PDF page count with pypdf.'
    }
    $pages = [int]$pages
    if ($pages -lt 1 -or (Get-Item -LiteralPath $tempPdf).Length -le 0) {
        throw 'The renderer returned no document pages.'
    }
    if ($null -ne $wordPages -and $wordPages -ne $pages) {
        throw "Word counted $wordPages pages and the exported PDF has $pages pages."
    }
    & python -c 'import os,sys; os.replace(sys.argv[1], sys.argv[2])' $tempPdf $outputFile
    if ($LASTEXITCODE -ne 0) {
        throw 'Could not replace the PDF output.'
    }
    $exportRecord = [ordered]@{
        file = $outputFile
        pages = $pages
        renderer = $renderer
        sha256 = (Get-FileHash -LiteralPath $outputFile -Algorithm SHA256).Hash.ToLowerInvariant()
    }
    $exportJson = $exportRecord | ConvertTo-Json -Compress
    [IO.File]::WriteAllText((Join-Path $outputDirectory 'export_manifest.json'), $exportJson, [Text.UTF8Encoding]::new($false))
    $exportJson
} finally {
    try {
        if ($null -ne $document) {
            $document.Close(0)
        }
    } finally {
        if ($null -ne $document) {
            [void][System.Runtime.InteropServices.Marshal]::FinalReleaseComObject($document)
        }
        if ($null -ne $documents) {
            [void][System.Runtime.InteropServices.Marshal]::FinalReleaseComObject($documents)
        }
        if ($null -ne $word) {
            try {
                $word.Quit(0)
            } finally {
                [void][System.Runtime.InteropServices.Marshal]::FinalReleaseComObject($word)
            }
        }
        if ([IO.File]::Exists($tempPdf)) {
            [IO.File]::Delete($tempPdf)
        }
        if ($null -ne $chromeProfile -and [IO.Directory]::Exists($chromeProfile)) {
            $normalizedProfile = [IO.Path]::GetFullPath($chromeProfile)
            $expectedParent = [IO.Path]::GetFullPath($outputDirectory)
            if ([IO.Path]::GetDirectoryName($normalizedProfile) -eq $expectedParent -and
                [IO.Path]::GetFileName($normalizedProfile) -match '^\.report-browser-[a-f0-9]{32}$') {
                Remove-Item -LiteralPath $normalizedProfile -Recurse -Force -ErrorAction SilentlyContinue
            }
        }
    }
}
