[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [ValidateSet("create", "use", "update")]
    [string]$ProjectAction,

    [Parameter(Mandatory = $true)]
    [string]$AdminEmail,

    [Parameter(Mandatory = $true)]
    [string]$ProjectId
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"
$PSNativeCommandUseErrorActionPreference = $true

$gamExecutable = (Get-Command "gam" -ErrorAction Stop).Source
$projectActionArgs = @{
    create = @("create", "project", "admin", $AdminEmail, "project", $ProjectId)
    use    = @("use", "project", "admin", $AdminEmail, "project", $ProjectId)
    update = @("update", "project", "admin", $AdminEmail, $ProjectId)
}[$ProjectAction]

Write-Host "== GAM setup =="
Write-Host "GAM executable: $gamExecutable"
Write-Host "Project action: $ProjectAction"
Write-Host "Admin email: $AdminEmail"
Write-Host "Project ID: $ProjectId"
Write-Host ""

Write-Host "Running: $gamExecutable $($projectActionArgs -join ' ')"
& $gamExecutable @projectActionArgs

Write-Host ""
Write-Host "Running: $gamExecutable update project admin $AdminEmail current"
& $gamExecutable update project admin $AdminEmail current

Write-Host ""
Write-Host "Running: $gamExecutable version"
& $gamExecutable version
