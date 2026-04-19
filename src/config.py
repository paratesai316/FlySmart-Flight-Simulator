import os
from dotenv import load_dotenv

# Load environment variables from .env file
# This will look for .env in the same directory as Main.py usually, or up the tree.
# We explicitly specify the path to the root directory's .env file.
root_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
env_path = os.path.join(root_dir, '.env')
load_dotenv(dotenv_path=env_path)

DB_HOST = os.environ.get("DB_HOST", "localhost")
DB_USER = os.environ.get("DB_USER", "root")
DB_PASSWORD = os.environ.get("DB_PASSWORD", "")
DB_NAME = os.environ.get("DB_NAME", "flight_system")
DB_PORT = int(os.environ.get("DB_PORT", 3306))

SECRET_KEY = os.environ.get("SECRET_KEY", "intelligent_flight_db_system_secret")
DEBUG_MODE = os.environ.get("DEBUG_MODE", "True").lower() in ["true", "1", "yes"]

INGEST_ALL_ROUTES = os.environ.get("INGEST_ALL_ROUTES", "True").lower() in ["true", "1", "yes"]
MAX_ROUTES_TO_INGEST = int(os.environ.get("MAX_ROUTES_TO_INGEST", 5000))
ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD")
