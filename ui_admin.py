import sys

from PyQt5.QtCore import QDate, QTimer, Qt
from PyQt5.QtWidgets import (
    QApplication,
    QCalendarWidget,
    QComboBox,
    QCompleter,
    QDateEdit,
    QDialog,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QTabWidget,
    QTableWidget,
    QTableWidgetItem,
    QTextEdit,
    QVBoxLayout,
    QWidget,
    QHeaderView,
)

from admin_security_panel import AdminSecurityPanel
from db_helper import DBHelper
from theme import (
    SCUT_COLORS,
    SCUT_QSS,
    create_banner,
    create_metric_card,
    create_scut_logo_lockup,
    create_section_header,
    create_surface_card,
    set_button_variant,
)


class RescheduleDialog(QDialog):
    def __init__(self, course_id, course_name, original_date_str, parent=None):
        super().__init__(parent)
        self.course_id = course_id
        self.original_date_str = original_date_str
        self.setWindowTitle(f"调课安排 - {course_name}")
        self.resize(420, 260)
        self.setStyleSheet(SCUT_QSS)

        layout = QVBoxLayout(self)
        layout.addWidget(create_section_header("调课安排", f"当前课程：{course_name}\n原定日期：{original_date_str}"))

        form = QFormLayout()
        self.date_edit = QDateEdit()
        self.date_edit.setCalendarPopup(True)
        self.date_edit.setDate(self.next_weekday(QDate.fromString(original_date_str, "yyyy-MM-dd")))
        self.time_combo = QComboBox()
        self.time_combo.addItems(["第1-2节", "第3-4节", "第5-6节", "第7-8节", "第9-10节"])
        form.addRow("目标日期", self.date_edit)
        form.addRow("目标节次", self.time_combo)
        layout.addLayout(form)

        hint = QLabel("系统仅允许将调课安排在周一至周五。")
        hint.setObjectName("SubtleHint")
        layout.addWidget(hint)

        btn_row = QHBoxLayout()
        btn_cancel = QPushButton("取消")
        set_button_variant(btn_cancel, "secondary")
        btn_cancel.clicked.connect(self.reject)
        btn_confirm = QPushButton("确认调课")
        set_button_variant(btn_confirm, "warning")
        btn_confirm.clicked.connect(self.accept)
        btn_row.addWidget(btn_cancel)
        btn_row.addWidget(btn_confirm)
        layout.addLayout(btn_row)

    def get_new_schedule(self):
        return self.date_edit.date().toString("yyyy-MM-dd"), self.time_combo.currentText()

    @staticmethod
    def next_weekday(target_date):
        while target_date.dayOfWeek() > 5:
            target_date = target_date.addDays(1)
        return target_date


class CourseRosterDialog(QDialog):
    def __init__(self, course_id, course_name, db, parent=None):
        super().__init__(parent)
        self.course_id = course_id
        self.course_name = course_name
        self.db = db
        self.setWindowTitle(f"课程名单管理 - {course_name}")
        self.resize(720, 480)
        self.setStyleSheet(SCUT_QSS)

        layout = QVBoxLayout(self)
        layout.addWidget(create_section_header("课程名单管理", f"当前课程：{course_name}（课程 ID: {course_id}）"))

        self.table = QTableWidget()
        self.table.setColumnCount(4)
        self.table.setHorizontalHeaderLabels(["学号", "姓名", "所属学院", "操作"])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.table.setAlternatingRowColors(True)
        layout.addWidget(self.table)

        btn_close = QPushButton("关闭")
        set_button_variant(btn_close, "secondary")
        btn_close.clicked.connect(self.accept)
        layout.addWidget(btn_close, 0, Qt.AlignRight)
        self.load_students()

    def load_students(self):
        students = self.db.admin_get_course_students(self.course_id)
        self.table.setRowCount(len(students))
        for row_idx, row in enumerate(students):
            item_sid = QTableWidgetItem(str(row[0]))
            item_sid.setFlags(item_sid.flags() & ~Qt.ItemIsEditable)
            self.table.setItem(row_idx, 0, item_sid)

            item_name = QTableWidgetItem(str(row[1]))
            item_name.setFlags(item_name.flags() & ~Qt.ItemIsEditable)
            self.table.setItem(row_idx, 1, item_name)

            item_col = QTableWidgetItem(str(row[2]))
            item_col.setFlags(item_col.flags() & ~Qt.ItemIsEditable)
            self.table.setItem(row_idx, 2, item_col)

            btn_remove = QPushButton("移出名单")
            set_button_variant(btn_remove, "danger")
            stu_id = str(row[0])
            btn_remove.clicked.connect(lambda checked, sid=stu_id: self.remove_student(sid))
            self.table.setCellWidget(row_idx, 3, btn_remove)

    def remove_student(self, student_id):
        reply = QMessageBox.question(
            self,
            "确认移出",
            f"确定要将学号 {student_id} 的学生从本课程中移除吗？此操作通常用于退课或转专业场景。",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if reply == QMessageBox.Yes:
            success, msg = self.db.admin_remove_student_from_course(self.course_id, student_id)
            if success:
                QMessageBox.information(self, "操作成功", msg)
                self.load_students()
            else:
                QMessageBox.warning(self, "操作失败", msg)


class AdminWindow(QWidget):
    def __init__(self, admin_id=1, user_context=None):
        super().__init__()
        self.user_context = user_context or {}
        self.admin_id = admin_id
        self.db = DBHelper(actor=self.user_context)
        self.college_data = self.db.get_all_colleges()
        self.security_panel = None
        self.security_panel_host = None
        self.init_ui()
        QTimer.singleShot(0, self.load_initial_data)

    def init_ui(self):
        self.setObjectName("AppWindow")
        self.setWindowTitle("高校学籍管理与教务数据安全系统 - 教务员端")
        self.resize(1480, 960)
        self.setMinimumSize(1260, 800)
        self.setStyleSheet(SCUT_QSS)

        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(20, 20, 20, 20)
        main_layout.setSpacing(18)

        banner = create_banner(
            "教务治理与数据安全控制台",
            "面向教务员的学籍、排课、公告与数据安全一体化管理后台。",
            badge_text=f"管理员 {self.admin_id}",
            logo_widget=create_scut_logo_lockup(on_dark=True, compact=True),
        )
        main_layout.addWidget(banner)

        metric_row = QHBoxLayout()
        metric_row.setSpacing(16)
        self.metric_announcement_card, self.metric_announcement_value, _ = create_metric_card(
            "公告总数", note="当前账号可见公告数量", accent=SCUT_COLORS["primary"]
        )
        self.metric_user_card, self.metric_user_value, self.metric_user_note = create_metric_card(
            "当前记录数", note="用户管理列表中的可见记录", accent=SCUT_COLORS["info"]
        )
        self.metric_schedule_card, self.metric_schedule_value, self.metric_schedule_note = create_metric_card(
            "当日课程数", note="选定日期的课表条目", accent=SCUT_COLORS["success"]
        )
        metric_row.addWidget(self.metric_announcement_card)
        metric_row.addWidget(self.metric_user_card)
        metric_row.addWidget(self.metric_schedule_card)
        main_layout.addLayout(metric_row)

        tabs_card, tabs_layout = create_surface_card("SurfaceCard", padding=18)
        self.tabs = QTabWidget()
        tabs_layout.addWidget(self.tabs)
        main_layout.addWidget(tabs_card, 1)

        action_row = QHBoxLayout()
        action_row.addStretch()
        self.btn_logout = QPushButton("退出登录")
        set_button_variant(self.btn_logout, "danger")
        self.btn_logout.clicked.connect(self.handle_logout)
        action_row.addWidget(self.btn_logout)
        main_layout.addLayout(action_row)

        self.tab_announcement = QWidget()
        self.tab_users = QWidget()
        self.tab_schedule = QWidget()
        self.tab_security = QWidget()

        self.setup_announcement_tab()
        self.setup_users_tab()
        self.setup_schedule_tab()
        self.setup_security_tab()

        self.tabs.addTab(self.tab_announcement, "系统公告管理")
        self.tabs.addTab(self.tab_users, "学籍与账号管理")
        self.tabs.addTab(self.tab_schedule, "排课与调课管理")
        self.tabs.addTab(self.tab_security, "数据安全中心")
        self.tabs.currentChanged.connect(self.on_tab_changed)

    def handle_logout(self):
        main_win = self.window()
        if hasattr(main_win, "stacked_widget"):
            main_win.stacked_widget.setCurrentIndex(0)
            main_win.resize(1280, 820)
            if hasattr(main_win, "login_pwd"):
                main_win.login_pwd.clear()

    def load_initial_data(self):
        self.load_data()
        self.load_daily_schedule()
        self.load_announcements()

    def on_tab_changed(self, index):
        if index == 3:
            self.ensure_security_panel()

    def setup_announcement_tab(self):
        layout = QVBoxLayout(self.tab_announcement)
        layout.setSpacing(16)

        table_card, table_layout = create_surface_card("SurfaceCard", padding=22)
        table_layout.addWidget(create_section_header("系统公告总览", "教务员可对公告进行发布、隐藏和彻底删除。"))
        self.anno_table = QTableWidget()
        self.anno_table.setColumnCount(4)
        self.anno_table.setHorizontalHeaderLabels(["公告ID", "发布时间", "发布者", "公告内容"])
        self.anno_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.anno_table.verticalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)
        self.anno_table.setWordWrap(True)
        self.anno_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.anno_table.setAlternatingRowColors(True)
        table_layout.addWidget(self.anno_table)

        action_buttons = QHBoxLayout()
        self.btn_hide_anno = QPushButton("仅对自己隐藏")
        set_button_variant(self.btn_hide_anno, "warning")
        self.btn_hide_anno.clicked.connect(self.hide_selected_announcement)

        self.btn_delete_perm = QPushButton("彻底删除公告")
        set_button_variant(self.btn_delete_perm, "danger")
        self.btn_delete_perm.clicked.connect(self.delete_selected_announcement_permanently)

        action_buttons.addStretch()
        action_buttons.addWidget(self.btn_hide_anno)
        action_buttons.addWidget(self.btn_delete_perm)
        table_layout.addLayout(action_buttons)
        layout.addWidget(table_card, 1)

        publish_card, publish_layout = create_surface_card("SectionCard", padding=22)
        publish_layout.addWidget(create_section_header("发布全校新公告", "可用于放假调课、全校通知、安全提醒等场景。"))
        self.anno_title = QLineEdit()
        self.anno_title.setPlaceholderText("请输入公告标题")
        self.anno_content = QTextEdit()
        self.anno_content.setPlaceholderText("请输入公告详细内容")
        self.anno_content.setFixedHeight(110)
        publish_layout.addWidget(self.anno_title)
        publish_layout.addWidget(self.anno_content)

        btn_publish = QPushButton("立即发布")
        set_button_variant(btn_publish, "primary")
        btn_publish.clicked.connect(self.publish_announcement)
        publish_layout.addWidget(btn_publish, 0, Qt.AlignRight)
        layout.addWidget(publish_card)

    def setup_users_tab(self):
        layout = QVBoxLayout(self.tab_users)
        layout.setSpacing(16)

        toolbar_card, toolbar_layout = create_surface_card("ToolbarCard", padding=22)
        toolbar_layout.addWidget(create_section_header("学籍与账号筛选", "支持按角色、姓名、学号或工号快速筛选与批量维护。"))
        controls = QHBoxLayout()
        self.role_combo = QComboBox()
        self.role_combo.addItems(["学生管理", "教师管理"])
        self.role_combo.currentIndexChanged.connect(self.load_data)

        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("输入姓名或学号 / 工号进行模糊搜索")

        btn_search = QPushButton("查询")
        set_button_variant(btn_search, "primary")
        btn_search.clicked.connect(self.load_data)

        btn_save = QPushButton("批量保存修改")
        set_button_variant(btn_save, "success")
        btn_save.clicked.connect(self.save_changes)

        controls.addWidget(self.role_combo)
        controls.addWidget(self.search_input, 1)
        controls.addWidget(btn_search)
        controls.addWidget(btn_save)
        toolbar_layout.addLayout(controls)
        layout.addWidget(toolbar_card)

        table_card, table_layout = create_surface_card("SurfaceCard", padding=20)
        self.table = QTableWidget()
        self.table.setColumnCount(9)
        self.table.setHorizontalHeaderLabels(
            ["学号/工号", "姓名", "性别", "所属学院（可转专业）", "登录账号", "手机号", "邮箱", "身份证号", "操作"]
        )
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.table.setAlternatingRowColors(True)
        table_layout.addWidget(self.table)
        layout.addWidget(table_card, 1)

    def setup_schedule_tab(self):
        layout = QHBoxLayout(self.tab_schedule)
        layout.setSpacing(16)

        left_card, left_layout = create_surface_card("SurfaceCard", padding=22)
        left_layout.addWidget(create_section_header("日期选择", "按日期查看全校课表与调课结果。"))
        self.calendar = QCalendarWidget()
        self.calendar.setGridVisible(True)
        self.calendar.selectionChanged.connect(self.load_daily_schedule)
        left_layout.addWidget(self.calendar)

        right_card, right_layout = create_surface_card("SurfaceCard", padding=22)
        right_layout.addWidget(create_section_header("全校课表与调课", "支持按教师或学院筛选，并可直接执行调课与查看课程名单。"))

        filter_layout = QHBoxLayout()
        self.schedule_teacher_kw = QLineEdit()
        self.schedule_teacher_kw.setPlaceholderText("教师姓名搜索")
        self.schedule_college_kw = QComboBox()
        self.schedule_college_kw.setEditable(True)
        self.schedule_college_kw.setPlaceholderText("学院模糊搜索")
        self.schedule_college_kw.addItem("全部学院", "")
        college_names = ["全部学院"]
        for cid, cname in self.college_data:
            self.schedule_college_kw.addItem(cname, cname)
            college_names.append(cname)
        completer = QCompleter(college_names)
        completer.setFilterMode(Qt.MatchContains)
        completer.setCaseSensitivity(Qt.CaseInsensitive)
        self.schedule_college_kw.setCompleter(completer)

        btn_schedule_search = QPushButton("筛选")
        set_button_variant(btn_schedule_search, "primary")
        btn_schedule_search.clicked.connect(self.load_daily_schedule)

        filter_layout.addWidget(self.schedule_teacher_kw)
        filter_layout.addWidget(self.schedule_college_kw)
        filter_layout.addWidget(btn_schedule_search)
        right_layout.addLayout(filter_layout)

        self.schedule_table = QTableWidget()
        self.schedule_table.setColumnCount(6)
        self.schedule_table.setHorizontalHeaderLabels(["课程ID", "课程名称", "授课教师", "所属学院", "上课节次", "状态/操作"])
        self.schedule_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.schedule_table.setAlternatingRowColors(True)
        right_layout.addWidget(self.schedule_table)

        tips = QLabel("提示：周末默认不排固定课，仅能查询被调课至周末的课程。每节课只能进行一次调课操作。")
        tips.setObjectName("SubtleHint")
        tips.setWordWrap(True)
        right_layout.addWidget(tips)

        layout.addWidget(left_card, 5)
        layout.addWidget(right_card, 9)

    def setup_security_tab(self):
        layout = QVBoxLayout(self.tab_security)
        security_card, security_layout = create_surface_card("SurfaceCard", padding=16)
        self.security_panel_host = QWidget()
        self.security_panel_host.setLayout(QVBoxLayout())
        self.security_panel_host.layout().setContentsMargins(0, 0, 0, 0)
        self.security_panel_host.layout().setSpacing(0)
        placeholder = QLabel("数据安全中心将在首次切换到此标签页时加载。")
        placeholder.setObjectName("SubtleHint")
        placeholder.setWordWrap(True)
        self.security_panel_host.layout().addWidget(placeholder)
        security_layout.addWidget(self.security_panel_host)
        layout.addWidget(security_card)

    def ensure_security_panel(self):
        if self.security_panel is not None:
            return self.security_panel

        while self.security_panel_host.layout().count():
            item = self.security_panel_host.layout().takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()

        self.security_panel = AdminSecurityPanel(self.db, self)
        self.security_panel_host.layout().addWidget(self.security_panel)
        return self.security_panel

    def refresh_security_panel(self):
        if self.security_panel is not None:
            self.security_panel.refresh_all()

    def load_data(self):
        role = "student" if self.role_combo.currentIndex() == 0 else "teacher"
        keyword = self.search_input.text().strip()
        records = self.db.admin_get_users(role, keyword)
        self.table.setRowCount(len(records))

        for row_idx, row_data in enumerate(records):
            item_id = QTableWidgetItem(str(row_data[0]))
            item_id.setFlags(item_id.flags() & ~Qt.ItemIsEditable)
            self.table.setItem(row_idx, 0, item_id)
            self.table.setItem(row_idx, 1, QTableWidgetItem(str(row_data[1])))

            item_gender = QTableWidgetItem(str(row_data[2]))
            item_gender.setFlags(item_gender.flags() & ~Qt.ItemIsEditable)
            self.table.setItem(row_idx, 2, item_gender)

            college_combo = QComboBox()
            college_combo.setEditable(True)
            college_names = []
            for cid, cname in self.college_data:
                college_combo.addItem(cname, cid)
                college_names.append(cname)
            completer = QCompleter(college_names)
            completer.setFilterMode(Qt.MatchContains)
            college_combo.setCompleter(completer)
            college_combo.setCurrentText(str(row_data[3]))
            self.table.setCellWidget(row_idx, 3, college_combo)

            item_user = QTableWidgetItem(str(row_data[4]))
            item_user.setFlags(item_user.flags() & ~Qt.ItemIsEditable)
            self.table.setItem(row_idx, 4, item_user)

            for col_index in [5, 6, 7]:
                item = QTableWidgetItem(str(row_data[col_index]))
                item.setFlags(item.flags() & ~Qt.ItemIsEditable)
                self.table.setItem(row_idx, col_index, item)

            action_container = QWidget()
            action_layout = QHBoxLayout(action_container)
            action_layout.setContentsMargins(2, 2, 2, 2)
            action_layout.setSpacing(8)
            specific_id = str(row_data[0])

            btn_sensitive = QPushButton("敏感详情")
            set_button_variant(btn_sensitive, "warning")
            btn_sensitive.clicked.connect(lambda checked, sid=specific_id: self.view_sensitive_user(sid))
            action_layout.addWidget(btn_sensitive)

            btn_delete = QPushButton("删除")
            set_button_variant(btn_delete, "danger")
            btn_delete.clicked.connect(lambda checked, sid=specific_id: self.delete_user(sid))
            action_layout.addWidget(btn_delete)

            self.table.setCellWidget(row_idx, 8, action_container)

        self.metric_user_value.setText(str(len(records)))
        self.metric_user_note.setText("当前筛选结果条数")

    def delete_user(self, specific_id):
        reply = QMessageBox.question(
            self,
            "确认删除",
            f"确定要删除 ID 为 {specific_id} 的用户吗？",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if reply == QMessageBox.Yes:
            role = "student" if self.role_combo.currentIndex() == 0 else "teacher"
            success, msg = self.db.admin_delete_user(role, specific_id)
            if success:
                QMessageBox.information(self, "删除成功", msg)
                self.load_data()
                self.refresh_security_panel()
            else:
                QMessageBox.warning(self, "删除失败", msg)

    def view_sensitive_user(self, specific_id):
        role = "student" if self.role_combo.currentIndex() == 0 else "teacher"
        success, data = self.db.admin_get_user_sensitive_detail(role, specific_id)
        if not success:
            QMessageBox.warning(self, "读取失败", str(data))
            return

        text = (
            f"编号: {data['specific_id']}\n"
            f"姓名: {data['name']}\n"
            f"登录账号: {data['username']}\n"
            f"所属学院: {data['college_name']}\n"
            f"手机号: {data['phone']}\n"
            f"邮箱: {data['email']}\n"
            f"身份证号: {data['id_card_no']}"
        )
        QMessageBox.information(self, "完整敏感信息", text)
        self.refresh_security_panel()

    def save_changes(self):
        role = "student" if self.role_combo.currentIndex() == 0 else "teacher"
        failed_messages = []
        success_count = 0

        for row in range(self.table.rowCount()):
            specific_id = self.table.item(row, 0).text()
            new_name = self.table.item(row, 1).text()
            college_combo = self.table.cellWidget(row, 3)
            current_college_name = college_combo.currentText()

            new_college_id = None
            for cid, cname in self.college_data:
                if cname == current_college_name:
                    new_college_id = cid
                    break

            if new_college_id:
                success, msg = self.db.admin_update_user(role, specific_id, new_name, new_college_id)
                if success:
                    success_count += 1
                else:
                    failed_messages.append(f"编号 {specific_id}: {msg}")
            else:
                failed_messages.append(f"编号 {specific_id}: 学院选择无效。")

        if failed_messages:
            QMessageBox.warning(
                self,
                "部分保存失败",
                f"成功保存 {success_count} 条记录。\n\n失败明细：\n" + "\n".join(failed_messages[:10]),
            )
        else:
            QMessageBox.information(self, "保存完成", f"批量修改保存成功，共 {success_count} 条。")
        self.load_data()
        self.refresh_security_panel()

    def load_daily_schedule(self):
        selected_date = self.calendar.selectedDate()
        date_str = selected_date.toString("yyyy-MM-dd")
        dow = selected_date.dayOfWeek()

        t_kw = self.schedule_teacher_kw.text().strip()
        c_kw = self.schedule_college_kw.currentData() if self.schedule_college_kw.currentData() else ""

        schedule = self.db.admin_get_daily_schedule(date_str, dow, t_kw, c_kw)
        self.schedule_table.setRowCount(len(schedule))

        for row_idx, row in enumerate(schedule):
            self.schedule_table.setItem(row_idx, 0, QTableWidgetItem(str(row[0])))
            self.schedule_table.setItem(row_idx, 1, QTableWidgetItem(str(row[1])))
            self.schedule_table.setItem(row_idx, 2, QTableWidgetItem(str(row[2])))
            self.schedule_table.setItem(row_idx, 3, QTableWidgetItem(str(row[3])))
            self.schedule_table.setItem(row_idx, 4, QTableWidgetItem(str(row[4])))

            status = row[5]
            action_container = QWidget()
            action_layout = QHBoxLayout(action_container)
            action_layout.setContentsMargins(2, 2, 2, 2)
            action_layout.setSpacing(8)

            course_id = row[0]
            course_name = row[1]
            if status == "正常":
                btn_adjust = QPushButton("调课")
                set_button_variant(btn_adjust, "warning")
                btn_adjust.clicked.connect(
                    lambda checked, cid=course_id, cname=course_name, d_str=date_str: self.open_reschedule_dialog(
                        cid, cname, d_str
                    )
                )
                action_layout.addWidget(btn_adjust)
            else:
                lbl_status = QLabel("已调入")
                lbl_status.setStyleSheet(
                    f"color: {SCUT_COLORS['danger']}; font-weight: 700; background: transparent;"
                )
                action_layout.addWidget(lbl_status)

            btn_roster = QPushButton("课程名单")
            set_button_variant(btn_roster, "primary")
            btn_roster.clicked.connect(
                lambda checked, cid=course_id, cname=course_name: self.open_roster_dialog(cid, cname)
            )
            action_layout.addWidget(btn_roster)
            self.schedule_table.setCellWidget(row_idx, 5, action_container)

        self.metric_schedule_value.setText(str(len(schedule)))
        self.metric_schedule_note.setText(f"日期 {date_str} 的课表条目")

    def open_reschedule_dialog(self, course_id, course_name, original_date_str):
        dialog = RescheduleDialog(course_id, course_name, original_date_str, self)
        if dialog.exec_() == QDialog.Accepted:
            new_date, new_time = dialog.get_new_schedule()
            if dialog.date_edit.date().dayOfWeek() > 5:
                QMessageBox.warning(self, "日期无效", "教务员调课不能安排在周六和周日。")
                return
            if new_date == original_date_str and not new_time:
                QMessageBox.warning(self, "无效操作", "请选择与原定时间不同的日期或节次。")
                return

            success, msg = self.db.admin_adjust_course(course_id, original_date_str, new_date, new_time)
            if success:
                QMessageBox.information(self, "调课成功", msg)
                self.load_daily_schedule()
                self.refresh_security_panel()
            else:
                QMessageBox.warning(self, "调课失败", msg)

    def open_roster_dialog(self, course_id, course_name):
        dialog = CourseRosterDialog(course_id, course_name, self.db, self)
        dialog.exec_()

    def load_announcements(self):
        data = self.db.get_announcements("admin")
        self.anno_table.setRowCount(len(data))
        for row_idx, row in enumerate(data):
            self.anno_table.setItem(row_idx, 0, QTableWidgetItem(str(row[0])))
            self.anno_table.setItem(row_idx, 1, QTableWidgetItem(str(row[4])))
            self.anno_table.setItem(row_idx, 2, QTableWidgetItem(str(row[3])))
            self.anno_table.setItem(row_idx, 3, QTableWidgetItem(f"【{row[1]}】\n{row[2]}"))

        self.metric_announcement_value.setText(str(len(data)))

    def publish_announcement(self):
        title = self.anno_title.text().strip()
        content = self.anno_content.toPlainText().strip()
        if not title or not content:
            QMessageBox.warning(self, "错误", "标题和内容不能为空。")
            return

        success, msg = self.db.add_announcement(title, content, "教务管理员")
        if success:
            QMessageBox.information(self, "发布成功", msg)
            self.anno_title.clear()
            self.anno_content.clear()
            self.load_announcements()
            self.refresh_security_panel()
        else:
            QMessageBox.warning(self, "发布失败", msg)

    def hide_selected_announcement(self):
        selected_items = self.anno_table.selectedItems()
        if not selected_items:
            QMessageBox.warning(self, "提示", "请先选中一条公告。")
            return

        row = selected_items[0].row()
        ann_id = self.anno_table.item(row, 0).text()
        reply = QMessageBox.question(
            self,
            "确认隐藏",
            "确定要隐藏这条公告吗？隐藏后仅对当前管理员账号不可见，不影响全校师生查看。",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if reply == QMessageBox.Yes:
            success, msg = self.db.hide_announcement("admin", ann_id)
            if success:
                QMessageBox.information(self, "操作成功", msg)
                self.load_announcements()
            else:
                QMessageBox.warning(self, "操作失败", msg)

    def delete_selected_announcement_permanently(self):
        selected_items = self.anno_table.selectedItems()
        if not selected_items:
            QMessageBox.warning(self, "提示", "请先选中一条公告。")
            return

        row = selected_items[0].row()
        ann_id = self.anno_table.item(row, 0).text()
        reply = QMessageBox.warning(
            self,
            "严重警告",
            "确定要彻底删除这条公告吗？删除后全校师生都将无法再看到该公告，且操作不可逆。",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if reply == QMessageBox.Yes:
            success, msg = self.db.delete_announcement_permanently(ann_id)
            if success:
                QMessageBox.information(self, "删除成功", msg)
                self.load_announcements()
                self.refresh_security_panel()
            else:
                QMessageBox.critical(self, "删除失败", msg)


if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    window = AdminWindow()
    window.show()
    sys.exit(app.exec_())
