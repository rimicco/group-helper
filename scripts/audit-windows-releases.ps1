[CmdletBinding()]
param(
    [string]$Repository = $env:GITHUB_REPOSITORY,
    [string[]]$Tags = @('v0.2.0-preview.5', 'v0.2.0-preview.6'),
    [string]$OutputPath = 'windows-release-audit.json'
)

# Inspect existing public-PE metadata only. Never launch, sign or change the binaries.
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
if ($Repository -notmatch '^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$') {
    throw 'Expected a GitHub owner/repository name.'
}
$work = Join-Path ([System.IO.Path]::GetTempPath()) ('telemetrie-release-audit-' + [guid]::NewGuid().ToString('N'))
$null = New-Item -ItemType Directory -Path $work
$results = @()
try {
    foreach ($tag in $Tags) {
        if ($tag -notmatch '^v[0-9]+\.[0-9]+\.[0-9]+-preview\.[0-9]+$') {
            throw 'Unexpected release tag.'
        }
        $download = Join-Path $work $tag
        $null = New-Item -ItemType Directory -Path $download
        & gh release download $tag --repo $Repository --pattern 'telemetrie-helfer-windows-x64.zip' --pattern 'SHA256SUMS.txt' --dir $download
        if ($LASTEXITCODE -ne 0) { throw "Could not download $tag." }
        $zip = Join-Path $download 'telemetrie-helfer-windows-x64.zip'
        $manifest = Get-Content -LiteralPath (Join-Path $download 'SHA256SUMS.txt') -Raw
        if ($manifest -notmatch '^([0-9a-fA-F]{64})[ \t]+telemetrie-helfer-windows-x64\.zip\s*$') {
            throw "Unexpected checksum manifest for $tag."
        }
        $expected = $Matches[1].ToLowerInvariant()
        $actual = (Get-FileHash -LiteralPath $zip -Algorithm SHA256).Hash.ToLowerInvariant()
        if ($actual -ne $expected) { throw "Release ZIP checksum mismatch for $tag." }
        $payload = Join-Path $download 'payload'
        Expand-Archive -LiteralPath $zip -DestinationPath $payload
        foreach ($name in @('Telemetrie Helfer.exe', 'cloudflared.exe')) {
            $path = Join-Path $payload (Join-Path 'Telemetrie Helfer' $name)
            if (-not (Test-Path -LiteralPath $path -PathType Leaf)) {
                throw "Missing $name in $tag."
            }
            $signature = Get-AuthenticodeSignature -LiteralPath $path
            $publisher = if ($null -eq $signature.SignerCertificate) { $null } else { $signature.SignerCertificate.Subject }
            $thumbprint = if ($null -eq $signature.SignerCertificate) { $null } else { $signature.SignerCertificate.Thumbprint }
            $results += [pscustomobject]@{
                tag = $tag
                file = $name
                zip_sha256 = $actual
                file_sha256 = (Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash.ToLowerInvariant()
                authenticode_status = $signature.Status.ToString()
                publisher = $publisher
                certificate_thumbprint = $thumbprint
            }
        }
    }
    $json = ConvertTo-Json -InputObject $results -Depth 4
    [System.IO.File]::WriteAllText((Join-Path (Get-Location) $OutputPath), $json, [System.Text.UTF8Encoding]::new($false))
    Write-Output $json
    if ($env:GITHUB_STEP_SUMMARY) {
        @('## Published file signatures', '', 'Diagnostic results; a successful audit does not mean the programs are signed.', '',
          '| Release | File | Authenticode | Publisher |', '| --- | --- | --- | --- |') | Add-Content -LiteralPath $env:GITHUB_STEP_SUMMARY
        foreach ($result in $results) {
            $publisher = if ($result.publisher) { $result.publisher.Replace('|', '/').Replace("`r", ' ').Replace("`n", ' ') } else { 'None' }
            "| $($result.tag) | $($result.file) | $($result.authenticode_status) | $publisher |" | Add-Content -LiteralPath $env:GITHUB_STEP_SUMMARY
        }
    }
} finally {
    Remove-Item -LiteralPath $work -Recurse -Force
}
