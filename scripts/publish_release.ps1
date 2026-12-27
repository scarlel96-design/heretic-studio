param(
  [string]$Tag = "v0.3.1",
  [string]$Repo = "scarlel96-design/heretic-studio"
)

$ErrorActionPreference = "Stop"

if (-not (Get-Command gh -ErrorAction SilentlyContinue)) {
  Write-Error "GitHub CLI (gh) is required. Install from https://cli.github.com/"
  exit 1
}

Write-Host "Publishing $Tag to $Repo..."
gh release create $Tag `
  --repo $Repo `
  --title "Heretic Studio $Tag" `
  --notes-file RELEASE_NOTES.md `
  SHA256SUMS.txt

Write-Host "Done: https://github.com/$Repo/releases/tag/$Tag"
