# Genera con ElevenLabs lo que falte del guion, lo importa al proyecto y prepara la voz.
# Uso (PowerShell, desde la raíz del proyecto):
#   .\scripts\aplicar-audios-elevenlabs.ps1                 # genera lo pendiente e importa solo lo nuevo
#   .\scripts\aplicar-audios-elevenlabs.ps1 -Solo ordeno-final parejas-final   # prueba corta
#   .\scripts\aplicar-audios-elevenlabs.ps1 -Regenerar -Solo ordeno-final      # repetir una frase
#   .\scripts\aplicar-audios-elevenlabs.ps1 -Reimportar -Solo ordeno-final     # volver a procesar un MP3 ya generado, sin gastar créditos
param(
  [string[]]$Solo,
  [switch]$Regenerar,
  [switch]$Reimportar
)
$ErrorActionPreference = 'Stop'
$env:PYTHONIOENCODING = 'utf-8'
Set-Location (Split-Path $PSScriptRoot -Parent)

$py = '.\.venv-audios\Scripts\python.exe'
if (-not (Test-Path $py)) { throw "No existe $py. Crea el entorno: python -m venv .venv-audios ; .\.venv-audios\Scripts\python.exe -m pip install -r scripts/requirements-audios.txt" }

# 1) Generar los MP3 que falten (lo ya generado se salta, no gasta créditos).
$gen = @('scripts/generar-audios-elevenlabs.py')
if ($Regenerar) { $gen += '--regenerar' }
if ($Solo) { $gen += '--solo'; $gen += $Solo }
if (-not $Reimportar) {
  & $py @gen
  if ($LASTEXITCODE -ne 0) { throw 'Falló la generación con ElevenLabs.' }
}

# 2) Importar solo los MP3 que todavía no están en originales/ (o los pedidos con -Solo).
$originales = 'frontend/assets/audio/grabaciones/originales'
$mp3 = Get-ChildItem 'audios-nuevos/elevenlabs' -Filter *.mp3
if ($Solo) { $mp3 = $mp3 | Where-Object { $Solo -contains $_.BaseName } }
elseif (-not ($Regenerar -or $Reimportar)) { $mp3 = $mp3 | Where-Object { -not (Test-Path (Join-Path $originales $_.Name)) } }
$nombres = @($mp3 | ForEach-Object Name)
if ($nombres.Count -eq 0) { Write-Host 'No hay audios nuevos que importar.'; exit 0 }
Write-Host "Importando $($nombres.Count) audios..."
& $py scripts/importar-grabaciones.py audios-nuevos/elevenlabs --complementar --archivos @nombres
if ($LASTEXITCODE -ne 0) { throw 'Falló la importación.' }

# 3) Preparar la voz (parte siempre de los WAV originales, no acumula efectos).
& $py scripts/aplicar-voz-grave.py
if ($LASTEXITCODE -ne 0) { throw 'Falló la preparación de la voz.' }

Write-Host "`nListo. Revisa con: git status   y prueba la app con: npm run desktop"
