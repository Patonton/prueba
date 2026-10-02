import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(dotenv_path=BASE_DIR / ".env")

class config:
    #variables de entorno para conexiones y servicios
    APP_KEY = os.getenv("APP_KEY")

    DB_HOST = os.getenv("MYSQL_HOST")

    DB_USER = os.getenv("MYSQL_USER")

    DB_PASSWORD = os.getenv("MYSQL_PASS")

    

    