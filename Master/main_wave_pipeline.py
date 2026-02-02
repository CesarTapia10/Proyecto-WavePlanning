# run_all.py
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

def run(script):
    print(f" Ejecutando: {script}")
    subprocess.run([sys.executable, script])
    print(f" Completado: {script}\n")

# Paso 1: Secuencial
print("="*80)
print("FASE 1: DO + Stock")
run("Scripts/Wave_DO+Stock.py")

print("="*80)
print("FASE 2: Warehouse")
run("Scripts/warehouse_capabilities.py")

# Paso 2: Paralelo - Waves
print("="*80)
print("FASE 3: Waves (Paralelo)")
waves = [
    "Scripts/Wave_Prueba180.py",
    "Scripts/Wave_PruebaSD.py",
    "Scripts/Wave_PruebaND.py",
    "Scripts/Wave_clusterND.py",
    "Scripts/Wave_clusterSD.py"
]

with ThreadPoolExecutor(max_workers=5) as executor:
    executor.map(run, waves)

# Paso 3: Paralelo - Bots
print("="*80)
print("FASE 4: Bots (Paralelo)")
bots = [
    "BOT/ArchivoTeams.py",
    "BOT/ArchivoTeams180.py",
    "BOT/ArchivoTeamsSD.py"
]

with ThreadPoolExecutor(max_workers=3) as executor:
    executor.map(run, bots)

print("="*100)
print("¡Pipeline completado!")