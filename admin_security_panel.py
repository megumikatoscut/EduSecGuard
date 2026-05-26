"""教务员端的数据安全中心组件。"""

from PyQt5.QtCore import QDate, Qt
from PyQt5.QtGui import QColor
from PyQt5.QtWidgets import (
    QDateEdit,
    QFileDialog,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QTextEdit,
    QVBoxLayout,
    QWidget,
    QComboBox,
    QHeaderView,
)


class AdminSecurityPanel(QWidget):
    """数据安全中心页面。"""

    def __init__(self, db, parent=None):
        super().__init__(parent)
        self.db = db
        self.metric_labels = {}
        self.init_ui()
        self.refresh_all()

    def init_ui(self):
        """构建安全中心界面。"""
        layout = QVBoxLayout(self)
        self.inner_tabs = QTabWidget()

        self.tab_overview = QWidget()
        self.tab_audit = QWidget()
        self.tab_alerts = QWidget()
        self.tab_protection = QWidget()
        self.tab_backup = QWidget()
        self.tab_demo = QWidget()
        self.tab_profile_changes = QWidget()

        self.setup_overview_tab()
        self.setup_audit_tab()
        self.setup_alerts_tab()
        self.setup_protection_tab()
        self.setup_backup_tab()
        self.setup_demo_tab()
        self.setup_profile_changes_tab()

        self.inner_tabs.addTab(self.tab_overview, "安全总览")
        self.inner_tabs.addTab(self.tab_audit, "审计日志")
        self.inner_tabs.addTab(self.tab_alerts, "异常告警")
        self.inner_tabs.addTab(self.tab_protection, "敏感数据保护")
        self.inner_tabs.addTab(self.tab_backup, "备份恢复与报告")
        self.inner_tabs.addTab(self.tab_demo, "安全验证演示")
        self.inner_tabs.addTab(self.tab_profile_changes, "个人信息变更")
        layout.addWidget(self.inner_tabs)

    def setup_overview_tab(self):
        """安全总览标签页。"""
        layout = QVBoxLayout()
        card_group = QGroupBox("今日与近 7 天安全态势")
        grid = QGridLayout()

        card_specs = [
            ("today_login_success", "今日登录成功次数"),
            ("today_login_failure", "今日登录失败次数"),
            ("today_unauthorized", "今日越权访问次数"),
            ("today_high_alerts", "今日高风险告警数"),
            ("last7_audit", "最近 7 天审计日志数量"),
            ("last7_alerts", "最近 7 天异常告警数量"),
        ]
        for index, (key, title) in enumerate(card_specs):
            box = QGroupBox(title)
            box_layout = QVBoxLayout()
            value_label = QLabel("--")
            value_label.setAlignment(Qt.AlignCenter)
            value_label.setStyleSheet(
                "font-size: 26px; font-weight: bold; color: #a00000; padding: 12px;"
            )
            box_layout.addWidget(value_label)
            box.setLayout(box_layout)
            self.metric_labels[key] = value_label
            grid.addWidget(box, index // 3, index % 3)

        card_group.setLayout(grid)
        layout.addWidget(card_group)

        btn_refresh = QPushButton("刷新总览")
        btn_refresh.clicked.connect(self.refresh_overview)
        layout.addWidget(btn_refresh)
        layout.addStretch()
        self.tab_overview.setLayout(layout)

    def setup_audit_tab(self):
        """审计日志标签页。"""
        layout = QVBoxLayout()

        filter_layout = QHBoxLayout()
        self.audit_username = QLineEdit()
        self.audit_username.setPlaceholderText("用户名")
        self.audit_role = QComboBox()
        self.audit_role.addItems(["全部角色", "student", "teacher", "admin"])
        self.audit_action = QLineEdit()
        self.audit_action.setPlaceholderText("操作类型，如 login_failure")
        self.audit_risk = QComboBox()
        self.audit_risk.addItems(["全部风险", "low", "medium", "high"])
        self.audit_start = QDateEdit()
        self.audit_start.setCalendarPopup(True)
        self.audit_start.setDate(QDate.currentDate().addDays(-7))
        self.audit_end = QDateEdit()
        self.audit_end.setCalendarPopup(True)
        self.audit_end.setDate(QDate.currentDate())
        btn_refresh = QPushButton("查询")
        btn_refresh.clicked.connect(self.load_audit_logs)
        btn_export = QPushButton("导出 CSV")
        btn_export.clicked.connect(self.export_audit_logs)

        for widget in [
            self.audit_username,
            self.audit_role,
            self.audit_action,
            self.audit_risk,
            self.audit_start,
            self.audit_end,
            btn_refresh,
            btn_export,
        ]:
            filter_layout.addWidget(widget)

        self.audit_table = QTableWidget()
        self.audit_table.setColumnCount(11)
        self.audit_table.setHorizontalHeaderLabels(
            ["日志ID", "用户名", "角色", "动作", "对象类型", "对象ID", "结果", "风险等级", "主机", "详情", "时间"]
        )
        self.audit_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.audit_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.audit_table.verticalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)

        layout.addLayout(filter_layout)
        layout.addWidget(self.audit_table)
        self.tab_audit.setLayout(layout)

    def setup_alerts_tab(self):
        """异常告警标签页。"""
        layout = QVBoxLayout()
        filter_layout = QHBoxLayout()
        self.alert_risk = QComboBox()
        self.alert_risk.addItems(["全部风险", "low", "medium", "high"])
        self.alert_status = QComboBox()
        self.alert_status.addItems(["全部状态", "未处理", "已处理"])
        self.alert_start = QDateEdit()
        self.alert_start.setCalendarPopup(True)
        self.alert_start.setDate(QDate.currentDate().addDays(-7))
        self.alert_end = QDateEdit()
        self.alert_end.setCalendarPopup(True)
        self.alert_end.setDate(QDate.currentDate())
        btn_refresh = QPushButton("刷新告警")
        btn_refresh.clicked.connect(self.load_alerts)

        for widget in [self.alert_risk, self.alert_status, self.alert_start, self.alert_end, btn_refresh]:
            filter_layout.addWidget(widget)

        self.alert_table = QTableWidget()
        self.alert_table.setColumnCount(10)
        self.alert_table.setHorizontalHeaderLabels(
            ["告警ID", "用户名", "角色", "类型", "风险等级", "描述", "关联日志", "状态", "时间", "操作"]
        )
        self.alert_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.alert_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.alert_table.verticalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)

        layout.addLayout(filter_layout)
        layout.addWidget(self.alert_table)
        self.tab_alerts.setLayout(layout)

    def setup_protection_tab(self):
        """敏感数据保护检查标签页。"""
        layout = QVBoxLayout()

        status_group = QGroupBox("保护状态")
        status_layout = QGridLayout()
        self.lbl_fernet = QLabel("--")
        self.lbl_hash_stats = QLabel("--")
        self.lbl_encrypt_stats = QLabel("--")
        self.lbl_recent_sensitive = QLabel("最近完整敏感字段查看记录")

        status_layout.addWidget(QLabel("Fernet 密钥配置情况"), 0, 0)
        status_layout.addWidget(self.lbl_fernet, 0, 1)
        status_layout.addWidget(QLabel("密码哈希格式统计"), 1, 0)
        status_layout.addWidget(self.lbl_hash_stats, 1, 1)
        status_layout.addWidget(QLabel("敏感字段加密启用情况"), 2, 0)
        status_layout.addWidget(self.lbl_encrypt_stats, 2, 1)
        status_group.setLayout(status_layout)

        self.sensitive_access_table = QTableWidget()
        self.sensitive_access_table.setColumnCount(11)
        self.sensitive_access_table.setHorizontalHeaderLabels(
            ["日志ID", "用户名", "角色", "动作", "对象类型", "对象ID", "结果", "风险等级", "主机", "详情", "时间"]
        )
        self.sensitive_access_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.sensitive_access_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.sensitive_access_table.verticalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)

        btn_refresh = QPushButton("刷新保护状态")
        btn_refresh.clicked.connect(self.load_protection_status)

        layout.addWidget(status_group)
        layout.addWidget(self.lbl_recent_sensitive)
        layout.addWidget(self.sensitive_access_table)
        layout.addWidget(btn_refresh)
        self.tab_protection.setLayout(layout)

    def setup_backup_tab(self):
        """备份恢复和报告导出标签页。"""
        layout = QVBoxLayout()

        path_layout = QHBoxLayout()
        self.backup_path = QLineEdit()
        self.backup_path.setPlaceholderText("选择备份目录，例如 backups/backup_20260508_120000")
        btn_browse = QPushButton("选择目录")
        btn_browse.clicked.connect(self.browse_backup_dir)
        path_layout.addWidget(self.backup_path)
        path_layout.addWidget(btn_browse)

        btn_layout = QHBoxLayout()
        btn_create = QPushButton("一键备份")
        btn_create.clicked.connect(self.create_backup)
        btn_verify = QPushButton("校验摘要")
        btn_verify.clicked.connect(self.verify_backup)
        btn_restore = QPushButton("恢复备份")
        btn_restore.setStyleSheet("background-color: #ff4d4f; color: white;")
        btn_restore.clicked.connect(self.restore_backup)
        btn_report = QPushButton("导出安全报告")
        btn_report.clicked.connect(self.export_report)

        for button in [btn_create, btn_verify, btn_restore, btn_report]:
            btn_layout.addWidget(button)

        self.backup_log = QTextEdit()
        self.backup_log.setReadOnly(True)
        self.backup_log.setPlaceholderText("这里会显示备份、校验、恢复、报告导出的结果。")

        layout.addLayout(path_layout)
        layout.addLayout(btn_layout)
        layout.addWidget(self.backup_log)
        self.tab_backup.setLayout(layout)

    def refresh_all(self):
        """刷新全部安全中心数据。"""
        self.refresh_overview()
        self.load_audit_logs()
        self.load_alerts()
        self.load_protection_status()
        self.load_demo_candidates()
        self.load_profile_change_records()

    def refresh_overview(self):
        """刷新总览卡片。"""
        metrics = self.db.security_get_overview()
        for key, label in self.metric_labels.items():
            label.setText(str(metrics.get(key, 0)))

    def _audit_filters(self):
        """收集审计筛选条件。"""
        return {
            "username": self.audit_username.text().strip(),
            "role": "" if self.audit_role.currentText() == "全部角色" else self.audit_role.currentText(),
            "action": self.audit_action.text().strip(),
            "risk_level": "" if self.audit_risk.currentText() == "全部风险" else self.audit_risk.currentText(),
            "start_date": self.audit_start.date().toString("yyyy-MM-dd"),
            "end_date": self.audit_end.date().toString("yyyy-MM-dd"),
        }

    def load_audit_logs(self):
        """加载审计日志表。"""
        rows = self.db.security_search_audit_logs(**self._audit_filters(), limit=500)
        self.audit_table.setRowCount(len(rows))
        for row_index, row in enumerate(rows):
            for col_index, value in enumerate(row):
                item = QTableWidgetItem(str(value))
                if col_index == 7 and str(value) == "high":
                    item.setForeground(QColor("#ff4d4f"))
                self.audit_table.setItem(row_index, col_index, item)

    def export_audit_logs(self):
        """导出审计日志 CSV。"""
        file_path, _ = QFileDialog.getSaveFileName(
            self,
            "导出审计日志",
            "security_audit_log.csv",
            "CSV Files (*.csv)",
        )
        if not file_path:
            return
        success, message = self.db.security_export_audit_logs(file_path, **self._audit_filters())
        if success:
            QMessageBox.information(self, "导出成功", message)
        else:
            QMessageBox.warning(self, "导出失败", message)

    def _alert_filters(self):
        """收集告警筛选条件。"""
        return {
            "risk_level": "" if self.alert_risk.currentText() == "全部风险" else self.alert_risk.currentText(),
            "status": "" if self.alert_status.currentText() == "全部状态" else self.alert_status.currentText(),
            "start_date": self.alert_start.date().toString("yyyy-MM-dd"),
            "end_date": self.alert_end.date().toString("yyyy-MM-dd"),
        }

    def load_alerts(self):
        """加载异常告警表。"""
        rows = self.db.security_get_alerts(**self._alert_filters(), limit=500)
        self.alert_table.setRowCount(len(rows))
        for row_index, row in enumerate(rows):
            for col_index, value in enumerate(row):
                if col_index >= 9:
                    continue
                item = QTableWidgetItem(str(value))
                if row[4] == "high":
                    item.setBackground(QColor("#fff1f0"))
                    item.setForeground(QColor("#cf1322"))
                self.alert_table.setItem(row_index, col_index, item)

            action_widget = QWidget()
            action_layout = QHBoxLayout(action_widget)
            action_layout.setContentsMargins(2, 2, 2, 2)

            btn_detail = QPushButton("详情")
            btn_detail.clicked.connect(lambda checked=False, desc=row[5]: self.show_alert_detail(desc))
            action_layout.addWidget(btn_detail)

            btn_mark = QPushButton("标记已处理")
            btn_mark.setEnabled(row[7] != "已处理")
            btn_mark.clicked.connect(lambda checked=False, alert_id=row[0]: self.mark_alert_processed(alert_id))
            action_layout.addWidget(btn_mark)

            self.alert_table.setCellWidget(row_index, 9, action_widget)

    def show_alert_detail(self, description):
        """弹窗展示告警详情。"""
        QMessageBox.information(self, "告警详情", description)

    def mark_alert_processed(self, alert_id):
        """标记告警为已处理。"""
        success, message = self.db.security_mark_alert_processed(alert_id)
        if success:
            QMessageBox.information(self, "成功", message)
            self.load_alerts()
            self.refresh_overview()
        else:
            QMessageBox.warning(self, "失败", message)

    def load_protection_status(self):
        """加载敏感字段保护状态。"""
        data = self.db.security_get_sensitive_protection_status()
        if not data:
            self.lbl_fernet.setText("无法读取")
            self.lbl_hash_stats.setText("无法读取")
            self.lbl_encrypt_stats.setText("无法读取")
            self.sensitive_access_table.setRowCount(0)
            return

        self.lbl_fernet.setText("已配置" if data.get("fernet_configured") else "未配置")
        hash_stats = data.get("password_hash_stats", {})
        self.lbl_hash_stats.setText(
            f"旧 SHA-256: {hash_stats.get('legacy_sha256_count', 0)}，Argon2: {hash_stats.get('argon2_count', 0)}"
        )

        encrypt_stats = data.get("encrypted_counts", {})
        self.lbl_encrypt_stats.setText(
            "学生手机号/邮箱/身份证密文数: "
            f"{encrypt_stats.get('student_phone_encrypted', 0)}/"
            f"{encrypt_stats.get('student_email_encrypted', 0)}/"
            f"{encrypt_stats.get('student_id_card_encrypted', 0)}；"
            "教师手机号/邮箱/身份证密文数: "
            f"{encrypt_stats.get('teacher_phone_encrypted', 0)}/"
            f"{encrypt_stats.get('teacher_email_encrypted', 0)}/"
            f"{encrypt_stats.get('teacher_id_card_encrypted', 0)}"
        )

        rows = data.get("recent_sensitive_access", [])
        self.sensitive_access_table.setRowCount(len(rows))
        for row_index, row in enumerate(rows):
            for col_index, value in enumerate(row):
                self.sensitive_access_table.setItem(row_index, col_index, QTableWidgetItem(str(value)))

    def browse_backup_dir(self):
        """选择备份目录。"""
        directory = QFileDialog.getExistingDirectory(self, "选择备份目录")
        if directory:
            self.backup_path.setText(directory)

    def create_backup(self):
        """创建备份。"""
        success, message, backup_dir, digest_path = self.db.security_create_backup()
        self.append_backup_log(message)
        if success:
            self.backup_path.setText(backup_dir or "")
            self.append_backup_log(f"摘要文件: {digest_path}")
            QMessageBox.information(self, "备份成功", message)
            self.refresh_overview()
        else:
            QMessageBox.warning(self, "备份失败", message)

    def verify_backup(self):
        """校验当前备份目录摘要。"""
        backup_dir = self.backup_path.text().strip()
        if not backup_dir:
            QMessageBox.warning(self, "提示", "请先选择或生成一个备份目录。")
            return
        success, message = self.db.security_verify_backup(backup_dir)
        self.append_backup_log(message)
        if success:
            QMessageBox.information(self, "校验成功", message)
        else:
            QMessageBox.warning(self, "校验失败", message)

    def restore_backup(self):
        """恢复备份数据。"""
        backup_dir = self.backup_path.text().strip()
        if not backup_dir:
            QMessageBox.warning(self, "提示", "请先选择备份目录。")
            return
        reply = QMessageBox.warning(
            self,
            "确认恢复",
            "恢复会覆盖当前数据库中的现有数据，确定继续吗？",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if reply != QMessageBox.Yes:
            return

        success, message = self.db.security_restore_backup(backup_dir)
        self.append_backup_log(message)
        if success:
            QMessageBox.information(self, "恢复成功", message)
            self.refresh_all()
        else:
            QMessageBox.warning(self, "恢复失败", message)

    def export_report(self):
        """导出 Markdown 安全报告。"""
        file_path, _ = QFileDialog.getSaveFileName(
            self,
            "导出安全报告",
            "security_report.md",
            "Markdown Files (*.md)",
        )
        if not file_path:
            return
        success, message = self.db.security_export_report(file_path)
        self.append_backup_log(message)
        if success:
            QMessageBox.information(self, "导出成功", message)
        else:
            QMessageBox.warning(self, "导出失败", message)

    def append_backup_log(self, text):
        """在文本框追加备份相关消息。"""
        self.backup_log.append(text)

    def setup_profile_changes_tab(self):
        """学生个人敏感信息变更与回退管理。"""
        layout = QVBoxLayout()

        filter_layout = QHBoxLayout()
        self.profile_change_student = QLineEdit()
        self.profile_change_student.setPlaceholderText("按学号筛选")
        self.profile_change_status = QComboBox()
        self.profile_change_status.addItems(["全部状态", "applied", "rolled_back"])
        btn_refresh = QPushButton("刷新记录")
        btn_refresh.clicked.connect(self.load_profile_change_records)

        filter_layout.addWidget(self.profile_change_student)
        filter_layout.addWidget(self.profile_change_status)
        filter_layout.addWidget(btn_refresh)

        self.profile_change_table = QTableWidget()
        self.profile_change_table.setColumnCount(9)
        self.profile_change_table.setHorizontalHeaderLabels(
            ["变更ID", "学号", "用户名", "变更字段", "状态", "修改时间", "回退时间", "回退管理员", "操作"]
        )
        self.profile_change_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.profile_change_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.profile_change_table.verticalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)

        layout.addLayout(filter_layout)
        layout.addWidget(self.profile_change_table)
        self.tab_profile_changes.setLayout(layout)

    def load_profile_change_records(self):
        """加载学生个人信息变更记录。"""
        status = "" if self.profile_change_status.currentText() == "全部状态" else self.profile_change_status.currentText()
        student_id = self.profile_change_student.text().strip()
        rows = self.db.security_get_profile_change_records(status=status, student_id=student_id, limit=300)
        self.profile_change_table.setRowCount(len(rows))

        for row_index, row in enumerate(rows):
            for col_index, value in enumerate(row):
                if col_index >= 8:
                    continue
                item = QTableWidgetItem(str(value or ""))
                if col_index == 4 and str(value) == "applied":
                    item.setForeground(QColor("#cf1322"))
                self.profile_change_table.setItem(row_index, col_index, item)

            action_widget = QWidget()
            action_layout = QHBoxLayout(action_widget)
            action_layout.setContentsMargins(2, 2, 2, 2)
            btn_rollback = QPushButton("回退")
            btn_rollback.setEnabled(str(row[4]) == "applied")
            btn_rollback.clicked.connect(
                lambda checked=False, change_id=row[0], student_id=row[1]: self.rollback_profile_change(change_id, student_id)
            )
            action_layout.addWidget(btn_rollback)
            self.profile_change_table.setCellWidget(row_index, 8, action_widget)

    def rollback_profile_change(self, change_id, student_id):
        """回退指定学生个人信息变更。"""
        reply = QMessageBox.warning(
            self,
            "确认回退",
            f"确定要回退学生 {student_id} 的这次个人信息修改吗？\n该操作会恢复到修改前的敏感信息。",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if reply != QMessageBox.Yes:
            return

        success, message = self.db.security_rollback_profile_change(change_id)
        if success:
            QMessageBox.information(self, "回退成功", message)
            self.refresh_overview()
            self.load_alerts()
            self.load_audit_logs()
            self.load_protection_status()
            self.load_profile_change_records()
        else:
            QMessageBox.warning(self, "回退失败", message)

    def setup_demo_tab(self):
        """图形化安全验证演示页，仅用于合规的防御性展示。"""
        layout = QVBoxLayout()

        guide = QLabel(
            "本页用于展示系统如何拦截未授权访问、记录敏感访问、识别高频失败登录。"
            " 所有操作均为受控验证，不会输出攻击代码或越权取数结果。"
        )
        guide.setWordWrap(True)
        guide.setStyleSheet("color: #666; padding: 4px 0 10px 0;")
        layout.addWidget(guide)

        selector_group = QGroupBox("演示对象选择")
        selector_layout = QGridLayout()

        self.demo_student_combo = QComboBox()
        self.demo_teacher_combo = QComboBox()
        self.demo_course_combo = QComboBox()
        self.demo_sensitive_role = QComboBox()
        self.demo_sensitive_role.addItems(["student", "teacher"])
        self.demo_sensitive_target_combo = QComboBox()

        selector_layout.addWidget(QLabel("目标学生"), 0, 0)
        selector_layout.addWidget(self.demo_student_combo, 0, 1)
        selector_layout.addWidget(QLabel("演示教师"), 0, 2)
        selector_layout.addWidget(self.demo_teacher_combo, 0, 3)
        selector_layout.addWidget(QLabel("目标课程"), 1, 0)
        selector_layout.addWidget(self.demo_course_combo, 1, 1)
        selector_layout.addWidget(QLabel("敏感信息角色"), 1, 2)
        selector_layout.addWidget(self.demo_sensitive_role, 1, 3)
        selector_layout.addWidget(QLabel("敏感信息目标"), 2, 0)
        selector_layout.addWidget(self.demo_sensitive_target_combo, 2, 1, 1, 3)
        selector_group.setLayout(selector_layout)
        layout.addWidget(selector_group)

        scenario_group = QGroupBox("一键演示场景")
        scenario_layout = QGridLayout()

        btn_student_cross = QPushButton("学生越权访问拦截")
        btn_student_cross.clicked.connect(lambda: self.run_demo("student_cross_access"))
        scenario_layout.addWidget(btn_student_cross, 0, 0)

        btn_teacher_cross = QPushButton("教师跨课程改分拦截")
        btn_teacher_cross.clicked.connect(lambda: self.run_demo("teacher_cross_course"))
        scenario_layout.addWidget(btn_teacher_cross, 0, 1)

        btn_sensitive = QPushButton("敏感字段查看留痕")
        btn_sensitive.clicked.connect(lambda: self.run_demo("sensitive_access"))
        scenario_layout.addWidget(btn_sensitive, 1, 0)

        btn_login_burst = QPushButton("高频失败登录告警")
        btn_login_burst.clicked.connect(lambda: self.run_demo("login_failure_burst"))
        scenario_layout.addWidget(btn_login_burst, 1, 1)

        btn_reload = QPushButton("刷新演示样本")
        btn_reload.clicked.connect(self.load_demo_candidates)
        scenario_layout.addWidget(btn_reload, 2, 0, 1, 2)
        scenario_group.setLayout(scenario_layout)
        layout.addWidget(scenario_group)

        self.demo_result = QTextEdit()
        self.demo_result.setReadOnly(True)
        self.demo_result.setPlaceholderText(
            "点击上方按钮后，这里会显示场景说明、执行结果，以及建议切换查看的日志/告警页。"
        )
        layout.addWidget(self.demo_result)

        self.demo_sensitive_role.currentTextChanged.connect(self.sync_sensitive_targets)
        self.tab_demo.setLayout(layout)

    def load_demo_candidates(self):
        """加载演示页的学生、教师、课程候选样本。"""
        data = self.db.security_get_demo_candidates()
        self.demo_candidates = data or {"students": [], "teachers": [], "courses": []}

        self.demo_student_combo.clear()
        for item in self.demo_candidates.get("students", []):
            label = f"{item['student_id']} - {item['name']} ({item['username']})"
            self.demo_student_combo.addItem(label, item["student_id"])

        self.demo_teacher_combo.clear()
        self.demo_teacher_combo.addItem("自动选择非任课教师", "")
        for item in self.demo_candidates.get("teachers", []):
            label = f"{item['teacher_id']} - {item['name']} ({item['username']})"
            self.demo_teacher_combo.addItem(label, item["teacher_id"])

        self.demo_course_combo.clear()
        for item in self.demo_candidates.get("courses", []):
            label = f"{item['course_id']} - {item['course_name']} / 任课教师 {item['teacher_id']}"
            self.demo_course_combo.addItem(label, item["course_id"])

        self.sync_sensitive_targets()

    def sync_sensitive_targets(self):
        """根据敏感目标角色刷新候选对象。"""
        role = self.demo_sensitive_role.currentText().strip()
        self.demo_sensitive_target_combo.clear()
        pool = self.demo_candidates.get("students" if role == "student" else "teachers", [])
        key = "student_id" if role == "student" else "teacher_id"
        for item in pool:
            label = f"{item[key]} - {item['name']} ({item['username']})"
            self.demo_sensitive_target_combo.addItem(label, item[key])

    def run_demo(self, scenario):
        """执行受控安全演示，并联动刷新日志、告警和概览。"""
        student_id = self.demo_student_combo.currentData() or ""
        teacher_id = self.demo_teacher_combo.currentData() or ""
        course_id = self.demo_course_combo.currentData() or ""
        sensitive_role = self.demo_sensitive_role.currentText().strip() or "student"
        sensitive_target_id = self.demo_sensitive_target_combo.currentData() or ""

        success, message = self.db.security_run_demo(
            scenario=scenario,
            student_id=student_id,
            teacher_id=teacher_id,
            course_id=course_id,
            sensitive_role=sensitive_role,
            sensitive_target_id=sensitive_target_id,
        )

        scenario_titles = {
            "student_cross_access": "学生越权访问拦截",
            "teacher_cross_course": "教师跨课程改分拦截",
            "sensitive_access": "敏感字段查看留痕",
            "login_failure_burst": "高频失败登录告警",
        }
        title = scenario_titles.get(scenario, scenario)
        advice = "建议接着切换到“审计日志”“异常告警”“安全总览”页查看联动结果。"
        result_text = f"【{title}】\n状态：{'成功' if success else '失败'}\n\n{message}\n\n{advice}"
        self.demo_result.setPlainText(result_text)

        if success:
            self.refresh_overview()
            self.load_audit_logs()
            self.load_alerts()
            self.load_protection_status()
            self.load_demo_candidates()
            QMessageBox.information(self, "演示完成", message)
        else:
            QMessageBox.warning(self, "演示失败", message)
