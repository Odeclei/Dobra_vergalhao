import bcrypt
import psycopg2
import psycopg2.extras
from psycopg2 import OperationalError


def hash_password(password):
    """Cria um hash da senha usando bcrypt."""
    hashed_password = bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt())
    return hashed_password.decode('utf-8')


def check_password(password, hashed_password):
    """Verifica se a senha digitada corresponde ao hash."""
    return bcrypt.checkpw(password.encode('utf-8'), hashed_password.encode('utf-8'))


def add_user(conn, user_data):
    """Adiciona um novo usuário ao banco de dados."""

    if not isinstance(user_data, dict):
        raise TypeError("user_data deve ser um dicionário.")

    required_keys = [
        "username",
        "password_hash",
        "first_name",
        "last_name",
        "permissao"
    ]

    if not all(key in user_data for key in required_keys):
        raise ValueError(
            f"Dicionário 'user_data' incompleto. Chaves requeridas: {required_keys}")

    try:
        with conn.cursor() as cursor:
            query = """INSERT INTO Usuarios 
            (username, password_hash, first_name, last_name, is_active, permissao) 
            VALUES (%s, %s, %s, %s, %s, %s);"""
            cursor.execute(
                query,
                (
                    user_data["username"],
                    user_data["password_hash"],
                    user_data["first_name"],
                    user_data["last_name"],
                    user_data["is_active"],
                    user_data["permissao"]
                )
            )
            conn.commit()
            return True
    except psycopg2.Error as e:
        print(f"Erro ao adicionar usuário '{user_data['username']}': {e}")
        return False


def get_user_by_username(conn, username):
    """
    Busca um usuário no banco de dados e retorna seus dados.
    Usa um DictCursor para facilitar o acesso aos dados por nome.
    """
    sql = "SELECT * FROM Usuarios WHERE username = %s;"
    try:
        # Usando DictCursor para retornar os resultados como um dicionário
        with conn.cursor(cursor_factory=psycopg2.extras.DictCursor) as cursor:
            cursor.execute(sql, (username,))
            user_data = cursor.fetchone()
            return user_data
    except psycopg2.Error as e:
        print(f"Erro ao buscar usuário: {e}")
        return None


def authenticate_user(conn, username, password):
    """
    Autentica um usuário e retorna um dicionário com seus dados completos.
    """
    user = get_user_by_username(conn, username)
    if user and check_password(password, user['password_hash']):
        print(f"Usuário '{username}' autenticado com sucesso.")
        return user  # Retorna o dicionário completo
    return None
