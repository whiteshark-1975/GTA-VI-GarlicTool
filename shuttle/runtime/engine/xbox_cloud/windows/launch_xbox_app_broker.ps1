# Starts native_storage_broker.ps1 inside the Xbox app's package, as the current user (it never asks for elevation).
# Save Garage passes two paths in its own data folder and a random pipe name; none may hold a quote, so the argument
# string below cannot be broken out of.
param([Parameter(Mandatory=$true)][ValidatePattern('^[^"\r\n]+$')][string]$Metadata,
      [Parameter(Mandatory=$true)][ValidatePattern('^[^"\r\n]+$')][string]$Output,
      [Parameter(Mandatory=$true)][ValidatePattern('^XboxSaveTransfer-[0-9a-f]{32}$')][string]$PipeName)
$ErrorActionPreference = 'Stop'
$brokerScript = Join-Path $PSScriptRoot 'native_storage_broker.ps1'
$brokerArguments = '-NoProfile -NonInteractive -ExecutionPolicy Bypass -WindowStyle Hidden -File "' + $brokerScript + '" -Metadata "' + $Metadata + '" -PipeName "' + $PipeName + '" -ReadyFile "' + $Output + '"'
$powershell = Join-Path $env:SystemRoot 'System32/WindowsPowerShell/v1.0/powershell.exe'
Invoke-CommandInDesktopPackage -PackageFamilyName 'Microsoft.GamingApp_8wekyb3d8bbwe' -AppId 'Microsoft.Xbox.App' -Command $powershell -Args $brokerArguments -PreventBreakaway -ErrorAction Stop
