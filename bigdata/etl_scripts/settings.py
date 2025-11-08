
import os
from os.path import dirname, join

from dotenv import load_dotenv

dotenv_path = join(dirname(__file__), '.env')
load_dotenv(dotenv_path)


def database_config():
    DB_HOST = os.environ.get('POSTGRESQL_HOST')
    DB_NAME = os.environ.get('POSTGRESQL_DATABASE')
    DB_USER = os.environ.get('POSTGRESQL_USER')
    DB_PASSWORD = os.environ.get('POSTGRESQL_PASSWORD')
    DB_PORT = os.environ.get('POSTGRESQL_PORT')
    
    db_params_dict = {
        'host': DB_HOST
        , 'database': DB_NAME
        , 'user': DB_USER
        , 'password': DB_PASSWORD
        , 'port': DB_PORT
    }
    return db_params_dict


if __name__ == '__main__':
    print(f"{__file__}")
