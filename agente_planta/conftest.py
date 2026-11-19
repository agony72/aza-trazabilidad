import sys
from pathlib import Path

# Las pruebas importan agente.py directamente, igual que cuando se ejecuta en la planta.
sys.path.insert(0, str(Path(__file__).resolve().parent))
