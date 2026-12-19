from pathlib import Path
import os

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
DEFAULT_DATASET = "noria-cg-202611"
MAX_ROWS = 20000
MAX_COLUMNS = 100
MAX_CELL = 5000
MAX_UPLOAD = 5 * 1024 * 1024
DB_URL = os.getenv("DATABASE_URL", "")
DB_PATH = Path(os.getenv("NORIA_DB_PATH", str(ROOT / "instance" / "noria.sqlite3")))
STAGES = (
    "novo",
    "pesquisa",
    "qualificado",
    "contatado",
    "reuniao",
    "proposta",
    "ganho",
    "perdido",
    "nao_contatar",
)
