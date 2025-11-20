# import math
# import ezdxf

# def criar_desenho_plano_e_salvar(medidas_e_angulos):
#     """
#     Cria um desenho plano a partir de uma lista de medidas e ângulos e o salva em um arquivo DXF.

#     Args:
#         medidas_e_angulos (list): Uma lista de tuplas, onde cada tupla contém (comprimento, angulo_em_graus).
#                                  Exemplo: [(100, 0), (80, 90)]
#     """

#     print("Iniciando a criação do desenho...")

#     # Cria um novo documento DXF
#     doc = ezdxf.new('R2010')  # 'R2010' é um formato compatível com a maioria dos softwares
#     msp = doc.modelspace()

#     # Ponto inicial do desenho
#     posicao_x, posicao_y = 0, 0
#     angulo_atual_graus = 0

#     # Adiciona o ponto de partida (opcional, mas bom para referência)
#     msp.add_point((posicao_x, posicao_y))

#     # Itera sobre cada par de medida e ângulo para desenhar
#     for comprimento, angulo_relativo in medidas_e_angulos:
#         # O novo ângulo é relativo ao ângulo da linha anterior
#         angulo_atual_graus += angulo_relativo

#         # Converte o ângulo para radianos para usar com as funções matemáticas
#         angulo_em_radianos = math.radians(angulo_atual_graus)

#         # Calcula as novas coordenadas (delta x, delta y)
#         delta_x = comprimento * math.cos(angulo_em_radianos)
#         delta_y = comprimento * math.sin(angulo_em_radianos)

#         # Ponto final da linha
#         novo_x = posicao_x + delta_x
#         novo_y = posicao_y + delta_y

#         print(f"Desenhando linha: de ({posicao_x:.2f}, {posicao_y:.2f}) para ({novo_x:.2f}, {novo_y:.2f})")

#         # Adiciona a linha ao desenho
#         msp.add_line((posicao_x, posicao_y), (novo_x, novo_y))

#         # Atualiza a posição atual para o ponto final da linha
#         posicao_x, posicao_y = novo_x, novo_y

#     # Salva o arquivo
#     nome_arquivo = "desenho_plano.dxf"
#     doc.saveas(nome_arquivo)
#     print(f"Desenho finalizado e salvo em '{nome_arquivo}'.")

#     # --- Parte de Comunicação com o CLP (Placeholder) ---
#     print("\n--- Comunicação com o CLP ---")
#     print("Aguardando informações sobre o protocolo 'APEA' para implementar esta seção.")
#     # Aqui entraria o código para se conectar ao CLP
#     # Exemplo (se fosse Modbus):
#     # from pymodbus.client import ModbusTcpClient
#     # client = ModbusTcpClient('ip_do_clp', port=502)
#     # client.write_register(0x00, 1) # Exemplo de envio de um valor

# # --- Exemplo de Uso ---
# # Dados de entrada do operador para um "L"
# # Nota: o ângulo de 90° faz uma curva de 90° em relação à linha anterior
# dados_do_operador = [
#     (100, 0),    # 100 cm para frente (ângulo de 0 graus)
#     (80, 90)     # 80 cm, virando 90 graus para a esquerda (total 90 graus)
# ]

# criar_desenho_plano_e_salvar(dados_do_operador)

# -*- coding: utf-8 -*-
# Importa as classes necessárias do PyQt6
import sys
from PyQt6.QtWidgets import (
    QApplication,
    QMainWindow,
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QGridLayout,
    QGroupBox,
    QLabel,
    QLineEdit,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QHeaderView,
    QScrollArea,
)
from PyQt6.QtCore import Qt

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()

        self.setWindowTitle("Estribadeira MakPlus 12")
        self.setGeometry(100, 100, 1000, 800)

        # Widget central
        self.central_widget = QWidget()
        self.setCentralWidget(self.central_widget)

        # Layout principal da janela
        self.main_layout = QVBoxLayout(self.central_widget)

        # Layout superior com as informações e a tabela de operações
        self.top_layout = QHBoxLayout()
        
        # Grupo esquerdo para "Dados Gerais" e "Visualização"
        self.left_groupbox = QVBoxLayout()

        # Grupo para "Quantidade" e "Tempos"
        self.info_groupbox = QGroupBox()
        self.info_groupbox.setTitle("Informações de Processo")
        self.info_layout = QGridLayout(self.info_groupbox)

        # Seção de Quantidade
        self.quantidade_label = QLabel("Quantidade")
        self.quantidade_groupbox = QGroupBox()
        self.quantidade_layout = QVBoxLayout(self.quantidade_groupbox)
        self.quantidade_layout.addWidget(QLabel("Programada: 1"))
        self.quantidade_layout.addWidget(QLabel("Transferida: 10"))
        self.quantidade_layout.addWidget(QLabel("Executada: 0"))
        self.info_layout.addWidget(self.quantidade_label, 0, 0)
        self.info_layout.addWidget(self.quantidade_groupbox, 1, 0)

        # Seção de Tempos
        self.tempos_label = QLabel("Tempos")
        self.tempos_groupbox = QGroupBox()
        self.tempos_layout = QGridLayout(self.tempos_groupbox)
        self.tempos_layout.addWidget(QLabel("Mesa"), 0, 0)
        self.tempos_layout.addWidget(QLineEdit("0"), 0, 1)
        self.tempos_layout.addWidget(QLabel("Freio"), 1, 0)
        self.tempos_layout.addWidget(QLineEdit("0"), 1, 1)
        self.info_layout.addWidget(self.tempos_label, 0, 1)
        self.info_layout.addWidget(self.tempos_groupbox, 1, 1)

        self.left_groupbox.addWidget(self.info_groupbox)

        # Grupo para a área de visualização
        self.visualization_groupbox = QGroupBox()
        self.visualization_groupbox.setTitle("Visualização")
        self.visualization_layout = QVBoxLayout(self.visualization_groupbox)
        self.visualization_area = QLabel("Área de Visualização e Desenho")
        self.visualization_area.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.visualization_area.setStyleSheet("background-color: #f0f0f0; border: 2px dashed #cccccc; padding: 20px;")
        self.visualization_layout.addWidget(self.visualization_area)

        self.left_groupbox.addWidget(self.visualization_groupbox)
        self.top_layout.addLayout(self.left_groupbox, 1)

        # Tabela de Sequência de Operação
        self.table_groupbox = QGroupBox()
        self.table_groupbox.setTitle("Sequência de Operação")
        self.table_layout = QVBoxLayout(self.table_groupbox)

        self.operation_table = QTableWidget(20, 4)
        self.operation_table.setHorizontalHeaderLabels(["Comp.", "Veloc.", "Ângulo", "Corr."])
        
        # Define a política de redimensionamento do cabeçalho
        header = self.operation_table.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.ResizeMode.Stretch)

        # Preenche a tabela com dados de exemplo
        for i in range(20):
            self.operation_table.setItem(i, 0, QTableWidgetItem("100"))
            self.operation_table.setItem(i, 1, QTableWidgetItem("30"))
            self.operation_table.setItem(i, 2, QTableWidgetItem("90"))
            self.operation_table.setItem(i, 3, QTableWidgetItem("3"))
            
        self.table_layout.addWidget(self.operation_table)
        self.top_layout.addWidget(self.table_groupbox, 1)

        self.main_layout.addLayout(self.top_layout)

        # Layout para os botões de ação na parte inferior
        self.button_layout = QHBoxLayout()
        self.button_layout.addStretch(1) # Adiciona um espaçador para centralizar os botões
        
        # Botões de ação
        self.start_button = QPushButton("Iniciar")
        self.pause_button = QPushButton("Pausar")
        self.stop_button = QPushButton("Parar")
        
        self.start_button.setStyleSheet("padding: 10px 20px; border-radius: 20px; background-color: #4CAF50; color: white;")
        self.pause_button.setStyleSheet("padding: 10px 20px; border-radius: 20px; background-color: #ff9800; color: white;")
        self.stop_button.setStyleSheet("padding: 10px 20px; border-radius: 20px; background-color: #f44336; color: white;")
        
        self.button_layout.addWidget(self.start_button)
        self.button_layout.addWidget(self.pause_button)
        self.button_layout.addWidget(self.stop_button)
        self.button_layout.addStretch(1) # Adiciona outro espaçador

        self.main_layout.addLayout(self.button_layout)

if __name__ == '__main__':
    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    sys.exit(app.exec())
