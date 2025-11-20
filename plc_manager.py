import snap7.client as c
from snap7.util import get_bool, set_bool, get_int, set_int, get_real, set_real, get_dword, set_dword
from snap7.type import Areas  # S7WLBit, S7WLByte, S7WLWord, S7WLReal, S7WLDWord
import time
from datetime import datetime

# --- Constantes de Configuração (Mantidas) ---
PLC_IP = '192.168.0.1'
PLC_RACK = 0
PLC_SLOT = 1

# --- Definições de Endereços no PLC (Exemplo) ---
MEM_AREA = Areas.MK
START_BYTE = 0
BIT_LIGA = 0

# Exemplo de endereço de DB para dados de programa (Ajuste conforme o seu PLC)
DB_PROGRAMA = 10
DBX_NOME_PROGRAMA_START = 0  # DB10.DBB0 (String)
DBX_BITOLA_REAL = 100       # DB10.DBD100 (Real/Float)
# DB10.DBW200 (Integer - Comprimento da primeira operação)
DBX_OP_LENGTH_INT = 200
# ... adicione mais endereços conforme necessário ...


class PLCManager:
    """
    Gerencia a conexão e a comunicação com o PLC via Snap7.
    """

    def __init__(self, ip=PLC_IP, rack=PLC_RACK, slot=PLC_SLOT):
        self.plc = c.Client()
        self.ip = ip
        self.rack = rack
        self.slot = slot
        self.connected = False

    def connect(self):
        """Tenta estabelecer a conexão com o PLC."""
        try:
            self.plc.connect(self.ip, self.rack, self.slot)
            self.connected = self.plc.get_connected()
            if self.connected:
                print("✅ PLCManager: Conectado ao PLC com sucesso!")
            else:
                print("❌ PLCManager: Falha na conexão PLC.")
            return self.connected
        except Exception as e:
            print(f"❌ PLCManager: Erro ao conectar ao PLC: {e}")
            self.connected = False
            return False

    def disconnect(self):
        """Fecha a conexão com o PLC."""
        if self.connected:
            self.plc.disconnect()
            self.plc.destroy()
            self.connected = False
            print("Desconectado do PLC.")

    def send_program_data(self, program_data, operations_data):
        """
        Envia os dados completos do programa e das operações para o PLC.

        Args:
            program_data (dict): Dados como nome, bitola, raio.
            operations_data (list): Lista de dicionários com as operações.

        Returns:
            bool: True se o envio for bem-sucedido, False caso contrário.
        """
        if not self.connected:
            print("Erro: Não conectado ao PLC.")
            return False

        try:
            # --- 1. Preparar e Enviar Dados do Programa Principal (Exemplo) ---

            # buffer_bitola = bytearray(4)
            # bitola = float(program_data.get('bitola_mm', 0.0))
            # set_real(buffer_bitola, 0, bitola)
            # self.plc.db_write(DB_PROGRAMA, DBX_BITOLA_REAL, buffer_bitola)

            # --- 2. Preparar e Enviar Dados de Operações (Exemplo) ---

            # Aqui, você precisará iterar sobre operations_data e
            # montar um buffer para o DB de operações no PLC.
            # Este é o principal ponto de integração que você precisa mapear.

            for i, op in enumerate(operations_data):
                # Exemplo: Enviar o comprimento da primeira operação
                if i == 0:
                    comprimento = int(op.get('comprimento', 0))
                    buffer_int = bytearray(2)
                    set_int(buffer_int, 0, comprimento)
                    # O endereço precisa ser mapeado no seu DB:
                    # self.plc.db_write(DB_PROGRAMA, DBX_OP_LENGTH_INT, buffer_int)

                    # Para fins de simulação:
                    print(
                        f"PLCManager: Enviando Comprimento Op {i+1}: {comprimento}")

            # --- 3. Ativar Sinal de "Dados Prontos" (Handshake) ---
            # write_memory(self.plc, START_BYTE, BIT_DADOS_PRONTOS, True)
            print("PLCManager: Dados enviados e 'handshake' ativado.")
            return True

        except Exception as e:
            print(f"PLCManager: Erro durante o envio de dados: {e}")
            return False

    def read_status_motor(self):
        """Lê o status de um bit específico (ex: M0.2) e retorna True/False."""
        try:
            result = self.plc.read_area(MEM_AREA, 0, START_BYTE, 1)
            # Retorna o status do BIT_MOTOR (M0.2, se mapeado)
            return get_bool(result, 0, 2)
        except Exception as e:
            print(f"Erro ao ler status: {e}")
            return False

# Mantém a função de escrita de baixo nível para uso interno, se necessário


def write_memory(plc_client, byte_index, bit_index, value):
    """Escreve um único bit na área de Merkers (Flags) - Adaptada para usar a instância."""
    if not plc_client:
        return
    try:
        result = plc_client.read_area(MEM_AREA, 0, byte_index, 1)
        set_bool(result, 0, bit_index, value)
        plc_client.write_area(MEM_AREA, 0, byte_index, result)
    except Exception as e:
        print(f"Erro ao escrever na memória: {e}")

# (Remover a função main() original para evitar execução desnecessária)
