import configparser
import os


def load_db_config(filename='config.ini'):
    """
    Carrega as configurações do banco de dados de um arquivo INI.

    Args:
        filename (str): O nome do arquivo de configuração.

    Returns:
        dict: Um dicionário com as configurações do banco de dados, ou None se houver um erro.
    """
    if not os.path.exists(filename):
        print(
            f"Erro: O arquivo de configuração '{filename}' não foi encontrado.")
        return None

    parser = configparser.ConfigParser()
    parser.read(filename)

    db_config = {}
    if parser.has_section('database'):
        items = parser.items('database')
        for item in items:
            key, value = item
            db_config[key] = value
        return db_config
    else:
        print(
            "Erro: A seção [database] não foi encontrada no arquivo de configuração.")
        return None
