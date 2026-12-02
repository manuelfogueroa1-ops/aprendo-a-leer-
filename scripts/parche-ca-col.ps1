$ErrorActionPreference = 'Stop'
$env:PYTHONIOENCODING = 'utf-8'
Set-Location (Split-Path $PSScriptRoot -Parent)

$py = '.\.venv-audios\Scripts\python.exe'
if (-not (Test-Path $py)) { throw "No existe $py" }

$prueba = 'audios-nuevos\prueba-ca-col'
$destino = 'audios-nuevos\elevenlabs'
$elegidos = @{ 'silaba-ca' = 'ca-*.mp3'; 'silaba-col' = 'col-*.mp3' }

# 1) Copiar el audio elegido de cada silaba como silaba-ca.mp3 / silaba-col.mp3
$nombres = @()
foreach ($etiqueta in $elegidos.Keys) {
  $f = @(Get-ChildItem $prueba -Filter $elegidos[$etiqueta])
  if ($f.Count -ne 1) { throw "Se esperaba 1 archivo '$($elegidos[$etiqueta])' en $prueba y hay $($f.Count)." }
  Copy-Item $f[0].FullName (Join-Path $destino "$etiqueta.mp3") -Force
  $nombres += "$etiqueta.mp3"
  Write-Host "  $($f[0].Name) -> $etiqueta.mp3"
}

# 2) Importar y preparar la voz (igual que aplicar-audios-elevenlabs.ps1, sin gastar creditos)
& $py scripts/importar-grabaciones.py audios-nuevos/elevenlabs --complementar --archivos @nombres
if ($LASTEXITCODE -ne 0) { throw 'Fallo la importacion.' }
& $py scripts/aplicar-voz-grave.py
if ($LASTEXITCODE -ne 0) { throw 'Fallo la preparacion de la voz.' }

# 3) Hook de un solo uso: al hacer commit borra el parche y los archivos de prueba, y luego se borra a si mismo
$hook = Join-Path (git rev-parse --git-path hooks) 'pre-commit'
if (Test-Path $hook) {
  Write-Warning "Ya existe $hook y no lo toco. Borra a mano scripts/parche-ca-col.ps1, scripts/prueba-ca-col.json y audios-nuevos/prueba-ca-col despues del commit."
} else {
  $lineas = @(
    '#!/bin/sh',
    'git rm -r -q -f --cached --ignore-unmatch scripts/parche-ca-col.ps1 scripts/prueba-ca-col.json audios-nuevos/prueba-ca-col',
    'rm -rf scripts/parche-ca-col.ps1 scripts/prueba-ca-col.json audios-nuevos/prueba-ca-col',
    'rm -f "$0"',
    'exit 0'
  )
  [System.IO.File]::WriteAllText($hook, ($lineas -join "`n") + "`n", (New-Object System.Text.UTF8Encoding $false))
  Write-Host 'Listo: el parche se borrara solo en el proximo commit.'
}
