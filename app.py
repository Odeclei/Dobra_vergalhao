import os
import sys
import time
import psycopg2
import psycopg2.extras
import math
import socket
import datetime
import pandas as pd

from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QGraphicsView, QGraphicsScene,
    QVBoxLayout, QDialog, QMessageBox, QSplashScreen, QAbstractItemView,
    QTableWidgetItem, QHeaderView, QProgressBar, QInputDialog,
    QFileDialog, QDateEdit)

from config_manager import load_db_config
from PyQt6.QtGui import QPainter, QPen, QPixmap, QColor, QPixmap, QPainterPath, QFont
from PyQt6.QtCore import QPointF, QRectF, QDate
from psycopg2 import OperationalError
from plc_manager import PLCManager


from database_manager import (
    check_tables_exists,
    add_bobina,
    add_program,
    get_all_programs_data,
    get_program_by_id,
    save_operations_to_db,
    program_has_operations,
    overwrite_operations_in_db,
    delete_selected_program,
    save_op,
    get_programs,
    atualiza_sequencia_atual,
    get_ordem_producao_number,
    get_report_data,
)

from ui_files.UI_mainwindow import Ui_MainWindow
from ui_files.Ui_Dialog_Manutencao import Ui_Dialog_Manutencao
from ui_files.Ui_Dialog_NewProgram import Ui_New_Program as Cadastro_Programa
from ui_files.Ui_Dialog_Programas import Ui_Dialog as Busca_Programa
from ui_files.Ui_Dialog_Cadastro_Bobina import Ui_Dialog as Cadastro_Bobina
from ui_files.Ui_Dialog_Ordem_Producao import Ui_Dialog as Ordem_Producao
from ui_files.Ui_Dialog_Relatorio import Ui_Dialog as Relatorio
from login_dialog import LoginDialog


def create_connection(db_name, db_user, db_password, db_host, db_port):
    connection = None

    try:
        connection = psycopg2.connect(
            database=db_name,
            user=db_user,
            password=db_password,
            host=db_host,
            port=db_port,
        )
        print("Database connection was successful")
    except OperationalError as e:
        print(f"The error '{e}' occurred")
        return None

    return connection


def get_local_ip():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("8.8.8.8", 80))
        local_ip = s.getsockname()[0]
    except Exception:
        local_ip = "127.0.0.1"
    finally:
        s.close()
    return local_ip


class MainWindow(QMainWindow):
    def __init__(self, user_data):
        super().__init__()
        self.ui = Ui_MainWindow()
        self.ui.setupUi(self)
        self.user_data = user_data
        self.db_connection = self.connect_database()

        self.current_program_id = None
        self.current_bitola = None
        # apply_stylesheet(app, theme="dark_teal.xml")

        # Configurar a visualização
        self.setup_visualization()

        # Conectar os sinais dos campos de entrada
        self.connect_signals()

        self.ui.statusbar.show()

        if self.db_connection:
            self.ui.statusbar.showMessage(
                "Conectado ao banco de dados PostgreSQL")
        else:
            self.ui.statusbar.showMessage(
                "Erro: Não foi possível conectar ao banco de dados."
            )
            # Opcional: mostrar uma mensagem de erro mais detalhada
            QMessageBox.critical(
                self,
                "Erro de Conexão",
                "Não foi possível conectar ao banco de dados. Verifique as configurações e o servidor.",
            )
        self.plc_manager = self.connect_plc()  # Novo atributo

    def connect_plc(self):
        """
        Instancia e conecta o PLCManager.
        Retorna a instância ou None em caso de falha crítica.
        """
        manager = PLCManager()
        if manager.connect():
            self.ui.statusbar.showMessage(
                self.ui.statusbar.currentMessage() + " | Conectado ao PLC")
            return manager
        else:
            self.ui.statusbar.showMessage(
                self.ui.statusbar.currentMessage() + " | Falha na conexão PLC")
            return None

    def check_bobina_ativa(self, local_ip):
        if not self.db_connection:
            return False

        if not check_tables_exists(self.db_connection):
            return 'tables_not_found'

        try:
            with self.db_connection.cursor() as cursor:
                if not cursor:
                    raise RuntimeError("Cursor nulo")

                query = "SELECT EXISTS(SELECT 1 FROM Bobinas WHERE maquina = %s AND ativo = 'Ativa');"
                cursor.execute(query, (local_ip,))
                result = cursor.fetchone()
                if result is None:
                    raise RuntimeError("Resultado nulo")
                return result[0]

        except psycopg2.OperationalError as e:
            print(f"Erro de operação no banco de dados: {e}")
            return False

    def change_theme(self, theme_name):
        if not isinstance(theme_name, str):
            return

        if theme_name not in ("claro", "escuro"):
            return

        style_file = f"{theme_name}_theme.qss"

        if not os.path.exists(style_file):
            QMessageBox.warning(
                self, "Aviso", f"O arquivo de tema '{style_file}' não foi encontrado.")
            return

        try:
            with open(style_file, "r") as file:
                self.setStyleSheet(file.read())
        except Exception as e:
            QMessageBox.critical(
                self, "Erro", f"Falha ao carregar o tema: {e}")

    def setup_visualization(self):
        if not self.db_connection:
            return

        self.machine_ip = get_local_ip()

        bobina_status = self.check_bobina_ativa(self.machine_ip)

        if bobina_status == 'tables_not_found':
            QMessageBox.information(
                self,
                "Configuração necessária",
                "As tabelas do banco de dados não foram encontradas. Você pode usar a opção 'Linha de Comando' no menu para criá-las (comando: `create tables base`)."
            )
        elif bobina_status is False:
            QMessageBox.warning(
                self,
                "Atenção",
                "Nenhuma bobina ativa encontrada para esta máquina. Por favor, cadastre uma bobina para continuar."
            )
            dialog = Dialogue_Cadastro_Bobina(
                self.db_connection, self.machine_ip)

            if dialog.exec() == QDialog.DialogCode.Accepted:
                QMessageBox.information(
                    self, "Cadastro Concluído", "Bobina cadastrada com sucesso.")
            else:
                QMessageBox.warning(
                    self, "Cadastro Cancelado", "Cadastro de bobina cancelado.")

        self.scene = QGraphicsScene()
        self.view = QGraphicsView(self.scene)

        self.view.setRenderHint(QPainter.RenderHint.Antialiasing)

        # Defina o retângulo de cena apenas quando necessário
        if not self.scene.sceneRect().isValid():
            self.scene.setSceneRect(-200, -200, 400, 400)

        self.view.setDragMode(QGraphicsView.DragMode.ScrollHandDrag)

        layout_visualizacao = QVBoxLayout(self.ui.W_draw)
        layout_visualizacao.addWidget(self.view)

    def zoom_in(self):
        self.view.scale(1.2, 1.2)  # Aumenta o zoom em 20%

    def zoom_out(self):
        self.view.scale(1 / 1.2, 1 / 1.2)  # Diminui o zoom em 20%

    def connect_signals(self):
        # ------ Ações botão de zoom -----
        self.ui.Btn_zoom_in.clicked.connect(self.zoom_in)
        self.ui.Btn_zoom_out.clicked.connect(self.zoom_out)

        # ------ Ações botões tela inicial -----
        self.ui.Btn_Programa.clicked.connect(
            self.open_busca_programa_dialog
        )  # clicar no botao "Busca Programas"
        # self.ui.Btn_CadastraProducao.clicked.connect(
        #     ...   # TODO: CRIAR LOGICA PARA CADASTRAR DADOS DE PRODUÇÃO
        # )
        self.ui.Btn_SendProducao.clicked.connect(self.enviadados_producao)

        # ------ Ações botões Operações -----
        self.ui.Btn_save.clicked.connect(
            self.save_data
        )  # clicar no botao "Salvar Projeto"
        self.ui.Btn_clear_data.clicked.connect(self.clear_data)

        # Ações da barra de Menu
        # ------ MENU ARQUIVO -----
        self.ui.actionCadastrar_Programa.triggered.connect(
            self.open_cadastro_programa_dialog
        )
        self.ui.actionBuscar_Programa.triggered.connect(
            self.open_busca_programa_dialog)

        # ------ MENU PRODUCAO -----
        self.ui.actionBobinas.triggered.connect(
            self.open_cadastro_bobina_dialog)
        self.ui.actionOrdem_Producao.triggered.connect(
            self.open_ordem_producao_dialog
        )

        # ------ Relatório -----
        self.ui.actionRelatorio.triggered.connect(
            self.open_relatorio_dialog)

        # ------ Ferramentas -----
        self.ui.actionCriar_Novo_Usu_rio.triggered.connect(
            self.open_cadastro_usuario)

        # ------ Manutenção -----
        self.ui.actionDados_Encoder.triggered.connect(
            self.open_manutencao_dialog)

        self.ui.actionTema_Claro.triggered.connect(
            lambda: self.change_theme("claro"))
        self.ui.actionTema_Escuro.triggered.connect(
            lambda: self.change_theme("escuro"))
        self.ui.actionLinha_de_Comando.triggered.connect(
            self.open_command_prompt
        )

        for i in range(1, 21):
            for le_prefix in ["Cp", "A", "C"]:
                widget_name = f"LE_{le_prefix}{i:02d}"
                widget = getattr(self.ui, widget_name, None)
                if widget:
                    widget.editingFinished.connect(self.update_drawing)

    def clear_data(self):
        try:
            for i in range(1, 21):
                for le_prefix in ["Cp", "Vi", "A", "C", "Va"]:
                    widget_name = f"LE_{le_prefix}{i:02d}"
                    widget = getattr(self.ui, widget_name, None)
                    if widget:
                        widget.clear()

            self.ui.LE_Programa.clear()
            # self.current_program_id = None
            self.ui.LE_Diam.clear()
            self.ui.LE_Tipo.clear()
            self.ui.LE_Qtde_Exec.clear()
            self.ui.LE_Qtde_Prog.clear()
            self.ui.LE_Qtde_Tran.clear()
        except AttributeError as e:
            print(f"Erro ao limpar os campos: {e}")

        self.update_drawing()

    def open_command_prompt(self):
        """
        Exibe um QInputDialog para que o usuário digite um comando.
        """
        dialog = QInputDialog(self)
        dialog.setWindowTitle("Console de Comandos")
        dialog.setLabelText("Digite o comando:")

        # Atribui o texto a 'input_text' e o booleano a 'ok'
        input_text, ok = dialog.getText(self, "Console", "Comando:")

        if ok and input_text:
            # Analisa o comando digitado
            input_command = input_text.strip().lower()  # Usa a variável 'input_text'

            if input_command == "create tables base":
                from database_manager import create_tables_base

                try:
                    success = create_tables_base(self.db_connection)

                    if success:
                        QMessageBox.information(
                            self, "Sucesso", "Tabelas criadas com sucesso.")
                    else:
                        QMessageBox.critical(
                            self, "Erro", "Falha ao criar as tabelas.")

                except Exception as e:
                    QMessageBox.critical(
                        self, "Erro", f"Falha ao criar as tabelas: {e}")
                    return
            else:
                QMessageBox.warning(self, "Comando Inválido",
                                    f"Comando '{input_command}' não reconhecido.")

        else:
            # O usuário cancelou a ação ou não digitou nada
            QMessageBox.information(
                self, "Ação Cancelada", "Nenhum comando foi inserido.")

    def collect_operations_data(self):
        operations = []

        for i in range(1, 21):
            cp_widget = getattr(self.ui, f"LE_Cp{i:02d}")
            vi_widget = getattr(self.ui, f"LE_Vi{i:02d}")
            a_widget = getattr(self.ui, f"LE_A{i:02d}")

            c_widget = getattr(self.ui, f"LE_C{i:02d}")
            va_widget = getattr(self.ui, f"LE_Va{i:02d}")

            try:
                comprimento = cp_widget.text().replace(",", ".", 0)
                velocidade_i = vi_widget.text().replace(",", ".", 0)
                angulo = a_widget.text().replace(",", ".", 0)
                correcao = c_widget.text().replace(",", ".", 0)
                velocidade_a = va_widget.text().replace(",", ".", 0)

            except AttributeError:
                pass

            velocidade_i_float = float(velocidade_i) if velocidade_i else 0.0
            velocidade_a_float = float(velocidade_a) if velocidade_a else 0.0

            if velocidade_i_float + velocidade_a_float > 100:
                QMessageBox.warning(
                    self, "Erro", "A soma das velocidades deve ser inferior a 100%"
                )
                continue

            try:
                if not cp_widget.text():
                    continue
                comprimento = float(cp_widget.text().replace(",", "."))
                velocidade_i = float(vi_widget.text().replace(
                    ",", ".")) if vi_widget and vi_widget.text() else 0.0
                angulo = float(a_widget.text().replace(",", ".")
                               ) if a_widget and a_widget.text() else 0.0
                correcao = float(c_widget.text().replace(
                    ",", ".")) if c_widget and c_widget.text() else 0.0
                velocidade_a = float(va_widget.text().replace(
                    ",", ".")) if va_widget and va_widget.text() else 0.0

                operations.append({
                    "comprimento": comprimento,
                    "velocidade_i": velocidade_i,
                    "angulo": angulo,
                    "correcao": correcao,
                    "velocidade_a": velocidade_a,
                })
            except (ValueError, AttributeError) as e:
                print(f"Erro ao coletar dados na linha {i}: {e}")
                continue
        return operations

    def enviadados_producao(self):
        qtde_programada = int(self.ui.LE_Qtde_Prog.text())
        qtde_realizada = int(self.ui.LE_Qtde_Exec.text())

        qtde_saldo = qtde_programada - qtde_realizada

        operations = self.collect_operations_data()

    def save_data(self):
        nome_programa = self.ui.LE_Programa.text()
        bitola_mm = self.ui.LE_Diam.text()
        tipo_estribo = self.ui.LE_Tipo.text()

        if not all([nome_programa, bitola_mm, tipo_estribo]):
            QMessageBox.warning(
                self, "Entrada Inválida", "Todos os campos devem ser preenchidos."
            )
            return  # Sai da função se a entrada for inválida

        try:
            bitola = float(bitola_mm.replace(",", "."))
        except ValueError:
            QMessageBox.warning(
                self, "Entrada Inválida", "A Bitola deve ser um número."
            )
            return  # Sai da função se a entrada for inválida

        # 1. Coleta os dados das operações
        operations_data = self.collect_operations_data()

        raio = self.raio
        # 2. Salva o programa principal e obtém o ID
        program_data = {
            "nome_programa": nome_programa,
            "bitola_mm": bitola_mm,
            "tipo_estribo": tipo_estribo,
            "raio": raio,
        }

        if self.current_program_id is None:
            # A) SALVAR NOVO PROGRAMA (comportamento padrão)
            new_program_id = add_program(self.db_connection, program_data)

            if new_program_id is None:
                QMessageBox.critical(
                    self, "Erro", "Falha ao salvar o programa principal."
                )
                return

            try:
                success = save_operations_to_db(
                    self.db_connection, new_program_id, operations_data)
            except psycopg2.Error as e:
                QMessageBox.critical(
                    self, "Erro", f"Falha ao salvar as operações: {e}"
                )
                return

            if success:
                QMessageBox.information(
                    self, "Sucesso", f"Novo programa salvo com o ID: {new_program_id}")
                self.current_program_id = new_program_id  # Armazena o ID do novo programa
            else:
                QMessageBox.critical(
                    self, "Erro", "Falha ao salvar as operações.")
        else:
            # B) SALVAR SOBRE UM PROGRAMA EXISTENTE
            if program_has_operations(self.db_connection, self.current_program_id):
                # 1. Pergunta ao usuário o que fazer
                msg_box = QMessageBox(self)
                msg_box.setIcon(QMessageBox.Icon.Question)
                msg_box.setWindowTitle("Programa Existente")
                msg_box.setText(
                    "Já existem operações salvas para este programa. O que deseja fazer?")

                btn_overwrite = msg_box.addButton(
                    "Sobrescrever", QMessageBox.ButtonRole.AcceptRole)
                btn_save_as_new = msg_box.addButton(
                    "Salvar como Novo", QMessageBox.ButtonRole.DestructiveRole)
                msg_box.addButton(
                    "Cancelar", QMessageBox.ButtonRole.RejectRole)

                msg_box.exec()

                if msg_box.clickedButton() == btn_overwrite:
                    # Opção 1: Sobrescrever
                    try:
                        success = overwrite_operations_in_db(
                            self.db_connection, self.current_program_id, operations_data)
                    except psycopg2.Error as e:
                        QMessageBox.critical(
                            self, "Erro", f"Falha ao sobrescrever as operações: {e}"
                        )
                        return

                    if success:
                        QMessageBox.information(
                            self, "Sucesso", "Operações sobrescritas com sucesso!")
                    else:
                        QMessageBox.critical(
                            self, "Erro", "Falha ao sobrescrever as operações.")

                elif msg_box.clickedButton() == btn_save_as_new:
                    # Opção 2: Salvar como Novo
                    new_program_id = add_program(
                        self.db_connection, program_data)

                    if new_program_id is None:
                        QMessageBox.critical(
                            self, "Erro", "Falha ao salvar o novo programa principal."
                        )
                        return

                    try:
                        success = save_operations_to_db(
                            self.db_connection, new_program_id, operations_data)
                    except psycopg2.Error as e:
                        QMessageBox.critical(
                            self, "Erro", f"Falha ao salvar as operações do novo programa: {e}"
                        )
                        return

                    if success:
                        QMessageBox.information(
                            self, "Sucesso", f"Programa salvo como novo com o ID: {new_program_id}")
                        self.current_program_id = new_program_id  # Atualiza o ID atual para o novo
                    else:
                        QMessageBox.critical(
                            self, "Erro", "Falha ao salvar as operações do novo programa.")
            else:
                # Não existem operações, então apenas salve-as para o programa existente
                try:
                    success = save_operations_to_db(
                        self.db_connection, self.current_program_id, operations_data)
                except psycopg2.Error as e:
                    QMessageBox.critical(
                        self, "Erro", f"Falha ao salvar as operações: {e}"
                    )
                    return

                if success:
                    QMessageBox.information(
                        self, "Sucesso", "Operações salvas com sucesso!")
                else:
                    QMessageBox.critical(
                        self, "Erro", "Falha ao salvar as operações.")

    def update_drawing(self):
        self.draw_segments()

    def draw_segments(self):
        self.scene.clear()  # Limpa a cena

        # Posição inicial
        current_x, current_y = 0.00, 0.00
        current_angle_deg = 0.0

        # Coleta os dados das operações (assumindo que esta função já está ajustada)
        segments_data = self.collect_segments_data()

        if not segments_data:
            print("Nenhuma operação para desenhar.")
            return  # TODO: VERIFICAR se não dará bug aqui qndo conectar com clp

        # Raio da dobra (assumindo que o atributo self.raio já foi carregado)
        raio = float(self.raio) if hasattr(self, 'raio') else 10.0
        if raio <= 0:
            raio = 10.0  # Valor padrão para evitar divisao por zero

        # Cria o objeto QPainterPath
        path = QPainterPath()

        # Move para o ponto de início (sem desenhar)
        path.moveTo(current_x, current_y)

        # Itera sobre os segmentos para construir o caminho
        for i, segment in enumerate(segments_data):
            length = segment.get('comprimento')
            angle_bend_value = segment.get('angulo')

            # Trata a entrada do usuário
            try:
                angle_bend_deg = float(
                    angle_bend_value) if angle_bend_value != '' else 0.0
            except (ValueError, TypeError):
                print(...)
                angle_bend_deg = 0.0

            # Condição de parada: ângulo 0

            # Desenha a linha reta
            end_x = current_x + length * \
                math.cos(math.radians(current_angle_deg))
            end_y = current_y - length * \
                math.sin(math.radians(current_angle_deg))
            path.lineTo(end_x, end_y)

            # --- Lógica para o Arco ---
            # ATENÇÃO: Há alguns erros nesta seção que corrigiremos.

            # 1. Calcula o novo ângulo de direção após a dobra
            new_angle_deg = current_angle_deg - angle_bend_deg

            # 2. Calcula o centro do círculo do arco
            # O ângulo para o centro é 90° em relação à linha anterior.
            angle_to_center_rad = math.radians(
                current_angle_deg - 90 * math.copysign(1, angle_bend_deg))
            center_x = end_x + raio * math.cos(angle_to_center_rad)
            center_y = end_y - raio * math.sin(angle_to_center_rad)

            # 3. Define o retângulo delimitador para o arco (CORREÇÃO AQUI!)
            # O retângulo deve ter o canto superior esquerdo em (center_x - raio, center_y - raio)
            arc_rect = QRectF(center_x - raio, center_y -
                              raio, 2 * raio, 2 * raio)

            # 4. Define o ângulo de início e de varredura (CORREÇÃO AQUI!)
            # O ângulo inicial é o ângulo da linha anterior, ajustado para o sistema do Qt.
            start_angle = current_angle_deg + 90 * \
                math.copysign(1, angle_bend_deg)
            sweep_angle = -angle_bend_deg

            # 5. Adiciona o arco ao caminho
            path.arcTo(arc_rect, start_angle, sweep_angle)

            # 6. Atualiza a posição e o ângulo para o próximo segmento
            current_x = path.currentPosition().x()
            current_y = path.currentPosition().y()
            current_angle_deg = new_angle_deg

            if angle_bend_deg == 0:
                ...
                break

        # Adiciona o caminho final à cena
        pen = QPen(QColor(0, 0, 255), 2)
        self.scene.addPath(path, pen)

        # # Desenha os pontos de início e fim
        # start_point = QPointF(2.0, 2.0)
        # end_point = path.currentPosition()

    def collect_segments_data(self):
        segments = []

        for i in range(1, 21):
            try:

                # Obtém a referência para cada widget. Se não existir, retorna None.
                comprimento_widget = getattr(self.ui, f"LE_Cp{i:02d}", None)
                angulo_widget = getattr(self.ui, f"LE_A{i:02d}", None)
                correcao_widget = getattr(self.ui, f"LE_C{i:02d}", None)

                # Se o widget de comprimento não existir ou estiver vazio, pula a linha
                if not comprimento_widget or not comprimento_widget.text():
                    continue

                # Converte os valores, usando 0.0 como padrão para campos vazios.
                comprimento = float(
                    comprimento_widget.text().replace(',', '.'))
                angulo = float(angulo_widget.text().replace(
                    ',', '.')) if angulo_widget and angulo_widget.text() else ''
                correcao = float(correcao_widget.text().replace(
                    ',', '.')) if correcao_widget and correcao_widget.text() else 0.0

                # Aplica a correção ao comprimento
                if correcao != 0.0:
                    comprimento += correcao

                # Adiciona um dicionário com os dados da linha
                segments.append({
                    'comprimento': comprimento,
                    'angulo': angulo,
                })

            except (ValueError, AttributeError) as e:
                print(
                    f"collect_segments_data: erro ao coletar dados na linha {i}: {e}")
                continue

        return segments

    def open_cadastro_usuario(self):
        login_dialog = LoginDialog(
            db_connection=self.db_connection, parent=self, user_data=self.user_data
        )
        login_dialog.exec()

    def open_relatorio_dialog(self):
        relatorio_dialog = RelatorioDialog(
            db_connection=self.db_connection, parent=self, user_data=self.user_data
        )
        relatorio_dialog.exec()

    def open_manutencao_dialog(self):
        dialog = Dialogue_Manutencao()
        dialog.exec()

    def open_busca_programa_dialog(self):
        self.clear_all_fields()
        if self.db_connection:
            print("open_busca_programa_dialog: Abrindo dialog de busca de programa")
            dialog = Dialogue_Busca_Programa(
                db_connection=self.db_connection, parent=self
            )

            if dialog.exec() == QDialog.DialogCode.Accepted:
                selected_id = dialog.program_id_selected
                if selected_id:
                    self.current_program_id = selected_id
                    # Busca os dados no banco de dados
                    program_data, operations_data = get_program_by_id(
                        self.db_connection, selected_id
                    )

                    if program_data:
                        # Carrega os dados na UI
                        self.load_program_to_ui(program_data, operations_data)
                    else:
                        QMessageBox.warning(
                            self,
                            "Erro",
                            "Não foi possível carregar os dados do programa.",
                        )
        else:
            QMessageBox.critical(
                self, "Erro", "Não foi possível conectar ao banco de dados."
            )

    def open_cadastro_programa_dialog(self):

        if self.db_connection:
            dialog = Dialogue_NewProgram(self.db_connection)
            dialog.exec()
        else:
            QMessageBox.critical(
                self, "ERRO.", "Nao foi possivel conectar ao banco de dados."
            )

    def open_cadastro_bobina_dialog(self):
        dialog = Dialogue_Cadastro_Bobina(
            self.db_connection, self.machine_ip)

        if dialog.exec() == QDialog.DialogCode.Accepted:
            QMessageBox.information(
                self, "Cadastro Concluído", "Bobina cadastrada com sucesso.")
        else:
            QMessageBox.warning(
                self, "Cadastro Cancelado", "Cadastro de bobina cancelado.")

    def open_ordem_producao_dialog(self):
        dialog = Dialogue_Ordem_Producao(
            self.db_connection, user_data=self.user_data)

        if dialog.exec() == QDialog.DialogCode.Accepted:

            pedido_number = dialog.pedido_number_selected
            if pedido_number:

                op_data = get_ordem_producao_number(
                    self.db_connection, pedido_number
                )
                if op_data:
                    self.load_ordem_producao_to_ui(op_data)

    def load_ordem_producao_to_ui(self, op_data):
        if not op_data:
            QMessageBox.warning(
                self, "Erro", "Dados da ordem de produção nao encontrados.")
            return

        self.clear_data()

        program_id = op_data[5]
        program_data, operations_data = get_program_by_id(
            self.db_connection, program_id
        )

        if program_data:
            # Carrega os dados na UI
            self.load_program_to_ui(program_data, operations_data)
        else:
            QMessageBox.warning(
                self,
                "Erro",
                "Nao foi possivel carregar os dados do programa.",
            )

        self.ui.LE_Qtde_Prog.setText(str(op_data[6]))
        self.ui.LE_Qtde_Exec.setText(str(op_data[7]))

    def connect_database(self):
        """
        Método encapsulado para gerenciar a conexão ao banco de dados.
        Retorna o objeto de conexão ou None em caso de falha.
        """
        db_config = load_db_config()
        if db_config:
            connection = create_connection(
                db_config['db_name'],
                db_config['db_user'],
                db_config['db_password'],
                db_config['db_host'],
                db_config['db_port']
            )
            return connection
        return None
        # conection = create_connection(
        #     "teste", "postgres", "teste", "127.0.0.1", "5432")
        # return conection

    def load_program_to_ui(self, program_data, operations_data):
        if not program_data:
            QMessageBox.warning(
                self, "Erro", "Dados do programa principal não encontrados.")
            return

        if not operations_data:
            QMessageBox.warning(
                self, "Aviso", "Dados das operações do programa principal não encontrados.")

        self.clear_data()

        try:
            self.ui.LE_Programa.setText(program_data["nome_programa"])
            self.ui.LE_Diam.setText(str(program_data["bitola_mm"]))
            self.ui.LE_Tipo.setText(program_data["tipo_estribo"])
            self.raio = program_data.get("raio", 0.0)

        except KeyError as e:
            print(f"load_program_to_ui: {e}")

        if operations_data:
            try:
                for i, op in enumerate(operations_data, 1):
                    cp_widget = getattr(self.ui, f"LE_Cp{i:02d}")
                    vi_widget = getattr(self.ui, f"LE_Vi{i:02d}")
                    a_widget = getattr(self.ui, f"LE_A{i:02d}")

                    c_widget = getattr(self.ui, f"LE_C{i:02d}")
                    va_widget = getattr(self.ui, f"LE_Va{i:02d}")

                    cp_widget.setText(str(op["comprimento"]))
                    vi_widget.setText(str(op["velocidade_i"]))
                    a_widget.setText(str(op["angulo"]))

                    c_widget.setText(str(op["correcao"]))
                    va_widget.setText(str(op["velocidade_a"]))

            except KeyError as e:
                QMessageBox.critical(
                    self, "Erro", f"Erro ao carregar dados das operações: {e}")
                return

        self.update_drawing()

    def clear_all_fields(self):
        self.ui.LE_Programa.clear()
        self.ui.LE_Diam.clear()
        self.ui.LE_Tipo.clear()

    def closeEvent(self, event):
        """
        Garanta que a conexão do DB e do PLC sejam fechadas.
        """
        if self.db_connection:
            self.db_connection.close()

        if self.plc_manager:
            self.plc_manager.disconnect()

        event.accept()


class RelatorioDialog(QDialog):
    def __init__(self, db_connection, parent=None, user_data=None):
        super().__init__()
        self.db_connection = db_connection
        self.ui = Relatorio()
        self.ui.setupUi(self)
        self.user_data = user_data

        self.ui.DT_start.setDate(QDate.currentDate())
        self.ui.DT_end.setDate(QDate.currentDate())

        self.connect_signals()

    def connect_signals(self):
        self.ui.BT_cancel.clicked.connect(self.close_window)
        self.ui.TB_path_select.clicked.connect(self.select_path)
        self.ui.Btn_export.clicked.connect(self.export_data)

    def select_path(self):
        filePath, _ = QFileDialog.getSaveFileName(
            self,
            "Salvar Relatório Excel",
            "",  # Diretório inicial (opcional)
            "Arquivos Excel (*.xlsx)"
        )
        if filePath:
            self.ui.LE_path.setText(filePath)

    def export_data(self):
        report_type = ""
        if self.ui.RB_producao.isChecked():
            report_type = "producao"
        elif self.ui.RB_consumo.isChecked():
            report_type = "consumo"
        else:
            QMessageBox.critical(
                self, "Erro", "Selecione um tipo de relatório.")
            return

        start_date = self.ui.DT_start.date().toString("yyyy-MM-dd")
        end_date = self.ui.DT_end.date().toString("yyyy-MM-dd")

        if start_date > end_date:
            QMessageBox.critical(
                self, "Erro", "A data inicial deve ser menor ou igual a data final.")
            return

        save_path = self.ui.LE_path.text()
        if not save_path:
            QMessageBox.warning(
                self, "Aviso", "Selecione um local para salvar o relatório.")
            return

        try:
            report_data = get_report_data(
                self.db_connection, report_type, start_date, end_date)
            if not report_data:
                QMessageBox.information(
                    self, "Info", "Nenhum dado encontrado para o período selecionado."
                )
                return

            df = pd.DataFrame(report_data)
            df.to_excel(save_path, index=False, engine='openpyxl')
            QMessageBox.information(
                self, "Sucesso", "Relatório exportado com sucesso."
            )
            self.accept()
        except Exception as e:
            QMessageBox.critical(
                self, "Erro", f"Erro ao exportar o relatório: {e}"
            )

    def close_window(self):
        self.close()


class Dialogue_Ordem_Producao(QDialog):
    def __init__(self, db_connection, parent=None, user_data=None):
        super().__init__()
        self.db_connection = db_connection
        self.ui = Ordem_Producao()
        self.ui.setupUi(self)
        self.user_data = user_data

        self.checkboxes = {
            'Ativo': self.ui.CH_ativo,
            'Em Produção': self.ui.CB_producao,
            'Concluído': self.ui.CB_concluido,
            'Cancelado': self.ui.CB_cancelado
        }
        self.ui.CB_Prioriade.addItems([
            "Alta",
            "Media",
            "Baixa"
        ])
        self.ui.Tb_ordens.setEditTriggers(
            QAbstractItemView.EditTrigger.NoEditTriggers)

        self.ui.Tb_ordens.setDragDropMode(
            QAbstractItemView.DragDropMode.InternalMove)

        self.add_programas_to_cb()
        self.set_visualization()
        self.load_all_ordens_to_ui()
        self.connect_signals()

    def add_programas_to_cb(self):
        if self.db_connection:
            programas = get_programs(self.db_connection)

            if programas:
                for programa in programas:
                    self.ui.CB_Programa.addItem(
                        f'{programa["id_programa"]} - {programa["nome_programa"]}')

        else:
            QMessageBox.critical(
                self, "Erro", "Nao foi possivel conectar ao banco de dados."
            )

    def set_visualization(self):
        self.ui.stackedWidget.setCurrentWidget(self.ui.SW_ordens_inicio)

        cabecalho = self.ui.Tb_ordens.horizontalHeader()

        if cabecalho:

            cabecalho.setSectionResizeMode(
                0, QHeaderView.ResizeMode.ResizeToContents)
            cabecalho.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
            cabecalho.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
            cabecalho.setSectionResizeMode(
                3, QHeaderView.ResizeMode.ResizeToContents)
            cabecalho.setSectionResizeMode(
                4, QHeaderView.ResizeMode.ResizeToContents)
            cabecalho.setSectionResizeMode(
                5, QHeaderView.ResizeMode.ResizeToContents)

    def connect_signals(self):
        for checkbox in self.checkboxes.values():
            checkbox.stateChanged.connect(self.filter_orders)

        self.ui.Btn_Cad_OP.clicked.connect(self.save_order)

        # -------- troca de abas ---------
        self.ui.Btn_Add_OP.clicked.connect(self.add_new_page)
        self.ui.Btn_Cancel.clicked.connect(
            lambda: self.ui.stackedWidget.setCurrentWidget(
                self.ui.SW_ordens_inicio
            )
        )

        self.ui.Tb_ordens.dropEvent = self.dropEvent

        self.ui.Tb_ordens.doubleClicked.connect(self.select_program)

    def select_program(self, item):
        row = item.row()
        pedido_number = self.ui.Tb_ordens.item(row, 0)
        if pedido_number is not None:
            try:
                self.pedido_number_selected = pedido_number.text()
            except ValueError:
                pass
            print(
                f" Programa selecionado com ID: {self.pedido_number_selected}")
            self.accept()

    def add_new_page(self):
        self.ui.stackedWidget.setCurrentWidget(self.ui.SW_ordens_add_new)
        self.ui.LE_Order_Number.clear()
        self.ui.LE_Cliente.clear()
        self.ui.LE_Bitola.clear()
        self.ui.LE_Quantidade.clear()
        self.ui.CB_Programa.setCurrentIndex(0)
        self.ui.CB_Prioriade.setCurrentIndex(0)

        nr_pedido = str(datetime.datetime.now().strftime("%Y%m%d-%H%M"))
        self.ui.LE_Order_Number.setText(nr_pedido)

    def save_order(self):
        if not self.db_connection:
            return None

        order_number = self.ui.LE_Order_Number.text()
        client = self.ui.LE_Cliente.text()
        bitola = self.ui.LE_Bitola.text()
        quantity = self.ui.LE_Quantidade.text()
        programa = self.ui.CB_Programa.currentText()
        id_programa = programa.split('-')[0].strip()
        prioridade = self.ui.CB_Prioriade.currentText()

        if not order_number or not client or not bitola or not quantity or not programa:
            QMessageBox.warning(
                self, "Erro", "Por favor, preencha todos os campos.")
            return
        ordem_producao = {
            "ordem_producao": order_number,
            "cliente": client,
            "bitola": bitola,
            "quantidade": quantity,
            "id_programa": id_programa,
            "prioridade": prioridade
        }
        print('dados ordem de produção:', ordem_producao)
        try:
            success = save_op(self.db_connection,
                              ordem_producao, user_data=self.user_data)
            if success:
                QMessageBox.information(
                    self, "Sucesso", "Ordem de Produção salva com sucesso.")
                self.load_all_ordens_to_ui()
                self.ui.stackedWidget.setCurrentWidget(
                    self.ui.SW_ordens_inicio)
        except Exception as e:
            QMessageBox.critical(
                self, "Erro", f"Erro ao salvar ordem de produção: {e}")

    def get_selected_statuses(self):
        """
        Retorna uma lista de status selecionados pelos checkboxes.
        """
        selected_statuses = []
        for status, checkbox in self.checkboxes.items():
            if checkbox.isChecked():
                selected_statuses.append(status)
        return selected_statuses

    def filter_orders(self):
        """
        Atualiza a lista de ordens de produção com base nos checkboxes marcados.
        """
        self.load_all_ordens_to_ui()

    def load_all_ordens_to_ui(self):
        if not self.db_connection:
            return

        try:
            with self.db_connection.cursor(cursor_factory=psycopg2.extras.DictCursor) as cursor:
                # Obtém os status selecionados
                selected_statuses = self.get_selected_statuses()

                # Prepara a query SQL com base nos status
                if selected_statuses:
                    # Cria a lista de placeholders para a query
                    placeholders = ', '.join(['%s'] * len(selected_statuses))
                    query = f"""
                        SELECT 
                            o.*,
                            p.nome_programa
                        FROM 
                            OrdemProducao o
                        JOIN 
                            Programas p ON o.id_programa = p.id_programa
                        WHERE 
                            o.status IN ({placeholders})
                        ORDER BY o.id_sequencia ASC;
                    """
                    cursor.execute(query, selected_statuses)
                else:
                    # Se nenhum status for selecionado, retorna todas as ordens
                    query = """
                        SELECT 
                            o.*,
                            p.nome_programa
                        FROM 
                            OrdemProducao o
                        JOIN 
                            Programas p ON o.id_programa = p.id_programa
                        ORDER BY o.id_sequencia ASC;
                    """
                    cursor.execute(query)

                result = cursor.fetchall()
                self.ui.Tb_ordens.setRowCount(len(result))

                for i, row in enumerate(result):
                    nr_pedido = str(row['nr_pedido'])
                    cliente = str(row['cliente'])
                    nome_programa = str(row['nome_programa'])
                    status = str(row['status'])
                    qtde_pedido = int(row['qtde_pedido'])
                    qtde_produzida = int(row['qtde_produzida'])

                    self.ui.Tb_ordens.setItem(
                        i, 0, QTableWidgetItem(nr_pedido))
                    self.ui.Tb_ordens.setItem(
                        i, 1, QTableWidgetItem(cliente))
                    self.ui.Tb_ordens.setItem(
                        i, 2, QTableWidgetItem(nome_programa))
                    self.ui.Tb_ordens.setItem(
                        i, 3, QTableWidgetItem(status))

                    # Formata o progresso para exibição
                    progress_int = qtde_produzida/qtde_pedido

                    progress_bar = QProgressBar(self)
                    progress_bar.setMinimum(0)
                    progress_bar.setMaximum(100)
                    progress_value = int(progress_int*100)
                    progress_bar.setValue(progress_value)

                    self.ui.Tb_ordens.setCellWidget(
                        i, 4, progress_bar
                    )

        except psycopg2.Error as e:
            QMessageBox.critical(self, "Erro no Banco de Dados",
                                 f"Falha ao carregar as ordens de produção: {e}")
            print(f"Erro no banco de dados: {e}")

    def dropEvent(self, event):
        linha_drag = self.ui.Tb_ordens.currentRow()
        linha_drop = self.ui.Tb_ordens.rowAt(int(event.position().y()))

        if linha_drag == linha_drop:
            return

        item_atual = self.ui.Tb_ordens.item(linha_drag, 0)
        nr_pedido_atual = item_atual.text() if item_atual else None

        item_anterior = self.ui.Tb_ordens.item(
            linha_drop - 1 if linha_drop > 0 else linha_drop, 0)
        nr_pedido_anterior = item_anterior.text() if item_anterior else None

        item_posterior = self.ui.Tb_ordens.item(
            linha_drop if linha_drop < self.ui.Tb_ordens.rowCount() - 1 else linha_drop - 1, 0)
        nr_pedido_posterior = item_posterior.text() if item_posterior else None

        if linha_drop == -1:
            item_anterior = self.ui.Tb_ordens.item(
                self.ui.Tb_ordens.rowCount() + linha_drop, 0)
            if item_anterior:
                nr_pedido_anterior = item_anterior.text()

            try:
                with self.db_connection.cursor(cursor_factory=psycopg2.extras.DictCursor) as cursor:
                    query = """
                        SELECT nr_pedido, id_sequencia FROM OrdemProducao WHERE nr_pedido = %s
                    """
                    cursor.execute(query, (nr_pedido_anterior,))
                    resultado = cursor.fetchone()

                    sequencia_anterior = float(resultado[1])
                    sequencia_atual = float(sequencia_anterior + 0.01)

                    success = atualiza_sequencia_atual(
                        self.db_connection, nr_pedido_atual, sequencia_atual)

                    if success:
                        QMessageBox.information(
                            self, "Sucesso", "Sequencia atualizada com sucesso!")
                        self.load_all_ordens_to_ui()
            except psycopg2.Error as e:
                QMessageBox.critical(
                    self, "Erro no Banco de Dados",
                    f"Falha ao carregar as ordens de produ o: {e}")
                print(f"Erro no banco de dados: {e}")
        else:
            if not (nr_pedido_atual and nr_pedido_anterior and nr_pedido_posterior):
                return

            try:
                with self.db_connection.cursor(cursor_factory=psycopg2.extras.DictCursor) as cursor:
                    query = "SELECT nr_pedido, id_sequencia FROM OrdemProducao WHERE nr_pedido IN (%s, %s, %s)"
                    cursor.execute(
                        query, (nr_pedido_atual, nr_pedido_anterior, nr_pedido_posterior))
                    resultados = cursor.fetchall()

                    sequencias = {r[0]: r[1] for r in resultados}

                    sequencia_atual = float(sequencias[nr_pedido_atual])
                    sequencia_anterior = float(sequencias[nr_pedido_anterior])
                    sequencia_posterior = float(
                        sequencias[nr_pedido_posterior])

                    if sequencia_anterior == sequencia_posterior and sequencia_atual > sequencia_anterior:
                        sequencia_atual = float(sequencia_anterior - 0.01)
                    elif sequencia_anterior == sequencia_posterior and sequencia_atual < sequencia_anterior:
                        sequencia_atual = float(sequencia_posterior + 0.01)
                    elif sequencia_anterior != sequencia_posterior and sequencia_atual > sequencia_anterior:
                        sequencia_atual = float(
                            (sequencia_anterior + sequencia_posterior) / 2)

                    success = atualiza_sequencia_atual(
                        self.db_connection, nr_pedido_atual, sequencia_atual)

                    if success:
                        QMessageBox.information(
                            self, "Sucesso", "Sequencia atualizada com sucesso!")
                        self.load_all_ordens_to_ui()

            except psycopg2.Error as e:
                QMessageBox.critical(
                    self, "Erro no Banco de Dados",
                    f"Falha ao carregar as ordens de produ o: {e}")
                print(f"Erro no banco de dados: {e}")


class Dialogue_Cadastro_Bobina(QDialog):
    def __init__(self, db_connection, parent=None):
        super().__init__()
        self.db_connection = db_connection
        self.ui = Cadastro_Bobina()
        self.ui.setupUi(self)

        self.machine_ip = get_local_ip()
        self.ui.Btn_Cadastra_bobina.setDisabled(True)
        self.ui.CB_status.addItems([
            "Ativa",
            "Inativa",
            "Encerrada"
        ])

        self.connect_signals()

        bobina_data = self.get_bobina_data()

        if bobina_data:
            self.load_bobina_to_ui(bobina_data)

    def get_bobina_data(self):
        """
        Busca os dados da bobina ativa no banco de dados.
        Retorna um dicionário (DictCursor) em vez de uma tupla.
        """
        if not self.db_connection:
            return None

        try:
            # Usa um DictCursor para acessar os dados por nome de coluna
            with self.db_connection.cursor(cursor_factory=psycopg2.extras.DictCursor) as cursor:
                query = """
                    SELECT * FROM Bobinas WHERE maquina = %s AND ativo = 'Ativa'
                """
                cursor.execute(query, (self.machine_ip,))
                bobina_data = cursor.fetchone()
                return bobina_data
        except psycopg2.Error as e:
            # Captura a exceção específica do psycopg2
            print(f'Erro ao buscar dados da bobina; {e}')
            return None

    def load_bobina_to_ui(self, bobina_data):
        """
        Carrega os dados da bobina (em formato de dicionário) na interface.
        """
        self.ui.LE_bitola.setText(str(bobina_data['bitola']))
        self.ui.LE_saldo_Inicial.setText(str(bobina_data['saldo_inicial']))
        self.ui.LE_saldo_atual.setText(str(bobina_data['saldo_atual']))
        self.ui.LE_lote.setText(str(bobina_data['lote']))
        self.ui.CB_status.setCurrentText(str(bobina_data['ativo']))

    def connect_signals(self):
        self.ui.Btn_Cadastra_bobina.clicked.connect(self.cadastrar_bobina)
        self.ui.Btn_limpa_bobina.clicked.connect(self.clear_all_fields)
        self.ui.Btn_cancela_bobina.clicked.connect(self.close_dialog)

    def clear_all_fields(self):
        self.ui.LE_bitola.clear()
        self.ui.LE_saldo_Inicial.clear()
        self.ui.LE_saldo_atual.clear()
        self.ui.LE_lote.clear()
        self.ui.CB_status.setCurrentIndex(0)

        self.ui.Btn_Cadastra_bobina.setDisabled(False)

    def cadastrar_bobina(self):
        bitola_mm = self.ui.LE_bitola.text()
        saldo_inicial = self.ui.LE_saldo_Inicial.text()
        lote = self.ui.LE_lote.text()
        local_ip = self.machine_ip
        ativo = self.ui.CB_status.currentText()

        if not bitola_mm or not saldo_inicial or not lote:
            QMessageBox.critical(
                self, "Erro", "Todos os campos devem ser preenchidos.")
            return

        try:
            bitola_mm = float(bitola_mm.replace(
                ",", ".")) if bitola_mm else None
            saldo_inicial = float(saldo_inicial.replace(
                ",", ".")) if saldo_inicial else None
        except ValueError:
            QMessageBox.critical(
                self, "Erro", "Bitola e Saldo Inicial devem ser valores numéricos.")
            return

        if ativo == "Ativa":
            try:
                with self.db_connection.cursor() as cursor:
                    query_update = """
                        UPDATE Bobinas
                        SET ativo = 'Inativo'
                        WHERE maquina = %s AND ativo = 'Ativa';
                    """
                    cursor.execute(query_update, (local_ip,))
                    self.db_connection.commit()
            except psycopg2.Error as e:
                self.db_connection.rollback()
                QMessageBox.critical(
                    self, "Erro", f"Erro ao atualizar o banco de dados: {e}")
                return

        bobina_data = {
            "maquina": local_ip,
            "bitola_mm": bitola_mm,
            "saldo_inicial": saldo_inicial,
            "lote": lote,
            "Status": ativo
        }

        success = add_bobina(self.db_connection, bobina_data)

        if success:
            self.accept()

    def close_dialog(self):
        self.close()


class Dialogue_Busca_Programa(QDialog):
    def __init__(self, db_connection, parent=None):
        super().__init__()

        if db_connection is None:
            raise ValueError("db_connection cannot be None")

        self.db_connection = db_connection
        self.ui = Busca_Programa()
        self.ui.setupUi(self)

        self.ui.tableWidget.setEditTriggers(
            QAbstractItemView.EditTrigger.NoEditTriggers
        )

        self.connect_signals()
        try:
            self.load_programs_to_table()
        except Exception as e:
            QMessageBox.critical(
                self, "Erro", f"Erro ao carregar a tabela de programas: {e}"
            )

    def connect_signals(self):
        self.ui.tableWidget.itemDoubleClicked.connect(self.select_program)
        self.ui.Btn_Carrega.clicked.connect(self.select_program_button)
        self.ui.Btn_Cancel.clicked.connect(self.close_dialog)
        self.ui.Btn_deleta.clicked.connect(self.delete_program)

    def close_dialog(self):
        self.close()

    def delete_program(self):
        selected_row = self.ui.tableWidget.currentRow()

        if selected_row >= 0:
            program_id_item = self.ui.tableWidget.item(selected_row, 0)

            program_id_item = int(program_id_item.text()
                                  ) if program_id_item else None

            if program_id_item:
                delete_selected_program(
                    self.db_connection, program_id_item
                )
                QMessageBox.information(
                    self, "Sucesso", "Programa deletado com sucesso!"
                )
                self.load_programs_to_table()

    def select_program(self, item):
        row = item.row()
        program_id_item = self.ui.tableWidget.item(row, 0)
        if program_id_item is not None:
            try:
                self.program_id_selected = int(program_id_item.text())
            except ValueError:
                print(
                    f"Erro ao converter o valor da célula para inteiro: {program_id_item.text()}")
                return
            print(f" Programa selecionado com ID: {self.program_id_selected}")
            self.accept()

    def select_program_button(self):
        selected_row = self.ui.tableWidget.currentRow()
        if selected_row >= 0:
            program_id_item = self.ui.tableWidget.item(selected_row, 0)
            self.program_id_selected = program_id_item
            print(f" Programa selecionado com ID: {self.program_id_selected}")
            self.accept()
        else:
            QMessageBox.critical(self, "ERRO.", "Nenhum Programa selecionado.")

    def load_programs_to_table(self):
        # 1. Obter os dados do banco de dados
        programs_data = get_all_programs_data(self.db_connection)

        # 2. Configurar a tabela (assumindo que você tem um QTableWidget chamado 'tableWidget')
        table = self.ui.tableWidget
        table.setRowCount(len(programs_data))

        # 3. Preencher a tabela com os dados
        for row_idx, program in enumerate(programs_data):
            table.setItem(row_idx, 0, QTableWidgetItem(
                str(program["id_programa"])))
            table.setItem(row_idx, 1, QTableWidgetItem(
                str(program["bitola_mm"])))
            table.setItem(row_idx, 2, QTableWidgetItem(
                program["nome_programa"]))

        # Ajustar o tamanho das colunas para o conteúdo
        table.resizeColumnsToContents()


class Dialogue_NewProgram(QDialog):
    def __init__(self, db_connection):
        super().__init__()

        self.db_connection = db_connection

        self.ui = Cadastro_Programa()
        self.ui.setupUi(self)

        self.connect_signals()
        self.ui.CB_Tipo_estribo.addItems([
            "Padrão Quadrado",
            "Padrão Retangular",
            "Padrão Triangular",
            "Padrão Circular",
            "Especial",
        ])

    def connect_signals(self):
        self.ui.buttonBox.accepted.connect(self.save_data)
        self.ui.buttonBox.rejected.connect(self.reject)

    def save_data(self):
        nome_programa = self.ui.LE_Prog_name.text()
        bitola_mm = self.ui.LE_Bitola.text()
        tipo_estribo = self.ui.CB_Tipo_estribo.currentText()
        raio_str = self.ui.LE_Raio.text()

        try:
            bitola_mm = float(bitola_mm.replace(",", "."))
            raio = float(raio_str.replace(",", "."))
        except ValueError:
            QMessageBox.warning(
                self, "Entrada Inválida", "Bitola e Raio devem ser valores numéricos."
            )
            return  # Sai da função se a conversão falhar
        program_data = {
            "nome_programa": nome_programa,
            "bitola_mm": bitola_mm,
            "tipo_estribo": tipo_estribo,
            "raio": raio,
        }
        add_program(self.db_connection, program_data)
        self.accept()


class Dialogue_Manutencao(QDialog):
    def __init__(self):
        super().__init__()

        self.ui = Ui_Dialog_Manutencao()
        self.ui.setupUi(self)


if __name__ == "__main__":
    import sys
    app = QApplication(sys.argv)
    db_connection_for_login = False

    db_config = load_db_config()
    if db_config:
        db_connection_for_login = create_connection(
            db_config['db_name'],
            db_config['db_user'],
            db_config['db_password'],
            db_config['db_host'],
            db_config['db_port']
        )

    if not db_connection_for_login:
        QMessageBox.critical(
            None,
            "Erro ao conectar ao banco de dados",
            "Nao foi possivel conectar ao banco de dados.",
        )
        sys.exit(1)

    # 2. Cria e exibe a janela de login
    login_dialog = LoginDialog(db_connection_for_login)

    if login_dialog.exec() == QDialog.DialogCode.Accepted:
        print("Login bem-sucedido!")
        user_data = login_dialog.user_data

        splash_pix = QPixmap("./logo/logo5.png")
        splash = QSplashScreen(splash_pix)
        splash.show()

        app.processEvents
        print("Iniciando Programa...")
        time.sleep(2)
        print("Iniciando a janela principal...")

        main_window = MainWindow(user_data)
        main_window.show()
        sys.exit(app.exec())
    else:
        print("Login cancelado.")
        db_connection_for_login.close()
        sys.exit(0)

    # app = QApplication(sys.argv)

    # splash_pix = QPixmap("./logo/logo4.png")
    # splash = QSplashScreen(splash_pix)
    # splash.show()

    # app.processEvents
    # print("Iniciando Programa...")
    # time.sleep(2)
    # print("Iniciando a janela principal...")

    # window = MainWindow()
    # # apply_stylesheet(app, theme="dark_teal.xml")

    # # splash.finish(window)
    # window.show()
    # sys.exit(app.exec())
