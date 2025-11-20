
import psycopg2
import psycopg2.extras
from psycopg2 import OperationalError, errors
from config_manager import load_db_config


def create_tables(connection):
    """
    Cria as tabelas do banco de dados.
    """
    if connection is None:
        raise ValueError("connection cannot be None")

    cursor = connection.cursor()
    success = False
    try:
        commands = (
            """
            CREATE TABLE Bobinas (
                id_bobina SERIAL,
                bitola NUMERIC(5, 2) NOT NULL,
                saldo_inicial NUMERIC(10, 2) NOT NULL,
                saldo_atual NUMERIC(10, 2) NOT NULL,
                lote VARCHAR(100) NOT NULL,
                maquina VARCHAR(100) NOT NULL,
                data_alimentacao TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
                ativo VARCHAR(100) NOT NULL
            )
            """,
            """
            CREATE TABLE Programas (
                id_programa SERIAL PRIMARY KEY,
                nome_programa VARCHAR(255) NOT NULL,
                bitola_mm NUMERIC(5, 2) NOT NULL,
                tipo_estribo VARCHAR(100) NOT NULL,
                raio NUMERIC(5, 2) NOT NULL,
                cons_padrao INTEGER NOT NULL,
                data_criacao TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
            )
            """,
            """
            CREATE TABLE OrdemProducao (
                id_ordem SERIAL,
                nr_pedido varchar(100) UNIQUE NOT NULL,
                cliente varchar(255) NOT NULL,
                solicitante varchar(255) NOT NULL,
                prioridade TEXT NOT NULL,
                id_programa INTEGER NOT NULL,
                qtde_pedido INTEGER NOT NULL,
                qtde_produzida INTEGER NOT NULL,
                id_sequencia NUMERIC(10, 5) NOT NULL,
                status TEXT NOT NULL,
                data_criacao TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (id_programa) REFERENCES Programas (id_programa) ON DELETE CASCADE
            )
            """,
            """
            CREATE TABLE SequenciaOperacoes (
                id_operacao SERIAL PRIMARY KEY,
                id_programa INTEGER NOT NULL,
                ordem INTEGER NOT NULL,
                comprimento INTEGER NOT NULL,
                velocidade_i INTEGER NOT NULL,
                angulo NUMERIC(5, 2),
                correcao INTEGER,
                velocidade_a INTEGER,
                FOREIGN KEY (id_programa) REFERENCES Programas (id_programa) ON DELETE CASCADE
            )
            """,
            """
            CREATE TABLE RegistrosProducao (
                id_registro SERIAL PRIMARY KEY,
                id_programa INTEGER NOT NULL,
                id_ordem INTEGER NOT NULL,
                data_producao TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
                quantidade_produzida INTEGER NOT NULL,
                consumo_total_m NUMERIC(10, 2) NOT NULL,
                FOREIGN KEY (id_programa) REFERENCES Programas (id_programa) ON DELETE CASCADE
                FOREIGN KEY (id_ordem) REFERENCES OrdemProducao (id_ordem) ON DELETE CASCADE
            )
            """,
            """
            CREATE TABLE Usuarios (
                id_usuario SERIAL PRIMARY KEY,
                username VARCHAR(50) UNIQUE NOT NULL,
                password_hash VARCHAR(255) NOT NULL,
                first_name VARCHAR(50) NOT NULL,
                last_name VARCHAR(50) NOT NULL,
                is_active BOOLEAN NOT NULL,
                permissao VARCHAR(50) NOT NULL CHECK (permissao IN ('Admin', 'Operador'))
            )"""
        )

        for command in commands:
            cursor.execute(command)

        connection.commit()
        print("Tabelas criadas com sucesso!")
        success = True

    except psycopg2.Error as e:
        print(f"Ocorreu um erro ao criar as tabelas: {e}")
        success = False
        return success

    finally:
        if cursor is not None:
            cursor.close()
        return success


def get_report_data(connection, report_type, start_date, end_date):
    if not connection:
        return None
    data = []
    try:
        with connection.cursor(cursor_factory=psycopg2.extras.DictCursor) as cursor:
            if report_type == "producao":
                query = """
                    SELECT
                        r.data_producao,
                        p.nome_programa,
                        p.bitola_mm,
                        r.quantidade_produzida,
                        r.consumo_total_m
                    FROM RegistrosProducao r
                    JOIN Programas p ON r.id_programa = p.id_programa
                    WHERE r.data_producao BETWEEN %s AND %s
                    ORDER BY r.data_producao ASC;
                """
                cursor.execute(query, (start_date, end_date))
                data = [dict(row) for row in cursor.fetchall()]
            elif report_type == "consumo":
                query = """
                    SELECT
                        p.bitola_mm,
                        SUM(r.consumo_total_m) as consumo_total
                    FROM RegistrosProducao r
                    JOIN Programas p ON r.id_programa = p.id_programa
                    WHERE DATE(r.data_producao) BETWEEN %s AND %s
                    GROUP BY p.bitola_mm
                    ORDER BY p.bitola_mm;
                """
                cursor.execute(query, (start_date, end_date))
                data = [dict(row) for row in cursor.fetchall()]

    except psycopg2.Error as e:
        print(f"Erro ao obter dados do relatório: {e}")
        raise e

    return data


def count_users(connection):
    """
    Conta o número de usuários cadastrados na tabela Usuarios.
    Retorna o número de usuários ou 0 em caso de erro.
    """
    if not connection:
        return 0

    sql = "SELECT COUNT(*) FROM Usuarios;"

    try:
        with connection.cursor() as cursor:
            cursor.execute(sql)
            count = cursor.fetchone()[0]
            return count
    except psycopg2.Error as e:
        print(f"Erro ao contar usuários: {e}")
        return 0


def get_ordem_producao_number(connection, nr_ordem_producao):
    """
    Busca uma única Ordem de Produção pelo seu número.

    Retorna:
        - Uma tupla com os dados da OP se encontrada.
        - None se não for encontrada ou se ocorrer um erro.
    """
    if not connection:
        return None
    # A melhor prática é usar um bloco 'with' para o cursor.
    # Ele garante que o cursor seja fechado automaticamente, mesmo se ocorrerem erros.
    try:
        with connection.cursor() as cursor:
            query = "SELECT * FROM OrdemProducao WHERE nr_pedido = %s"

            cursor.execute(query, (nr_ordem_producao,))

            # Use fetchone() para buscar apenas um resultado.
            # Ele retorna a linha como uma tupla (dado1, dado2, ...) ou None se nada for encontrado.
            result = cursor.fetchone()

            return result

    except OperationalError as e:
        # A exceção deve ser específica para o seu driver de banco de dados (sqlite3, psycopg2, etc)
        print(f"Ocorreu um erro ao buscar a ordem de produção: {e}")
        return None


def atualiza_sequencia_atual(connection, nr_pedido, sequencia_atual):
    success = False
    if not connection:
        return None

    try:
        with connection.cursor() as cursor:
            query = "UPDATE OrdemProducao SET id_sequencia = %s WHERE nr_pedido = %s"
            cursor.execute(
                query,
                (sequencia_atual, nr_pedido)
            )
            connection.commit()
            success = True
            return success

    except OperationalError as e:
        print(f"Ocorreu um erro ao buscar os programas: {e}")
        success = False
        return success


def get_programs(connection):
    if not connection:
        return None
    programas = []

    try:
        with connection.cursor() as cursor:
            query = "SELECT id_programa, nome_programa FROM Programas"
            cursor.execute(query)
            results = cursor.fetchall()

            for row in results:
                programas.append(
                    {
                        "id_programa": row[0],
                        "nome_programa": row[1],
                    }
                )
            return programas
    except OperationalError as e:
        print(f"Ocorreu um erro ao buscar os programas: {e}")
        return programas


def get_programas_by_id(connection, id_programa):
    if not connection:
        return None
    programas = []
    try:
        with connection.cursor() as cursor:
            query = "SELECT id_programa, nome_programa FROM Programas WHERE id_programa = %s"
            cursor.execute(query, (id_programa,))
            results = cursor.fetchall()

            for row in results:
                programas.append(
                    {
                        "id_programa": row[0],
                        "nome_programa": row[1],
                    }
                )
            return programas
    except OperationalError as e:
        print(f"Ocorreu um erro ao buscar os programas: {e}")
        return programas


def save_op(connection, op_data, user_data):
    cursor = connection.cursor()
    success = False
    user_name = user_data[4]
    sequencia = get_last_sequence(connection)
    if not sequencia:
        sequencia = 0

    nr_pedido = op_data["ordem_producao"]
    cliente = op_data["cliente"]
    solicitante = user_name
    prioridade = op_data["prioridade"]
    id_programa = int(op_data["id_programa"])
    qtde_pedido = op_data["quantidade"]
    qtde_produzida = 0
    id_sequencia = int(sequencia+1)
    status = "Ativo"

    try:
        query = """
            INSERT INTO OrdemProducao(
                nr_pedido, cliente, solicitante, prioridade, id_programa, qtde_pedido, qtde_produzida, id_sequencia, status
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
        """
        cursor.execute(
            query, (
                nr_pedido,
                cliente,
                solicitante,
                prioridade,
                id_programa,
                qtde_pedido,
                qtde_produzida,
                id_sequencia,
                status
            )
        )
        connection.commit()
        success = True
        print("Operação adicionada com sucesso!")
    except OperationalError as e:
        print(f"Ocorreu um erro ao adicionar a operação: {e}")
        success = False
    finally:
        if cursor:
            cursor.close()
        return success


def get_last_sequence(connection):
    cursor = connection.cursor()
    cursor.execute("SELECT MAX(id_sequencia) FROM OrdemProducao")
    last_sequence = cursor.fetchone()[0]
    return last_sequence


def add_program(connection, program_data):
    cursor = connection.cursor()

    nome_programa = program_data["nome_programa"]
    bitola_mm = program_data["bitola_mm"]
    tipo_estribo = program_data["tipo_estribo"]
    raio = program_data["raio"]

    try:
        cursor.execute(
            """
            INSERT INTO Programas (
            nome_programa, bitola_mm, tipo_estribo, raio
            ) VALUES (%s, %s, %s, %s)""",
            (nome_programa, bitola_mm, tipo_estribo, raio)
        )
        connection.commit()
        print("Programa adicionado com sucesso!")
    except OperationalError as e:
        print(f"Ocorreu um erro ao adicionar o programa: {e}")
    finally:
        if cursor:
            cursor.close()


def check_tables_exists(connection):
    if not connection:
        return False
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                'SELECT 1 FROM BOBINAS LIMIT 1;'
            )
        return True
    except errors.UndefinedTable:
        print("Tabelas não existem")
        return False
    except psycopg2.Error as e:
        print(f"Ocorreu um erro ao verificar as tabelas: {e}")
        return False


def add_bobina(connection, bobina_data):
    if not connection:
        return False

    if not bobina_data:
        return False

    cursor = connection.cursor()

    if not cursor:
        return False

    bitola = bobina_data.get("bitola_mm")
    saldo_inicial = bobina_data.get("saldo_inicial")
    saldo_atual = saldo_inicial
    lote = bobina_data.get("lote")
    maquina = bobina_data.get("maquina")
    ativo = bobina_data.get("Status")

    if not all([
        bitola,
        saldo_inicial,
        saldo_atual,
        lote,
        maquina,
        ativo
    ]):
        return False

    try:
        query = """
            INSERT INTO Bobinas (bitola, saldo_inicial, saldo_atual, lote, maquina, ativo)
            VALUES (%s, %s, %s, %s, %s, %s)
        """
        cursor.execute(
            query,
            (bitola, saldo_inicial, saldo_atual, lote, maquina, ativo)
        )
        connection.commit()
        print("Bobina adicionada com sucesso!")
        return True
    except OperationalError as e:
        print(f"Ocorreu um erro ao adicionar a bobina: {e}")
        return False
    finally:
        if cursor:
            cursor.close()


def delete_selected_program(connection, program_id):
    cursor = connection.cursor()
    try:
        query = """
            DELETE FROM Programas
            WHERE id_programa = %s
            """
        cursor.execute(
            query, (program_id,))
        connection.commit()
        print("Programa deletado com sucesso!")
    except OperationalError as e:
        print(f"Ocorreu um erro ao deletar o programa: {e}")
    finally:
        if cursor:
            cursor.close()


def get_all_programs_data(connection):
    """
    Recupera todos os programas e seus dados do banco de dados.
    """
    cursor = connection.cursor()
    try:
        # A query JOIN junta os dados das tabelas Programas e SequenciaOperacoes
        # Agrupamos por id_programa para ter um resumo por programa
        query = """
            SELECT 
                p.id_programa,
                p.nome_programa,
                p.bitola_mm,
                p.tipo_estribo,
                p.raio,
                p.data_criacao
            FROM Programas p
            ORDER BY p.id_programa DESC;
        """
        cursor.execute(query)

        # Recupera todos os resultados
        results = cursor.fetchall()

        # Opcional: converte a lista de tuplas para uma lista de dicionários
        columns = [desc[0] for desc in cursor.description]
        programs_list = [dict(zip(columns, row)) for row in results]

        return programs_list

    except psycopg2.Error as e:
        print(f"Erro ao buscar dados: {e}")
        return []

    finally:
        if cursor:
            cursor.close()


def get_program_by_id(connection, program_id):
    program_data = None
    operations_data = []

    cursor = connection.cursor()

    try:
        # Query 1: Obter os dados do programa principal
        sql_program = """
            SELECT nome_programa, bitola_mm, tipo_estribo, raio
            FROM Programas
            WHERE id_programa = %s;
        """
        cursor.execute(sql_program, (program_id,))
        program_result = cursor.fetchone()

        if program_result:
            # Pega os nomes das colunas e cria o dicionário
            columns = [desc[0] for desc in cursor.description]
            program_data = dict(zip(columns, program_result))

            # Query 2: Obter as operações associadas
            sql_operations = """
                SELECT comprimento, velocidade_i, angulo, correcao, velocidade_a
                FROM SequenciaOperacoes
                WHERE id_programa = %s  
                ORDER BY ordem;
            """
            cursor.execute(sql_operations, (program_id,))

            operations_results = cursor.fetchall()

            for op_row in operations_results:
                operations_data.append({
                    'comprimento': op_row[0],
                    'velocidade_i': op_row[1],
                    'angulo': op_row[2],
                    'correcao': op_row[3],
                    'velocidade_a': op_row[4],
                })

    except psycopg2.Error as e:
        print(f"Erro ao buscar o programa por ID: {e}")
        return None, []

    finally:
        if cursor:
            cursor.close()

    return program_data, operations_data


def save_operations_to_db(connection, program_id, operations_data, cursor=None):
    """
    Salva uma lista de operações no banco de dados.
    A função pode ser chamada dentro de uma transação existente (passando um cursor)
    ou pode gerenciar sua própria transação.

    Args:
        connection: Objeto de conexão com o banco de dados.
        program_id (int): O ID do programa ao qual as operações pertencem.
        operations_data (list): Uma lista de dicionários com os dados das operações.
        cursor: (opcional) Um objeto cursor existente para usar em uma transação maior.

    Returns:
        bool: True se as operações foram salvas com sucesso, False caso contrário.
    """
    if not operations_data:
        print('Nenhum dado de operações foi fornecido.')
        return True

    if not program_id:
        raise ValueError('ID do programa não pode ser nulo')

    if not isinstance(operations_data, list):
        raise ValueError('Dado de operações deve ser uma lista')

    # Verificando se um cursor foi passado como argumento
    use_external_cursor = cursor is not None
    if not use_external_cursor:
        cursor = connection.cursor()

    try:
        sql = """
            INSERT INTO SequenciaOperacoes(
            id_programa, ordem, comprimento, velocidade_i, angulo, correcao, velocidade_a)
            VALUES (%s, %s, %s, %s, %s, %s, %s)
        """

        values_to_insert = []
        for i, op_data in enumerate(operations_data, 1):
            values_to_insert.append((
                program_id,
                i,
                op_data.get('comprimento', 0),
                op_data.get('velocidade_i', 0),
                op_data.get('angulo', 0.0),
                op_data.get('correcao', 0),
                op_data.get('velocidade_a', 0),
            ))

        cursor.executemany(sql, values_to_insert)
        # Se não for uma transação externa, faça o commit aqui.
        if not use_external_cursor:
            connection.commit()
            print('Operações salvas com sucesso!')

        return True

    except Exception as e:
        if not use_external_cursor:
            connection.rollback()
        print(f"Erro ao salvar as operações: {e}")
        return False
    finally:
        if not use_external_cursor and cursor:
            cursor.close()


def program_has_operations(connection, program_id):
    """
    Verifica se um programa já possui operações salvas.
    """
    cursor = connection.cursor()
    try:
        sql = "SELECT COUNT(*) FROM sequenciaOperacoes WHERE id_programa = %s;"
        cursor.execute(sql, (program_id,))
        count = cursor.fetchone()[0]
        return count > 0
    except psycopg2.Error as e:
        print(f"Erro ao verificar operações: {e}")
        return False
    finally:
        if cursor:
            cursor.close()


def overwrite_operations_in_db(connection, program_id, operations_data):
    """
    Deleta as operações existentes e salva as novas para um programa.
    """
    cursor = connection.cursor()
    try:
        with connection.cursor() as cursor:
            sql_delete = "DELETE FROM SequenciaOperacoes WHERE id_programa = %s;"
            cursor.execute(sql_delete, (program_id,))

            success_save = save_operations_to_db(
                connection, program_id, operations_data, cursor=cursor
            )

            if success_save:
                # O commit é feito automaticamente pelo 'with' se tudo der certo
                print(
                    f"Operações para o programa {program_id} sobrescritas com sucesso!")
                return True
            else:
                # Se save_operations_to_db falhar, fazemos um rollback
                # (isso já está implícito no bloco 'with' em caso de exceção)
                return False

    except psycopg2.Error as e:
        # O 'with' já cuida do rollback, mas o print é importante para o log
        print(f"Ocorreu um erro ao sobrescrever as operações: {e}")
        return False


# --- Exemplo de uso ---
def create_tables_base(connection):
    success = False
    conexao = None

    try:
        db_config = load_db_config()
        if not db_config:
            print("Erro: Não foi possível carregar as configurações do banco de dados.")
            return False

        conexao = psycopg2.connect(
            database=db_config['db_name'],
            user=db_config['db_user'],
            password=db_config['db_password'],
            host=db_config['db_host'],
            port=db_config['db_port']
        )
        if conexao:
            success = create_tables(conexao)
    except psycopg2.Error as e:
        print(f"Erro ao criar as tabelas: {e}")
    finally:
        if conexao:
            conexao.close()
    return success
