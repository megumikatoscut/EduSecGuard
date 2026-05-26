import sys

from PyQt5.QtCore import QDate, QTimer, Qt
from PyQt5.QtWidgets import (
    QApplication,
    QComboBox,
    QCompleter,
    QDialog,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QTabWidget,
    QTableWidget,
    QTableWidgetItem,
    QTextEdit,
    QVBoxLayout,
    QWidget,
    QHeaderView,
)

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


class TeacherWindow(QWidget):
    def __init__(self, teacher_id, user_context=None):
        super().__init__()
        self.user_context = user_context or {}
        self.teacher_id = teacher_id
        self.db = DBHelper(actor=self.user_context)
        self.college_data = []
        self.student_data = []
        self.init_ui()
        QTimer.singleShot(0, self.load_initial_data)

    def init_ui(self):
        self.setObjectName("AppWindow")
        self.setWindowTitle(f"高校学籍管理与教务数据安全系统 - 教师端 ({self.teacher_id})")
        self.resize(1380, 920)
        self.setMinimumSize(1200, 780)
        self.setStyleSheet(SCUT_QSS)

        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(20, 20, 20, 20)
        main_layout.setSpacing(18)

        banner = create_banner(
            "教师教学与教务协同工作台",
            "面向授课教师的课程创建、学生管理、成绩录入、补考安排与公告发布中心。",
            badge_text=f"工号 {self.teacher_id}",
            logo_widget=create_scut_logo_lockup(on_dark=True, compact=True),
        )
        main_layout.addWidget(banner)

        metric_row = QHBoxLayout()
        metric_row.setSpacing(16)
        self.metric_course_card, self.metric_course_value, self.metric_course_note = create_metric_card(
            "我的课程数", note="当前账号已开设课程", accent=SCUT_COLORS["primary"]
        )
        self.metric_open_card, self.metric_open_value, self.metric_open_note = create_metric_card(
            "开放课程", note="仍可继续管理或选课", accent=SCUT_COLORS["success"]
        )
        self.metric_grading_card, self.metric_grading_value, self.metric_grading_note = create_metric_card(
            "待评分课程", note="含正常评分与补考评分", accent=SCUT_COLORS["warning"]
        )
        metric_row.addWidget(self.metric_course_card)
        metric_row.addWidget(self.metric_open_card)
        metric_row.addWidget(self.metric_grading_card)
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
        self.tab_courses = QWidget()
        self.tab_grading = QWidget()

        self.setup_announcement_tab()
        self.setup_courses_tab()
        self.setup_grading_tab()

        self.tabs.addTab(self.tab_announcement, "系统公告")
        self.tabs.addTab(self.tab_courses, "课程与排课")
        self.tabs.addTab(self.tab_grading, "学生管理与成绩")
        self.tabs.currentChanged.connect(self.on_tab_changed)

    def handle_logout(self):
        main_win = self.window()
        if hasattr(main_win, "stacked_widget"):
            main_win.stacked_widget.setCurrentIndex(0)
            main_win.resize(1280, 820)
            if hasattr(main_win, "login_pwd"):
                main_win.login_pwd.clear()

    def setup_courses_tab(self):
        layout = QVBoxLayout(self.tab_courses)
        layout.setSpacing(16)

        create_card, create_layout = create_surface_card("SurfaceCard", padding=24)
        create_layout.addWidget(create_section_header("创建课程与排课", "保留原有排课逻辑，升级为更清晰的商业化录入面板。"))

        form_group = QGroupBox("新建课程排课")
        form_layout = QFormLayout(form_group)
        form_layout.setHorizontalSpacing(18)
        form_layout.setVerticalSpacing(14)

        self.course_name_input = QLineEdit()
        self.course_name_input.setPlaceholderText("例如：高等数学")
        self.day_combo = QComboBox()
        self.day_combo.addItems(["星期一", "星期二", "星期三", "星期四", "星期五"])
        self.time_combo = QComboBox()
        self.time_combo.addItems(["第1-2节", "第3-4节", "第5-6节", "第7-8节", "第9-10节"])
        self.type_combo = QComboBox()
        self.type_combo.addItems(["必修", "选修"])
        self.type_combo.currentTextChanged.connect(self.on_course_type_changed)
        self.capacity_input = QSpinBox()
        self.capacity_input.setRange(1, 500)
        self.capacity_input.setValue(50)
        self.capacity_input.setPrefix("限选 ")
        self.capacity_input.setSuffix(" 人")
        self.capacity_input.setEnabled(False)
        self.course_credits = QSpinBox()
        self.course_credits.setRange(0, 5)
        self.course_credits.setValue(1)

        self.type_combo.currentTextChanged.connect(lambda text: self.course_credits.setEnabled(text == "必修"))
        self.type_combo.currentTextChanged.connect(
            lambda text: self.course_credits.setValue(0 if text == "选修" else 1)
        )

        form_layout.addRow("课程名称", self.course_name_input)
        form_layout.addRow("授课日期", self.day_combo)
        form_layout.addRow("授课节次", self.time_combo)
        form_layout.addRow("课程属性", self.type_combo)
        form_layout.addRow("人数上限", self.capacity_input)
        form_layout.addRow("课程学分", self.course_credits)
        create_layout.addWidget(form_group)

        btn_create = QPushButton("创建课程")
        set_button_variant(btn_create, "success")
        btn_create.clicked.connect(self.create_course)
        create_layout.addWidget(btn_create, 0, Qt.AlignRight)
        layout.addWidget(create_card)

        table_card, table_layout = create_surface_card("SurfaceCard", padding=20)
        table_layout.addWidget(create_section_header("我开设的课程", "在这里锁定/解锁课程、查看结课状态以及申请补考。"))
        self.course_table = QTableWidget()
        self.course_table.setColumnCount(7)
        self.course_table.setHorizontalHeaderLabels(["课程ID", "课程名称", "星期", "节次", "选课人数", "状态", "操作"])
        self.course_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.course_table.setAlternatingRowColors(True)
        table_layout.addWidget(self.course_table)
        layout.addWidget(table_card, 1)

    def setup_grading_tab(self):
        layout = QVBoxLayout(self.tab_grading)
        layout.setSpacing(16)

        toolbar_card, toolbar_layout = create_surface_card("ToolbarCard", padding=22)
        toolbar_layout.addWidget(create_section_header("课程学生与成绩录入", "支持单人添加、按学院批量导入、成绩保存、结课与补考评分。"))

        top_row = QHBoxLayout()
        top_row.addWidget(QLabel("当前课程"))
        self.manage_course_combo = QComboBox()
        self.manage_course_combo.currentIndexChanged.connect(self.load_course_students)
        top_row.addWidget(self.manage_course_combo, 1)
        toolbar_layout.addLayout(top_row)

        add_row = QHBoxLayout()
        self.single_stu_combo = QComboBox()
        self.single_stu_combo.setEditable(True)
        self.single_stu_combo.setMinimumWidth(260)
        self.single_stu_combo.setPlaceholderText("输入学号或姓名搜索")

        self.single_stu_combo.setCurrentIndex(-1)

        btn_add_single = QPushButton("添加单人")
        set_button_variant(btn_add_single, "secondary")
        btn_add_single.clicked.connect(self.add_single_student)

        self.college_combo = QComboBox()
        self.college_combo.setEditable(True)

        btn_add_bulk = QPushButton("按学院批量导入")
        set_button_variant(btn_add_bulk, "primary")
        btn_add_bulk.clicked.connect(self.add_bulk_students)

        add_row.addWidget(self.single_stu_combo, 2)
        add_row.addWidget(btn_add_single)
        add_row.addWidget(self.college_combo, 1)
        add_row.addWidget(btn_add_bulk)
        toolbar_layout.addLayout(add_row)
        layout.addWidget(toolbar_card)

        table_card, table_layout = create_surface_card("SurfaceCard", padding=20)
        self.grading_table = QTableWidget()
        self.grading_table.setColumnCount(5)
        self.grading_table.setHorizontalHeaderLabels(["排名", "学号", "姓名", "所属学院", "成绩（双击打分）"])
        self.grading_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.grading_table.setAlternatingRowColors(True)
        table_layout.addWidget(self.grading_table)

        btn_save_scores = QPushButton("保存成绩并刷新排名")
        set_button_variant(btn_save_scores, "success")
        btn_save_scores.clicked.connect(self.save_scores)
        table_layout.addWidget(btn_save_scores, 0, Qt.AlignRight)
        layout.addWidget(table_card, 1)

    def setup_announcement_tab(self):
        layout = QVBoxLayout(self.tab_announcement)
        layout.setSpacing(16)

        board_card, board_layout = create_surface_card("SurfaceCard", padding=22)
        board_layout.addWidget(create_section_header("校内公告与教师通知", "教师可以发布全校公告，也可以按账号隐藏自己不再需要查看的公告。"))
        self.anno_table = QTableWidget()
        self.anno_table.setColumnCount(4)
        self.anno_table.setHorizontalHeaderLabels(["公告ID", "发布时间", "发布者", "公告内容"])
        self.anno_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.anno_table.verticalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)
        self.anno_table.setWordWrap(True)
        self.anno_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.anno_table.setAlternatingRowColors(True)
        board_layout.addWidget(self.anno_table)

        self.btn_hide_anno = QPushButton("隐藏所选公告")
        set_button_variant(self.btn_hide_anno, "danger")
        self.btn_hide_anno.clicked.connect(self.hide_selected_announcement)
        board_layout.addWidget(self.btn_hide_anno, 0, Qt.AlignRight)
        layout.addWidget(board_card, 1)

        publish_card, publish_layout = create_surface_card("SectionCard", padding=22)
        publish_layout.addWidget(create_section_header("发布全校公告", "公告会以当前教师身份作为发布来源写入系统。"))
        self.anno_title = QLineEdit()
        self.anno_title.setPlaceholderText("请输入公告标题，例如：关于课程考核安排的说明")
        self.anno_content = QTextEdit()
        self.anno_content.setPlaceholderText("请输入公告详细内容")
        self.anno_content.setFixedHeight(100)
        publish_layout.addWidget(self.anno_title)
        publish_layout.addWidget(self.anno_content)

        btn_publish = QPushButton("立即发布")
        set_button_variant(btn_publish, "primary")
        btn_publish.clicked.connect(self.publish_announcement)
        publish_layout.addWidget(btn_publish, 0, Qt.AlignRight)
        layout.addWidget(publish_card)

    def on_course_type_changed(self, text):
        self.capacity_input.setEnabled(text == "选修")

    def on_tab_changed(self, index):
        if index == 2:
            self.refresh_manage_course_combo()

    def load_initial_data(self):
        self.college_data = self.db.get_all_colleges()
        self.student_data = self.db.teacher_get_all_students_for_search()
        self.populate_student_search_options()
        self.populate_college_options()
        self.load_my_courses()
        self.load_announcements()

    def populate_student_search_options(self):
        self.single_stu_combo.clear()
        stu_list = []
        for sid, sname in self.student_data:
            display_text = f"{sid} - {sname}"
            self.single_stu_combo.addItem(display_text, sid)
            stu_list.append(display_text)

        stu_completer = QCompleter(stu_list)
        stu_completer.setFilterMode(Qt.MatchContains)
        stu_completer.setCaseSensitivity(Qt.CaseInsensitive)
        self.single_stu_combo.setCompleter(stu_completer)
        self.single_stu_combo.setCurrentIndex(-1)

    def populate_college_options(self):
        self.college_combo.clear()
        college_names = []
        for cid, cname in self.college_data:
            self.college_combo.addItem(cname, cid)
            college_names.append(cname)

        completer = QCompleter(college_names)
        completer.setFilterMode(Qt.MatchContains)
        completer.setCaseSensitivity(Qt.CaseInsensitive)
        self.college_combo.setCompleter(completer)

    def create_course(self):
        c_name = self.course_name_input.text().strip()
        day = self.day_combo.currentIndex() + 1
        time_slot = self.time_combo.currentText()
        course_type = self.type_combo.currentText()
        max_cap = 9999 if course_type == "必修" else self.capacity_input.value()
        credits = self.course_credits.value()

        if not c_name:
            QMessageBox.warning(self, "错误", "课程名称不能为空。")
            return

        success, msg = self.db.teacher_create_course(
            self.teacher_id, c_name, day, time_slot, course_type, max_cap, credits
        )
        if success:
            QMessageBox.information(self, "创建成功", msg)
            self.course_name_input.clear()
            self.load_my_courses()
            self.refresh_manage_course_combo()
        else:
            QMessageBox.warning(self, "创建失败", msg)

    def load_my_courses(self):
        courses = self.db.teacher_get_my_courses(self.teacher_id)
        self.course_table.setRowCount(len(courses))

        open_courses = 0
        grading_courses = 0

        for row_idx, row in enumerate(courses):
            cid, cname, day, time_slot, status, max_cap, is_locked, enrolled, ctype, fail_count = row
            self.course_table.setItem(row_idx, 0, QTableWidgetItem(str(cid)))
            self.course_table.setItem(row_idx, 1, QTableWidgetItem(cname))
            self.course_table.setItem(row_idx, 2, QTableWidgetItem(f"星期{day}"))
            self.course_table.setItem(row_idx, 3, QTableWidgetItem(time_slot))

            if status == "completed":
                self.course_table.setItem(row_idx, 4, QTableWidgetItem(f"{enrolled} 人"))
                self.course_table.setItem(row_idx, 5, QTableWidgetItem("已结课归档"))
                if ctype == "必修" and fail_count > 0:
                    btn_makeup = QPushButton(f"申请补考（{fail_count}人挂科）")
                    set_button_variant(btn_makeup, "warning")
                    btn_makeup.clicked.connect(lambda checked, c=cid: self.open_makeup_dialog(c))
                    self.course_table.setCellWidget(row_idx, 6, btn_makeup)
                else:
                    btn_done = QPushButton("课程已完成")
                    set_button_variant(btn_done, "secondary")
                    btn_done.setEnabled(False)
                    self.course_table.setCellWidget(row_idx, 6, btn_done)
            else:
                open_courses += 1
                if status == "grading":
                    grading_courses += 1
                if ctype == "必修":
                    self.course_table.setItem(row_idx, 4, QTableWidgetItem(f"{enrolled} 人（无限制）"))
                    self.course_table.setItem(row_idx, 5, QTableWidgetItem("必修课程"))
                    btn_lock = QPushButton("无需锁定")
                    set_button_variant(btn_lock, "secondary")
                    btn_lock.setEnabled(False)
                    self.course_table.setCellWidget(row_idx, 6, btn_lock)
                else:
                    self.course_table.setItem(row_idx, 4, QTableWidgetItem(f"{enrolled} / {max_cap} 人"))
                    self.course_table.setItem(row_idx, 5, QTableWidgetItem("已锁定" if is_locked else "开放选课"))
                    btn_lock = QPushButton("解锁课程" if is_locked else "锁定课程")
                    set_button_variant(btn_lock, "success" if is_locked else "danger")
                    btn_lock.clicked.connect(lambda checked, c=cid, l=is_locked: self.toggle_course_lock(c, not l))
                    self.course_table.setCellWidget(row_idx, 6, btn_lock)

        active_makeups = self.db.teacher_get_active_makeups(self.teacher_id)
        grading_courses += len(active_makeups)
        self.metric_course_value.setText(str(len(courses)))
        self.metric_open_value.setText(str(open_courses))
        self.metric_grading_value.setText(str(grading_courses))
        self.metric_open_note.setText("未归档课程数量")
        self.metric_grading_note.setText("含补考评分任务")

    def toggle_course_lock(self, course_id, target_status):
        action = "锁定" if target_status else "解锁"
        reply = QMessageBox.question(
            self,
            "确认操作",
            f"确定要{action}该课程吗？锁定后，学生将无法进行选课和退课操作。",
            QMessageBox.Yes | QMessageBox.No,
        )
        if reply == QMessageBox.Yes:
            success, msg = self.db.teacher_toggle_course_lock(course_id, target_status)
            if success:
                self.load_my_courses()
                QMessageBox.information(self, "操作成功", f"课程已{action}。")
            else:
                QMessageBox.warning(self, "操作失败", msg)

    def refresh_manage_course_combo(self):
        self.manage_course_combo.blockSignals(True)
        self.manage_course_combo.clear()

        courses = self.db.teacher_get_my_courses(self.teacher_id)
        for row in courses:
            if row[4] == "grading":
                self.manage_course_combo.addItem(f"{row[1]}（星期{row[2]} {row[3]}）", f"N_{row[0]}")

        makeups = self.db.teacher_get_active_makeups(self.teacher_id)
        for makeup in makeups:
            self.manage_course_combo.addItem(f"补考评分：{makeup[1]}（{makeup[2]} {makeup[3]}）", f"M_{makeup[0]}")

        self.manage_course_combo.blockSignals(False)
        if self.manage_course_combo.count() > 0:
            self.load_course_students()
        else:
            self.grading_table.setRowCount(0)

    def load_course_students(self):
        combo_data = self.manage_course_combo.currentData()
        if not combo_data:
            self.grading_table.setRowCount(0)
            return

        combo_str = str(combo_data)
        target_id = int(combo_str.split("_")[1])
        if combo_str.startswith("M_"):
            students = self.db.teacher_get_makeup_students(target_id)
        else:
            students = self.db.teacher_get_course_students(target_id)

        self.grading_table.setRowCount(len(students))
        for row_idx, row in enumerate(students):
            item_rank = QTableWidgetItem(str(row_idx + 1))
            item_rank.setFlags(item_rank.flags() & ~Qt.ItemIsEditable)
            self.grading_table.setItem(row_idx, 0, item_rank)

            item_sid = QTableWidgetItem(str(row[0]))
            item_sid.setFlags(item_sid.flags() & ~Qt.ItemIsEditable)
            self.grading_table.setItem(row_idx, 1, item_sid)

            item_name = QTableWidgetItem(str(row[1]))
            item_name.setFlags(item_name.flags() & ~Qt.ItemIsEditable)
            self.grading_table.setItem(row_idx, 2, item_name)

            item_col = QTableWidgetItem(str(row[2]))
            item_col.setFlags(item_col.flags() & ~Qt.ItemIsEditable)
            self.grading_table.setItem(row_idx, 3, item_col)

            score_val = str(row[3]) if row[3] is not None else ""
            item_score = QTableWidgetItem(score_val)
            item_score.setBackground(Qt.yellow if score_val == "" else Qt.white)
            self.grading_table.setItem(row_idx, 4, item_score)

    def add_single_student(self):
        combo_data = self.manage_course_combo.currentData()
        text = self.single_stu_combo.currentText().strip()
        if not combo_data or not text:
            return

        combo_str = str(combo_data)
        if combo_str.startswith("M_"):
            QMessageBox.warning(self, "提示", "补考名单由系统自动生成，无法手动添加学生。")
            return

        target_id = int(combo_str.split("_")[1])
        student_id = text.split(" - ")[0] if " - " in text else text
        success, msg = self.db.teacher_add_student_by_id(target_id, student_id)
        if success:
            self.single_stu_combo.setCurrentIndex(-1)
            self.load_course_students()
        else:
            QMessageBox.warning(self, "提示", msg)

    def add_bulk_students(self):
        combo_data = self.manage_course_combo.currentData()
        college_id = self.college_combo.currentData()
        if not combo_data or not college_id:
            return

        combo_str = str(combo_data)
        if combo_str.startswith("M_"):
            QMessageBox.warning(self, "提示", "补考名单不支持批量导入学生。")
            return

        target_id = int(combo_str.split("_")[1]) if combo_str.startswith("N_") else int(combo_str)
        success, msg = self.db.teacher_add_students_by_college(target_id, college_id)
        QMessageBox.information(self, "批量导入结果", msg)
        if success:
            self.load_course_students()

    def save_scores(self):
        combo_data = self.manage_course_combo.currentData()
        if not combo_data:
            return

        combo_str = str(combo_data)
        is_makeup = combo_str.startswith("M_")
        target_id = int(combo_str.split("_")[1])

        success_count = 0
        failed_messages = []
        for row in range(self.grading_table.rowCount()):
            student_id = self.grading_table.item(row, 1).text()
            score_text = self.grading_table.item(row, 4).text().strip()
            if not score_text:
                continue
            try:
                score = float(score_text)
                if not 0 <= score <= 100:
                    failed_messages.append(f"学号 {student_id}: 成绩必须在 0-100 之间。")
                    continue

                if is_makeup:
                    score = min(score, 60.0)
                    success, msg = self.db.teacher_update_makeup_score(target_id, student_id, score)
                else:
                    success, msg = self.db.teacher_update_score(target_id, student_id, score)

                if success:
                    success_count += 1
                else:
                    failed_messages.append(f"学号 {student_id}: {msg}")
            except ValueError:
                failed_messages.append(f"学号 {student_id}: 成绩必须是数字。")

        if failed_messages:
            QMessageBox.warning(
                self,
                "部分保存失败",
                f"成功保存 {success_count} 条成绩。\n\n失败明细：\n" + "\n".join(failed_messages[:10]),
            )
        else:
            QMessageBox.information(self, "保存成功", f"成功保存了 {success_count} 条成绩。")
        self.load_course_students()

        if is_makeup:
            if failed_messages:
                return
            reply = QMessageBox.question(
                self,
                "结束补考",
                "成绩已保存，是否结束本次补考安排？若仍有不及格学生，后续仍可再次申请补考。",
                QMessageBox.Yes | QMessageBox.No,
            )
            if reply == QMessageBox.Yes:
                success, msg = self.db.teacher_finish_makeup(target_id)
                if success:
                    self.grading_table.setRowCount(0)
                    self.load_my_courses()
                    self.refresh_manage_course_combo()
                    QMessageBox.information(self, "操作成功", msg)
                else:
                    QMessageBox.warning(self, "操作失败", msg)
        else:
            if not failed_messages and self.db.check_all_graded(target_id):
                reply = QMessageBox.question(
                    self,
                    "结课确认",
                    "所有学生均已录入成绩，是否结课？",
                    QMessageBox.Yes | QMessageBox.No,
                    QMessageBox.No,
                )
                if reply == QMessageBox.Yes:
                    if self.db.mark_course_completed(target_id):
                        QMessageBox.information(self, "结课成功", "课程已归档。")
                        self.grading_table.setRowCount(0)
                        self.load_my_courses()
                        self.refresh_manage_course_combo()
                    else:
                        QMessageBox.warning(self, "结课失败", "课程结课未成功，请稍后重试。")

    def load_announcements(self):
        data = self.db.get_announcements(self.teacher_id)
        self.anno_table.setRowCount(len(data))
        for row_idx, row in enumerate(data):
            self.anno_table.setItem(row_idx, 0, QTableWidgetItem(str(row[0])))
            self.anno_table.setItem(row_idx, 1, QTableWidgetItem(str(row[4])))
            self.anno_table.setItem(row_idx, 2, QTableWidgetItem(str(row[3])))
            self.anno_table.setItem(row_idx, 3, QTableWidgetItem(f"【{row[1]}】\n{row[2]}"))

    def publish_announcement(self):
        title = self.anno_title.text().strip()
        content = self.anno_content.toPlainText().strip()
        if not title or not content:
            QMessageBox.warning(self, "错误", "标题和内容不能为空。")
            return

        author = f"教师 (工号: {self.teacher_id})"
        success, msg = self.db.add_announcement(title, content, author)
        if success:
            QMessageBox.information(self, "发布成功", msg)
            self.anno_title.clear()
            self.anno_content.clear()
            self.load_announcements()
        else:
            QMessageBox.warning(self, "发布失败", msg)

    def open_makeup_dialog(self, course_id):
        dialog = QDialog(self)
        dialog.setWindowTitle("申请补考安排")
        dialog.setStyleSheet(SCUT_QSS)
        layout = QVBoxLayout(dialog)

        layout.addWidget(QLabel("选择补考日期（会同步到课表）："))
        from PyQt5.QtWidgets import QDateEdit  # local import to keep top tidy
        date_edit = QDateEdit()
        date_edit.setCalendarPopup(True)
        date_edit.setDate(self.next_weekday(QDate.currentDate().addDays(7)))
        layout.addWidget(date_edit)

        hint = QLabel("系统仅允许将补考安排在周一至周五。")
        hint.setObjectName("SubtleHint")
        layout.addWidget(hint)

        layout.addWidget(QLabel("选择补考节次："))
        time_combo = QComboBox()
        time_combo.addItems(["第1-2节", "第3-4节", "第5-6节", "第7-8节", "第9-10节", "晚上"])
        layout.addWidget(time_combo)

        btn = QPushButton("发布补考安排")
        set_button_variant(btn, "warning")
        btn.clicked.connect(dialog.accept)
        layout.addWidget(btn)

        if dialog.exec_() == QDialog.Accepted:
            if date_edit.date().dayOfWeek() > 5:
                QMessageBox.warning(self, "日期无效", "教师补考设置不能安排在周六和周日。")
                return
            date_str = date_edit.date().toString("yyyy-MM-dd")
            time_slot = time_combo.currentText()
            success, msg = self.db.teacher_apply_makeup(course_id, date_str, time_slot)
            if success:
                QMessageBox.information(self, "发布成功", "补考申请已发布。")
                self.refresh_manage_course_combo()
                self.load_my_courses()
            else:
                QMessageBox.warning(self, "发布失败", f"补考发布失败：{msg}")

    @staticmethod
    def next_weekday(target_date):
        while target_date.dayOfWeek() > 5:
            target_date = target_date.addDays(1)
        return target_date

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
            "确定要隐藏这条公告吗？隐藏后仅对你自己不可见，不影响其他人。",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if reply == QMessageBox.Yes:
            success, msg = self.db.hide_announcement(self.teacher_id, ann_id)
            if success:
                QMessageBox.information(self, "操作成功", msg)
                self.load_announcements()
            else:
                QMessageBox.warning(self, "操作失败", msg)


if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    window = TeacherWindow("T10001")
    window.show()
    sys.exit(app.exec_())
