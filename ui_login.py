import sys

from PyQt5.QtCore import QObject, QThread, QTimer, Qt, pyqtSignal
from PyQt5.QtWidgets import (
    QApplication,
    QComboBox,
    QCompleter,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from db_helper import DBHelper
from theme import (
    SCUT_COLORS,
    SCUT_QSS,
    create_scut_logo_lockup,
    create_section_header,
    create_surface_card,
    set_button_variant,
)
from ui_admin import AdminWindow
from ui_student import StudentWindow
from ui_teacher import TeacherWindow


class BootstrapWorker(QObject):
    finished = pyqtSignal(bool, str)

    def run(self):
        db = DBHelper()
        if db.config_error:
            self.finished.emit(False, db.config_error)
            return

        ok, message = db.init_database()
        if not ok:
            self.finished.emit(False, message)
            return

        ok, message = db.init_colleges()
        self.finished.emit(ok, message)


class LoginWindow(QWidget):
    LOGIN_WIDTH = 1280
    LOGIN_HEIGHT = 820

    def __init__(self):
        super().__init__()
        self.db = DBHelper()
        self.current_role_widget = None
        self.bootstrap_thread = None
        self.bootstrap_worker = None
        self.bootstrap_context = {"show_success": False, "interactive": False}
        self.init_ui()
        self.populate_database_form()
        QTimer.singleShot(0, self.bootstrap_database_async)

    def init_ui(self):
        self.setObjectName("AppWindow")
        self.setWindowTitle("高校学籍管理与教务数据安全系统")
        self.resize(self.LOGIN_WIDTH, self.LOGIN_HEIGHT)
        self.setMinimumSize(1100, 760)
        self.setStyleSheet(SCUT_QSS)

        self.stacked_widget = QStackedWidget(self)
        self.login_widget = QWidget()
        self.register_widget = QWidget()

        self.setup_login_ui()
        self.setup_register_ui()

        self.stacked_widget.addWidget(self.login_widget)
        self.stacked_widget.addWidget(self.register_widget)

        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(18, 18, 18, 18)
        main_layout.addWidget(self.stacked_widget)

    def setup_login_ui(self):
        page_layout = QHBoxLayout(self.login_widget)
        page_layout.setContentsMargins(0, 0, 0, 0)
        page_layout.setSpacing(18)

        page_layout.addWidget(self.build_brand_panel(), 11)
        page_layout.addWidget(self.build_login_panel(), 10)

    def build_brand_panel(self):
        panel, layout = create_surface_card("LoginHero", padding=36)
        layout.setSpacing(22)

        eyebrow = QLabel("SCUT ACADEMIC DATA PLATFORM")
        eyebrow.setObjectName("HeroEyebrow")
        layout.addWidget(eyebrow)

        layout.addWidget(create_scut_logo_lockup(on_dark=True, compact=False))

        title = QLabel("高校学籍管理与教务数据安全系统")
        title.setObjectName("HeroTitle")
        title.setWordWrap(True)
        layout.addWidget(title)

        subtitle = QLabel(
            "围绕华南理工大学视觉气质打造的现代化教务工作台，"
            "聚合学生、教师、教务员三端入口，并保留现有全部业务流程与数据能力。"
        )
        subtitle.setObjectName("HeroSubtitle")
        subtitle.setWordWrap(True)
        layout.addWidget(subtitle)

        highlight_card, highlight_layout = create_surface_card("SurfaceCard", padding=22)
        highlight_card.setStyleSheet(
            "QFrame#SurfaceCard { background: rgba(255,255,255,0.12); border: 1px solid rgba(255,255,255,0.18); border-radius: 22px; }"
            "QLabel { background: transparent; color: white; }"
        )
        features = [
            "统一三端商业化仪表盘风格",
            "登录页内置数据库连接配置与测试入口",
            "原有学籍、排课、选课、成绩、安全功能全部保留",
        ]
        for text in features:
            row = QLabel(f"• {text}")
            row.setWordWrap(True)
            row.setStyleSheet("font-size: 14px; color: rgba(255,255,255,0.92);")
            highlight_layout.addWidget(row)
        layout.addWidget(highlight_card)

        status_pill = QLabel("SCUT · 商业化现代 UI 版")
        status_pill.setObjectName("MetaPill")
        layout.addWidget(status_pill, 0, Qt.AlignLeft)
        layout.addStretch()
        return panel

    def build_login_panel(self):
        wrapper = QWidget()
        wrapper_layout = QVBoxLayout(wrapper)
        wrapper_layout.setContentsMargins(0, 0, 0, 0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)

        container = QWidget()
        container_layout = QVBoxLayout(container)
        container_layout.setContentsMargins(0, 0, 0, 0)
        container_layout.setSpacing(18)

        auth_card, auth_layout = create_surface_card("SurfaceCard", padding=28)
        auth_layout.addWidget(create_section_header("欢迎登录", "请选择身份并输入账号密码，进入对应的业务工作台。"))

        status_row = QFrame()
        status_row.setObjectName("ToolbarCard")
        status_layout = QHBoxLayout(status_row)
        status_layout.setContentsMargins(18, 14, 18, 14)
        status_layout.setSpacing(16)

        self.db_source_label = QLabel("--")
        self.db_source_label.setObjectName("MetaPill")
        self.db_source_label.setStyleSheet(
            "QLabel#MetaPill { color: #A61B29; background: #FBEAEC; border: 1px solid #EBC8CE; }"
        )
        self.db_status_label = QLabel("")
        self.db_status_label.setWordWrap(True)
        self.db_status_label.setObjectName("SectionDescription")
        status_layout.addWidget(self.db_source_label, 0, Qt.AlignTop)
        status_layout.addWidget(self.db_status_label, 1)
        auth_layout.addWidget(status_row)

        self.login_role = QComboBox()
        self.login_role.addItems(["学生 - student", "教师 - teacher", "教务员 - admin"])
        self.login_user = QLineEdit()
        self.login_user.setPlaceholderText("请输入用户名、学号或工号")
        self.login_pwd = QLineEdit()
        self.login_pwd.setPlaceholderText("请输入登录密码")
        self.login_pwd.setEchoMode(QLineEdit.Password)

        login_form = QFormLayout()
        login_form.setLabelAlignment(Qt.AlignLeft)
        login_form.setHorizontalSpacing(18)
        login_form.setVerticalSpacing(14)
        login_form.addRow("登录身份", self.login_role)
        login_form.addRow("账号", self.login_user)
        login_form.addRow("密码", self.login_pwd)
        auth_layout.addLayout(login_form)

        button_row = QHBoxLayout()
        button_row.setSpacing(12)
        self.btn_login = QPushButton("进入系统")
        set_button_variant(self.btn_login, "primary")
        self.btn_login.clicked.connect(self.handle_login)

        self.btn_register_switch = QPushButton("新用户注册")
        set_button_variant(self.btn_register_switch, "secondary")
        self.btn_register_switch.clicked.connect(lambda: self.stacked_widget.setCurrentIndex(1))

        button_row.addWidget(self.btn_login)
        button_row.addWidget(self.btn_register_switch)
        auth_layout.addLayout(button_row)

        db_card, db_layout = create_surface_card("SectionCard", padding=26)
        db_layout.addWidget(create_section_header("数据库连接配置", "可直接在登录页修改并测试数据库连接，无需再手动改源码或配置文件。"))

        form = QFormLayout()
        form.setHorizontalSpacing(18)
        form.setVerticalSpacing(12)

        self.db_host_input = QLineEdit()
        self.db_host_input.setPlaceholderText("例如 127.0.0.1 或服务器 IP")
        self.db_port_input = QLineEdit()
        self.db_port_input.setPlaceholderText("例如 5432")
        self.db_name_input = QLineEdit()
        self.db_name_input.setPlaceholderText("数据库名")
        self.db_user_input = QLineEdit()
        self.db_user_input.setPlaceholderText("数据库用户名")
        self.db_password_input = QLineEdit()
        self.db_password_input.setPlaceholderText("数据库密码")
        self.db_password_input.setEchoMode(QLineEdit.Password)

        form.addRow("Host 地址", self.db_host_input)
        form.addRow("端口", self.db_port_input)
        form.addRow("数据库名", self.db_name_input)
        form.addRow("用户名", self.db_user_input)
        form.addRow("密码", self.db_password_input)
        db_layout.addLayout(form)

        self.db_apply_hint = QLabel("保存后将同时更新运行配置与本地配置文件，并立即尝试重新初始化系统表。")
        self.db_apply_hint.setObjectName("SubtleHint")
        self.db_apply_hint.setWordWrap(True)
        db_layout.addWidget(self.db_apply_hint)

        db_button_row = QHBoxLayout()
        db_button_row.setSpacing(12)

        self.btn_test = QPushButton("测试连接")
        set_button_variant(self.btn_test, "secondary")
        self.btn_test.clicked.connect(self.test_database_connection)

        self.btn_save = QPushButton("保存并应用")
        set_button_variant(self.btn_save, "success")
        self.btn_save.clicked.connect(self.save_database_configuration)

        db_button_row.addWidget(self.btn_test)
        db_button_row.addWidget(self.btn_save)
        db_layout.addLayout(db_button_row)

        container_layout.addWidget(auth_card)
        container_layout.addWidget(db_card)
        container_layout.addStretch()

        scroll.setWidget(container)
        wrapper_layout.addWidget(scroll)
        return wrapper

    def setup_register_ui(self):
        page_layout = QHBoxLayout(self.register_widget)
        page_layout.setContentsMargins(0, 0, 0, 0)
        page_layout.setSpacing(18)

        page_layout.addWidget(self.build_brand_panel(), 11)

        wrapper = QWidget()
        wrapper_layout = QVBoxLayout(wrapper)
        wrapper_layout.setContentsMargins(0, 0, 0, 0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)

        container = QWidget()
        container_layout = QVBoxLayout(container)
        container_layout.setContentsMargins(0, 0, 0, 0)

        register_card, register_layout = create_surface_card("SurfaceCard", padding=28)
        register_layout.addWidget(create_section_header("用户注册", "保留原有注册逻辑，仅升级为更完整、更专业的表单体验。"))

        self.reg_role = QComboBox()
        self.reg_role.addItems(["student", "teacher", "admin"])
        self.reg_user = QLineEdit(placeholderText="自定义登录用户名")
        self.reg_pwd = QLineEdit(placeholderText="登录密码")
        self.reg_pwd.setEchoMode(QLineEdit.Password)
        self.reg_pwd.textChanged.connect(self.update_password_strength_hint)
        self.reg_name = QLineEdit(placeholderText="真实姓名")
        self.reg_gender = QComboBox()
        self.reg_gender.addItems(["男", "女"])
        self.reg_id = QLineEdit(placeholderText="学号 / 工号（教务员可不填）")
        self.reg_phone = QLineEdit(placeholderText="手机号（可选）")
        self.reg_email = QLineEdit(placeholderText="邮箱（可选）")
        self.reg_id_card = QLineEdit(placeholderText="身份证号（可选）")

        self.reg_college = QComboBox()
        self.reg_college.setEditable(True)
        self.reg_college.setPlaceholderText("可输入关键词搜索学院")
        self.college_data = []

        register_form = QFormLayout()
        register_form.setHorizontalSpacing(18)
        register_form.setVerticalSpacing(12)
        register_form.addRow("身份", self.reg_role)
        register_form.addRow("所属学院", self.reg_college)
        register_form.addRow("登录账号", self.reg_user)
        register_form.addRow("登录密码", self.reg_pwd)

        self.reg_pwd_hint = QLabel("密码规则：至少 8 位，包含字母和数字，且不能是常见弱口令。")
        self.reg_pwd_hint.setWordWrap(True)
        self.reg_pwd_hint.setObjectName("SubtleHint")
        register_form.addRow("", self.reg_pwd_hint)

        register_form.addRow("姓名", self.reg_name)
        register_form.addRow("性别", self.reg_gender)
        register_form.addRow("学号 / 工号", self.reg_id)
        register_form.addRow("手机号", self.reg_phone)
        register_form.addRow("邮箱", self.reg_email)
        register_form.addRow("身份证号", self.reg_id_card)
        register_layout.addLayout(register_form)

        btn_layout = QHBoxLayout()
        btn_layout.setSpacing(12)

        btn_submit = QPushButton("提交注册")
        set_button_variant(btn_submit, "primary")
        btn_submit.clicked.connect(self.handle_register)

        btn_back = QPushButton("返回登录")
        set_button_variant(btn_back, "secondary")
        btn_back.clicked.connect(lambda: self.stacked_widget.setCurrentIndex(0))

        btn_layout.addWidget(btn_submit)
        btn_layout.addWidget(btn_back)
        register_layout.addLayout(btn_layout)

        container_layout.addWidget(register_card)
        container_layout.addStretch()
        scroll.setWidget(container)
        wrapper_layout.addWidget(scroll)
        page_layout.addWidget(wrapper, 10)

        self.refresh_college_options()
        self.update_password_strength_hint()

    def populate_database_form(self):
        status = self.db.get_configuration_status()
        self.db_host_input.setText(str(status.get("host", "")))
        self.db_port_input.setText(str(status.get("port", "")))
        self.db_name_input.setText(str(status.get("database", "")))
        self.db_user_input.setText(str(status.get("user", "")))
        self.db_password_input.setText(self.db.password)
        self.update_database_status(status)

    def update_database_status(self, status=None, message=None, ok=None):
        status = status or self.db.get_configuration_status()
        source = status.get("config_source", "unknown")
        self.db_source_label.setText(f"当前来源：{source}")

        if message is None:
            if status.get("config_ok"):
                message = (
                    f"当前目标：{status.get('host')}:{status.get('port')} / "
                    f"{status.get('database')} / {status.get('user')}"
                )
                ok = True
            else:
                message = status.get("config_error", "数据库配置尚未完成。")
                ok = False

        if ok is None:
            color = SCUT_COLORS["muted"]
        else:
            color = SCUT_COLORS["success"] if ok else SCUT_COLORS["danger"]
        self.db_status_label.setStyleSheet(
            f"color: {color}; font-size: 13px; background: transparent;"
        )
        self.db_status_label.setText(message)

    def current_db_form_values(self):
        return {
            "host": self.db_host_input.text().strip(),
            "port": self.db_port_input.text().strip(),
            "database": self.db_name_input.text().strip(),
            "user": self.db_user_input.text().strip(),
            "password": self.db_password_input.text(),
        }

    def set_bootstrap_busy(self, busy, status_message=None):
        for widget in [self.btn_test, self.btn_save]:
            widget.setEnabled(not busy)
        if status_message:
            self.update_database_status(message=status_message, ok=None if busy else True)

    def test_database_connection(self):
        config = self.current_db_form_values()
        ok, message = self.db.test_connection(**config)
        self.update_database_status(message=message, ok=ok)
        if ok:
            QMessageBox.information(self, "连接测试成功", message)
        else:
            QMessageBox.warning(self, "连接测试失败", message)

    def save_database_configuration(self):
        config = self.current_db_form_values()
        ok, message = self.db.save_database_config(**config)
        if not ok:
            self.update_database_status(message=message, ok=False)
            QMessageBox.warning(self, "保存失败", message)
            return

        self.update_database_status(message=message, ok=True)
        self.bootstrap_database_async(show_success=True, interactive=True)

    def handle_login(self):
        role_str = self.login_role.currentText().split(" - ")[1]
        login_id = self.login_user.text().strip()
        password = self.login_pwd.text().strip()

        if not login_id or not password:
            QMessageBox.warning(self, "错误", "账号或密码不能为空。")
            return

        self.btn_login.setEnabled(False)
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            result = self.db.login_user(login_id, password, role_str)
            if not result.get("success"):
                QMessageBox.warning(self, "登录失败", result.get("message", "账号、密码或身份错误。"))
                return

            user = result["user"]
            specific_id = user["specific_id"]

            if role_str == "admin":
                self.resize(1500, 960)
                self.open_role_window(AdminWindow(admin_id=specific_id, user_context=user))
            elif role_str == "teacher":
                self.resize(1460, 920)
                self.open_role_window(TeacherWindow(specific_id, user_context=user))
            else:
                self.resize(1440, 920)
                self.open_role_window(StudentWindow(specific_id, user_context=user))
        finally:
            QApplication.restoreOverrideCursor()
            self.btn_login.setEnabled(True)

    def handle_register(self):
        role = self.reg_role.currentText()
        username = self.reg_user.text().strip()
        password = self.reg_pwd.text().strip()
        name = self.reg_name.text().strip()
        gender = self.reg_gender.currentText()
        specific_id = self.reg_id.text().strip()
        phone = self.reg_phone.text().strip()
        email = self.reg_email.text().strip()
        id_card_no = self.reg_id_card.text().strip()
        college_id = self.reg_college.currentData()

        if not all([username, password, name]):
            QMessageBox.warning(self, "错误", "请填写完整必填信息。")
            return

        if not college_id:
            QMessageBox.warning(self, "错误", "请从下拉列表中选择一个有效学院。")
            return

        success, msg = self.db.register(
            username,
            password,
            role,
            specific_id,
            name,
            gender,
            college_id,
            phone=phone,
            email=email,
            id_card_no=id_card_no,
        )
        if success:
            QMessageBox.information(self, "注册成功", "注册成功，请返回登录。")
            self.reg_user.clear()
            self.reg_pwd.clear()
            self.reg_name.clear()
            self.reg_id.clear()
            self.reg_phone.clear()
            self.reg_email.clear()
            self.reg_id_card.clear()
            self.stacked_widget.setCurrentIndex(0)
        else:
            QMessageBox.warning(self, "注册失败", msg)

    def update_password_strength_hint(self):
        if not hasattr(self, "reg_pwd"):
            return

        password = self.reg_pwd.text()
        if not password:
            self.reg_pwd_hint.setText("密码规则：至少 8 位，包含字母和数字，且不能是常见弱口令。")
            self.reg_pwd_hint.setStyleSheet("color: #5F6B7A; font-size: 12px; background: transparent;")
            return

        ok, message = self.db.auth_security.validate_password_strength(password)
        color = SCUT_COLORS["success"] if ok else SCUT_COLORS["danger"]
        self.reg_pwd_hint.setText(("当前密码可用：" if ok else "当前密码不合规：") + message)
        self.reg_pwd_hint.setStyleSheet(
            f"color: {color}; font-size: 12px; font-weight: 700; background: transparent;"
        )

    def bootstrap_database_async(self, show_success=False, interactive=False):
        if self.bootstrap_thread is not None:
            return

        self.bootstrap_context = {"show_success": show_success, "interactive": interactive}
        self.set_bootstrap_busy(True, "正在后台检查数据库结构，请稍候…")

        self.bootstrap_worker = BootstrapWorker()
        self.bootstrap_thread = QThread(self)
        self.bootstrap_worker.moveToThread(self.bootstrap_thread)
        self.bootstrap_thread.started.connect(self.bootstrap_worker.run)
        self.bootstrap_worker.finished.connect(self.on_bootstrap_finished)
        self.bootstrap_worker.finished.connect(self.bootstrap_thread.quit)
        self.bootstrap_worker.finished.connect(self.bootstrap_worker.deleteLater)
        self.bootstrap_thread.finished.connect(self.bootstrap_thread.deleteLater)
        self.bootstrap_thread.finished.connect(self._clear_bootstrap_handles)
        self.bootstrap_thread.start()

    def _clear_bootstrap_handles(self):
        self.bootstrap_thread = None
        self.bootstrap_worker = None

    def on_bootstrap_finished(self, ok, msg):
        context = self.bootstrap_context
        self.set_bootstrap_busy(False)
        if not ok:
            self.update_database_status(message=msg, ok=False)
            if context["interactive"]:
                QMessageBox.warning(self, "数据库初始化失败", msg)
            return False

        self.refresh_college_options()
        self.update_database_status(message="数据库配置有效，系统表与学院数据已就绪。", ok=True)
        if context["show_success"]:
            self.populate_database_form()
        if context["interactive"]:
            QMessageBox.information(self, "配置已应用", "数据库配置保存完成，系统已重新初始化并可继续使用。")
        return True

    def bootstrap_database(self, show_success=False):
        if self.db.config_error:
            self.update_database_status(message=self.db.config_error, ok=False)
            QMessageBox.warning(self, "配置错误", self.db.config_error)
            return False

        ok, msg = self.db.init_database()
        if not ok:
            self.update_database_status(message=msg, ok=False)
            QMessageBox.warning(self, "数据库初始化失败", msg)
            return False

        ok, msg = self.db.init_colleges()
        if not ok:
            self.update_database_status(message=msg, ok=False)
            QMessageBox.warning(self, "学院数据初始化失败", msg)
            return False

        self.refresh_college_options()
        self.update_database_status(message="数据库配置有效，系统表与学院数据已就绪。", ok=True)
        if show_success:
            self.populate_database_form()
        return True

    def refresh_college_options(self):
        if not hasattr(self, "reg_college"):
            return

        current_text = self.reg_college.currentText().strip()
        self.reg_college.clear()
        self.college_data = self.db.get_all_colleges()

        college_names = []
        for cid, cname in self.college_data:
            self.reg_college.addItem(cname, cid)
            college_names.append(cname)

        completer = QCompleter(college_names)
        completer.setFilterMode(Qt.MatchContains)
        completer.setCaseSensitivity(Qt.CaseInsensitive)
        self.reg_college.setCompleter(completer)

        if current_text:
            self.reg_college.setCurrentText(current_text)

    def open_role_window(self, widget):
        if self.current_role_widget is not None:
            self.stacked_widget.removeWidget(self.current_role_widget)
            self.current_role_widget.deleteLater()

        self.current_role_widget = widget
        self.stacked_widget.addWidget(widget)
        self.stacked_widget.setCurrentWidget(widget)


if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    window = LoginWindow()
    window.show()
    sys.exit(app.exec_())
