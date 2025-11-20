import bcrypt
import psycopg2.extras
from PyQt6.QtWidgets import QDialog, QMessageBox
from PyQt6.QtGui import QIcon, QPixmap
from PyQt6 import QtCore, QtWidgets

# Importa a interface do usuário gerada pelo Qt Designer
from ui_files.Ui_Dialog_Login import Ui_Dialog as Login_Dialog

# Importa as funções de segurança e banco de dados
from security import hash_password, check_password, get_user_by_username, add_user
from database_manager import count_users


class LoginDialog(QDialog):
    def __init__(self, db_connection, parent=None, user_data=None):
        super().__init__(parent)
        self.ui = Login_Dialog()
        self.ui.setupUi(self)
        self.db_connection = db_connection
        self.user_data = user_data  # Para armazenar os dados do usuário autenticado

        icon = QIcon()
        icon.addPixmap(QPixmap("./logo/logo4.png"),
                       QIcon.Mode.Normal, QIcon.State.Off)

        self.ui.LE_login_user.setFocus()

        self.setWindowIcon(icon)

        # Configurações iniciais da UI
        self.setup_ui_elements(user_data)

        self.add_permissions()

        # Conectar os sinais
        self.connect_signals()

    def add_permissions(self):
        self.ui.CB_signin_permissions.addItems(['Admin', 'Operador'])

    def setup_ui_elements(self, user_data):
        # Ocultar btn de adicionar usuário
        self.ui.Btn_add_new.setVisible(False)

        user_count = count_users(self.db_connection)
        is_first_user = (user_count == 0)

        if is_first_user:
            # Se não houver usuários, o botão deve ser visível para permitir o cadastro do primeiro Admin
            self.ui.Btn_add_new.setVisible(True)
        elif user_data and user_data.get('permissao') == 'Admin' and user_data.get('is_active'):
            # Se houver usuários, o botão só será visível se o usuário logado for um Admin ativo
            self.ui.Btn_add_new.setVisible(True)

        # print(user_data)

        # user = self.get_user_attr(user_data)
        # if user:
        #     if user.permission == 'Admin' and user.active:
        #         self.ui.Btn_add_new.setVisible(True)
        # if user_data:
        #     permission = user_data[6]
        #     if permission == 'Admin':
        #         self.ui.Btn_add_new.setVisible(True)

        # user_count = count_users(self.db_connection)
        # if user_count == 0:
        #     self.ui.Btn_add_new.setVisible(True)
        # else:
        #     self.ui.Btn_add_new.setVisible(False)

        # Mudar para a página de login por padrão
        self.ui.stackedWidget.setCurrentWidget(self.ui.page)

        # Ocultar os campos de senha no cadastro
        self.ui.LE_sigin_password1.setEchoMode(
            QtWidgets.QLineEdit.EchoMode.Password)
        self.ui.LE_sigin_password2.setEchoMode(
            QtWidgets.QLineEdit.EchoMode.Password)

        # Configurar os ícones (verifique se os caminhos estão corretos)
        icon = QIcon()
        icon.addPixmap(QPixmap("./logo/olho.png"),
                       QIcon.Mode.Normal, QIcon.State.Off)
        self.ui.Btn_view_password.setIcon(icon)
        self.ui.Btn_view_password_2.setIcon(icon)
        self.ui.Btn_view_password_3.setIcon(icon)

    def connect_signals(self):
        # Botões do QDialogButtonBox (Ok e Cancelar)
        self.ui.buttonBox.accepted.connect(self.on_login_ok)
        self.ui.buttonBox.rejected.connect(self.reject)

        # Botão para mostrar/esconder a senha na tela de login
        self.ui.Btn_view_password.toggled.connect(
            self.toggle_login_password_visibility)

        # Botões para mostrar/esconder a senha na tela de cadastro
        self.ui.Btn_view_password_2.toggled.connect(
            lambda checked: self.toggle_register_password_visibility(2, checked))
        self.ui.Btn_view_password_3.toggled.connect(
            lambda checked: self.toggle_register_password_visibility(3, checked))

        # Link para a página de cadastro
        self.ui.Btn_add_new.clicked.connect(self.on_register_link_clicked)

    def on_login_ok(self):
        username = self.ui.LE_login_user.text()
        password = self.ui.LE_login_password.text()

        print("Login button clicked")
        print(f"Username: {username}, Password: {password}")

        if not username or not password:
            QMessageBox.warning(
                self, "Login", "Por favor, preencha todos os campos.")
            return

        # 1. Buscar usuário no banco de dados
        user = get_user_by_username(self.db_connection, username)

        if user:
            print(f"User found: {user}")
            # 2. Verificar a senha
            password_hash_from_db = user.get('password_hash')
            print(f"Password hash from DB: {password_hash_from_db}")
            if check_password(password, password_hash_from_db):
                # 3. Sucesso!
                print("Login successful")
                self.user_data = user  # Salvar dados do usuário
                self.accept()
            else:
                print("Incorrect password")
                QMessageBox.critical(self, "Login", "Senha incorreta.")
        else:
            print("User not found")
            QMessageBox.critical(self, "Login", "Usuário não encontrado.")

    def toggle_login_password_visibility(self, checked):
        if checked:
            self.ui.LE_login_password.setEchoMode(
                QtWidgets.QLineEdit.EchoMode.Password)
            icon = QIcon()
            icon.addPixmap(QPixmap("./logo/olho.png"),
                           QIcon.Mode.Normal, QIcon.State.Off)
            self.ui.Btn_view_password.setIcon(icon)
        else:
            self.ui.LE_login_password.setEchoMode(
                QtWidgets.QLineEdit.EchoMode.Normal)
            icon = QIcon()
            icon.addPixmap(QPixmap("./logo/ver.png"),
                           QIcon.Mode.Normal, QIcon.State.Off)
            self.ui.Btn_view_password.setIcon(icon)

    def toggle_register_password_visibility(self, element, checked):
        if element == 2:
            if checked:
                self.ui.LE_sigin_password1.setEchoMode(
                    QtWidgets.QLineEdit.EchoMode.Password)
                # You have two if statements for the same thing here, let's fix it.
                icon = QIcon()
                icon.addPixmap(QPixmap("./logo/olho.png"),
                               QIcon.Mode.Normal, QIcon.State.Off)
                self.ui.Btn_view_password_2.setIcon(icon)
            else:
                self.ui.LE_sigin_password1.setEchoMode(
                    QtWidgets.QLineEdit.EchoMode.Normal)
                icon = QIcon()
                icon.addPixmap(QPixmap("./logo/ver.png"),
                               QIcon.Mode.Normal, QIcon.State.Off)
                self.ui.Btn_view_password_2.setIcon(icon)
        elif element == 3:
            if checked:
                self.ui.LE_sigin_password2.setEchoMode(
                    QtWidgets.QLineEdit.EchoMode.Password)
                icon = QIcon()
                icon.addPixmap(QPixmap("./logo/olho.png"),
                               QIcon.Mode.Normal, QIcon.State.Off)
                self.ui.Btn_view_password_3.setIcon(icon)
            else:
                self.ui.LE_sigin_password2.setEchoMode(
                    QtWidgets.QLineEdit.EchoMode.Normal)
                icon = QIcon()
                icon.addPixmap(QPixmap("./logo/ver.png"),
                               QIcon.Mode.Normal, QIcon.State.Off)
                self.ui.Btn_view_password_3.setIcon(icon)

        # if checked:
        #     self.ui.lineEdit_3.setEchoMode(
        #         QtWidgets.QLineEdit.EchoMode.Password)
        #     self.ui.lineEdit_4.setEchoMode(
        #         QtWidgets.QLineEdit.EchoMode.Password)
        # else:
        #     self.ui.lineEdit_3.setEchoMode(QtWidgets.QLineEdit.EchoMode.Normal)
        #     self.ui.lineEdit_4.setEchoMode(QtWidgets.QLineEdit.EchoMode.Normal)

    def on_register_link_clicked(self, event):
        self.ui.stackedWidget.setCurrentWidget(self.ui.page_2)
        # Desconecta o sinal de login e conecta o de cadastro
        self.ui.buttonBox.accepted.disconnect()
        self.ui.buttonBox.accepted.connect(self.on_register_ok)

    def on_register_ok(self):
        username = self.ui.LE_sigin_user.text()
        password = self.ui.LE_sigin_password1.text()
        confirm_password = self.ui.LE_sigin_password2.text()
        first_name = self.ui.LE_sigin_first_name.text()
        last_name = self.ui.LE_sigin_last_name.text()
        permissao = self.ui.CB_signin_permissions.currentText()

        # Validação de campos
        if not all([username, password, confirm_password, first_name, last_name]):
            QMessageBox.warning(
                self, "Cadastro", "Por favor, preencha todos os campos.")
            return

        if password != confirm_password:
            QMessageBox.warning(self, "Cadastro", "As senhas não coincidem.")
            return

        # Criptografar a senha
        hashed_password = hash_password(password)

        user_data = {
            "username": username,
            "password_hash": hashed_password,
            "first_name": first_name,
            "last_name": last_name,
            "is_active": True,
            "permissao": permissao
        }

        print(user_data)

        success = add_user(self.db_connection, user_data)

        if success:
            QMessageBox.information(
                self, "Cadastro", "Usuário cadastrado com sucesso!")
            self.accept()
        else:
            QMessageBox.critical(
                self, "Cadastro", "Falha ao cadastrar o usuário. O nome de usuário pode já existir.")
