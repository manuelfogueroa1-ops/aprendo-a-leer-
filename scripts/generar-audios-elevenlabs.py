"""Genera clips con ElevenLabs a partir de audios-elevenlabs.json (una sola vez, sin internet después).

Solo usa la biblioteca estándar de Python. La clave se lee de ELEVENLABS_API_KEY
(variable de entorno o archivo .env en la raíz). Nunca la subas a Git.

Uso (PowerShell, desde la raíz del proyecto):
  python scripts/generar-audios-elevenlabs.py --solo silaba-pa silaba-me     # prueba corta
  python scripts/generar-audios-elevenlabs.py                                # todo lo que falte
  python scripts/generar-audios-elevenlabs.py --regenerar --solo silaba-pa   # repetir uno

Por defecto usa la voz «Moises» (acento chileno) y el modelo eleven_v4, el mismo de la prueba.
Los MP3 quedan en audios-nuevos/elevenlabs/ con el nombre de la etiqueta (silaba-pa.mp3),
que es lo que espera importar-grabaciones.py. Lo ya generado se salta, así que se puede
repetir el comando sin gastar créditos de nuevo.
"""
import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
API = 'https://api.elevenlabs.io/v1'
VOZ_MOISES = 'r3DogtUH3ItqRGBpwZ9x'
# Estos modelos no aceptan velocidad ni los ajustes de estabilidad habituales: se usan sus valores por defecto.
MODELOS_SIN_AJUSTES = ('eleven_v3', 'eleven_v4')

parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
parser.add_argument('--listar-voces', action='store_true', help='Muestra las voces disponibles (nombre, id, acento).')
parser.add_argument('--voz', default=VOZ_MOISES, help='ID de la voz (por defecto, Moises).')
parser.add_argument('--lista', type=Path, default=ROOT / 'scripts/audios-elevenlabs.json')
parser.add_argument('--salida', type=Path, default=ROOT / 'audios-nuevos/elevenlabs')
parser.add_argument('--modelo', default='eleven_v4', help='Modelo de ElevenLabs.')
parser.add_argument('--estabilidad', type=float, default=0.6, help='Solo para modelos antiguos (multilingual_v2, flash, turbo).')
parser.add_argument('--velocidad', type=float, default=0.9, help='Solo para modelos antiguos; 1.0 es normal.')
parser.add_argument('--max-caracteres', type=int, default=9000,
                    help='Tope de caracteres a enviar en esta ejecución (el plan gratis trae 10.000 créditos al mes).')
parser.add_argument('--solo', nargs='+', help='Genera solo estas etiquetas.')
parser.add_argument('--regenerar', action='store_true', help='Vuelve a generar aunque el archivo ya exista.')
args = parser.parse_args()


def leer_clave():
    clave = os.environ.get('ELEVENLABS_API_KEY')
    env = ROOT / '.env'
    if not clave and env.is_file():
        for linea in env.read_text(encoding='utf-8-sig').splitlines():
            if linea.strip().startswith('ELEVENLABS_API_KEY='):
                clave = linea.split('=', 1)[1].strip().strip('"\'')
    if not clave:
        sys.exit('Falta ELEVENLABS_API_KEY (variable de entorno o línea en .env).')
    return clave


def pedir(url, clave, cuerpo=None):
    datos = json.dumps(cuerpo).encode('utf-8') if cuerpo is not None else None
    for intento in range(4):
        peticion = urllib.request.Request(url, data=datos, headers={
            'xi-api-key': clave, 'Content-Type': 'application/json', 'Accept': '*/*'})
        try:
            with urllib.request.urlopen(peticion, timeout=90) as respuesta:
                return respuesta.read()
        except urllib.error.HTTPError as error:
            detalle = error.read().decode('utf-8', 'replace')[:300]
            if error.code == 429 and intento < 3:
                time.sleep(5 * (intento + 1))  # demasiadas peticiones seguidas: espera y reintenta
                continue
            sys.exit(f'ElevenLabs respondió {error.code}: {detalle}')


clave = leer_clave()

if args.listar_voces:
    voces = json.loads(pedir(f'{API}/voices', clave))['voices']
    for voz in sorted(voces, key=lambda v: v['name']):
        etiquetas = voz.get('labels') or {}
        print(f"{voz['name']:<28} {voz['voice_id']}  {etiquetas.get('accent', '')} {etiquetas.get('use_case', '')}")
    sys.exit(0)

lista = json.loads(args.lista.read_text(encoding='utf-8'))
lista = {k: v for k, v in lista.items() if not k.startswith('_')}
if args.solo:
    desconocidas = [k for k in args.solo if k not in lista]
    if desconocidas:
        sys.exit(f'Etiquetas que no están en {args.lista.name}: {desconocidas}')
    lista = {k: lista[k] for k in args.solo}

args.salida.mkdir(parents=True, exist_ok=True)
pendientes = {k: v for k, v in lista.items() if args.regenerar or not (args.salida / f'{k}.mp3').exists()}
entradas = {k: (v if isinstance(v, dict) else {'texto': v}) for k, v in pendientes.items()}
total = sum(len(e['texto']) for e in entradas.values())
print(f'{len(entradas)} clips por generar, {total} caracteres (tope {args.max_caracteres}).')
if total > args.max_caracteres:
    sys.exit('Se pasa del tope. Usa --solo para hacerlo por partes o sube --max-caracteres si tienes créditos.')

for etiqueta, entrada in entradas.items():
    cuerpo = {'text': entrada['texto'], 'model_id': args.modelo}
    if args.modelo not in MODELOS_SIN_AJUSTES:
        cuerpo['voice_settings'] = {
            'stability': entrada.get('estabilidad', args.estabilidad),
            'similarity_boost': 0.75,
            'speed': entrada.get('velocidad', args.velocidad),
        }
    audio = pedir(f'{API}/text-to-speech/{urllib.parse.quote(args.voz)}?output_format=mp3_44100_128', clave, cuerpo)
    (args.salida / f'{etiqueta}.mp3').write_bytes(audio)
    print(f'  ok {etiqueta}  «{entrada["texto"]}»')
    time.sleep(0.4)

print(f'\nListo. Archivos en {args.salida}')
print('Para integrarlos (hazlo en una rama de Git: reemplaza los WAV de esas etiquetas):')
print('  $f = Get-ChildItem audios-nuevos/elevenlabs -Filter *.mp3 | ForEach-Object Name')
print('  python scripts/importar-grabaciones.py audios-nuevos/elevenlabs --complementar --archivos $f')
print('  python scripts/aplicar-voz-grave.py')
print('(usa el Python del entorno donde instalaste scripts/requirements-audios.txt)')
print('Si usas el plan gratis, menciona a ElevenLabs en los créditos.')
