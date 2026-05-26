import csv
import sys

from PyQt5.QtCore import QTimer, Qt
from PyQt5.QtGui import QColor
from PyQt5.QtWidgets import (
    QApplication,
    QFileDialog,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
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


class StudentWindow(QWidget):
    def __init__(self, student_id, user_context=None):
        super().__init__()
        self.user_context = user_context or {}
        self.student_id = student_id
        self.db = DBHelper(actor=self.user_context)
        self.current_profile = {}
        self.init_ui()
        QTimer.singleShot(0, self.load_initial_data)

    def init_ui(self):
        self.setObjectName("AppWindow")
        self.setWindowTitle(f"高校学籍管理与教务数据安全系统 - 学生端 ({self.student_id})")
        self.resize(1360, 900)
        self.setMinimumSize(1180, 760)
        self.setStyleSheet(SCUT_QSS)

        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(20, 20, 20, 20)
        main_layout.setSpacing(18)

        banner = create_banner(
            "学生综合服务工作台",
            "面向在校学生的课表、选课、公告、成绩与个人敏感信息管理中心。",
            badge_text=f"学号 {self.student_id}",
            logo_widget=create_scut_logo_lockup(on_dark=True, compact=True),
        )
        main_layout.addWidget(banner)

        metric_row = QHBoxLayout()
        metric_row.setSpacing(16)
        self.metric_announcement_card, self.metric_announcement_value, _ = create_metric_card(
            "公告数量", note="当前可见的校内通知", accent=SCUT_COLORS["primary"]
        )
        self.metric_schedule_card, self.metric_schedule_value, _ = create_metric_card(
            "已选课程", note="包含必修与选修课程", accent=SCUT_COLORS["info"]
        )
        self.metric_avg_card, self.metric_avg_value, self.metric_avg_note = create_metric_card(
            "总平均分", note="实时根据成绩单计算", accent=SCUT_COLORS["success"]
        )
        metric_row.addWidget(self.metric_announcement_card)
        metric_row.addWidget(self.metric_schedule_card)
        metric_row.addWidget(self.metric_avg_card)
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
        self.tab_profile = QWidget()
        self.tab_schedule = QWidget()
        self.tab_enroll = QWidget()
        self.tab_transcript = QWidget()

        self.setup_announcement_tab()
        self.setup_profile_tab()
        self.setup_schedule_tab()
        self.setup_enroll_tab()
        self.setup_transcript_tab()

        self.tabs.addTab(self.tab_announcement, "学校公告")
        self.tabs.addTab(self.tab_profile, "个人档案")
        self.tabs.addTab(self.tab_schedule, "我的课表")
        self.tabs.addTab(self.tab_enroll, "选修报名")
        self.tabs.addTab(self.tab_transcript, "成绩单")
        self.tabs.currentChanged.connect(self.on_tab_changed)

    def handle_logout(self):
        main_win = self.window()
        if hasattr(main_win, "stacked_widget"):
            main_win.stacked_widget.setCurrentIndex(0)
            main_win.resize(1280, 820)
            if hasattr(main_win, "login_pwd"):
                main_win.login_pwd.clear()

    def setup_announcement_tab(self):
        layout = QVBoxLayout(self.tab_announcement)
        layout.setSpacing(16)

        tips_card, tips_layout = create_surface_card("SectionCard", padding=22)
        tips_layout.addWidget(create_section_header("学校公告板", "请及时关注教务处和教师发布的最新安排，删除仅对当前账号隐藏。"))
        layout.addWidget(tips_card)

        table_card, table_layout = create_surface_card("SurfaceCard", padding=20)
        self.anno_table = QTableWidget()
        self.anno_table.setColumnCount(4)
        self.anno_table.setHorizontalHeaderLabels(["公告ID", "发布时间", "发布来源", "公告详情"])
        self.anno_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.anno_table.verticalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)
        self.anno_table.setWordWrap(True)
        self.anno_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.anno_table.setAlternatingRowColors(True)
        table_layout.addWidget(self.anno_table)

        self.btn_hide_anno = QPushButton("隐藏所选公告")
        set_button_variant(self.btn_hide_anno, "danger")
        self.btn_hide_anno.clicked.connect(self.hide_selected_announcement)
        table_layout.addWidget(self.btn_hide_anno, 0, Qt.AlignRight)
        layout.addWidget(table_card, 1)

    def setup_profile_tab(self):
        layout = QHBoxLayout(self.tab_profile)
        layout.setSpacing(18)

        summary_card, summary_layout = create_surface_card("ProfileHighlight", padding=24)
        summary_layout.addWidget(create_section_header("个人概览", "只读信息与身份展示区域。"))
        self.profile_summary_name = QLabel("学生姓名")
        self.profile_summary_name.setStyleSheet("font-size: 28px; font-weight: 700; background: transparent;")
        self.profile_summary_id = QLabel(f"学号 {self.student_id}")
        self.profile_summary_id.setStyleSheet(f"font-size: 14px; color: {SCUT_COLORS['muted']}; background: transparent;")
        summary_layout.addWidget(self.profile_summary_name)
        summary_layout.addWidget(self.profile_summary_id)

        self.profile_labels = {}
        for title in ["学号", "姓名", "性别", "所属学院", "登录账号"]:
            block = QFrame()
            block.setObjectName("ToolbarCard")
            row = QVBoxLayout(block)
            row.setContentsMargins(16, 14, 16, 14)
            caption = QLabel(title)
            caption.setObjectName("MetricTitle")
            value = QLabel("--")
            value.setStyleSheet("font-size: 16px; font-weight: 700; background: transparent;")
            row.addWidget(caption)
            row.addWidget(value)
            self.profile_labels[title] = value
            summary_layout.addWidget(block)
        summary_layout.addStretch()

        edit_card, edit_layout = create_surface_card("SurfaceCard", padding=24)
        edit_layout.addWidget(create_section_header("敏感信息管理", "修改手机号、邮箱、身份证号前需要验证当前登录密码。"))

        self.profile_inputs = {}
        edit_form = QFormLayout()
        edit_form.setHorizontalSpacing(18)
        edit_form.setVerticalSpacing(14)
        for title in ["手机号", "邮箱", "身份证号"]:
            field = QLineEdit()
            field.setPlaceholderText(f"请输入{title}")
            self.profile_inputs[title] = field
            edit_form.addRow(title, field)

        self.profile_password = QLineEdit()
        self.profile_password.setEchoMode(QLineEdit.Password)
        self.profile_password.setPlaceholderText("请输入当前登录密码以确认修改")
        edit_form.addRow("密码验证", self.profile_password)
        edit_layout.addLayout(edit_form)

        notice = QLabel("系统会对敏感字段变更进行高风险审计记录，以满足数据安全要求。")
        notice.setObjectName("SubtleHint")
        notice.setWordWrap(True)
        edit_layout.addWidget(notice)

        btn_row = QHBoxLayout()
        btn_refresh = QPushButton("刷新信息")
        set_button_variant(btn_refresh, "secondary")
        btn_refresh.clicked.connect(self.load_profile)
        btn_save = QPushButton("保存修改")
        set_button_variant(btn_save, "primary")
        btn_save.clicked.connect(self.save_profile_changes)
        btn_row.addWidget(btn_refresh)
        btn_row.addWidget(btn_save)
        edit_layout.addLayout(btn_row)
        edit_layout.addStretch()

        layout.addWidget(summary_card, 8)
        layout.addWidget(edit_card, 12)

    def setup_schedule_tab(self):
        layout = QVBoxLayout(self.tab_schedule)
        layout.setSpacing(16)

        intro_card, intro_layout = create_surface_card("SectionCard", padding=22)
        intro_layout.addWidget(create_section_header("周课表视图", "必修课不可退选；未锁定的选修课可直接在课表卡片内完成退选。"))
        layout.addWidget(intro_card)

        table_card, table_layout = create_surface_card("SurfaceCard", padding=20)
        self.schedule_table = QTableWidget()
        self.schedule_table.setColumnCount(5)
        self.schedule_table.setHorizontalHeaderLabels(["星期一", "星期二", "星期三", "星期四", "星期五"])
        self.schedule_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.schedule_table.verticalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.schedule_table.setWordWrap(True)
        table_layout.addWidget(self.schedule_table)
        layout.addWidget(table_card, 1)

    def setup_enroll_tab(self):
        layout = QVBoxLayout(self.tab_enroll)
        layout.setSpacing(16)

        filter_card, filter_layout = create_surface_card("ToolbarCard", padding=20)
        filter_layout.addWidget(create_section_header("开放选修课", "仅展示当前可报名的选修课，满员或被教师锁定的课程不可报名。"))

        search_row = QHBoxLayout()
        self.course_search_input = QLineEdit()
        self.course_search_input.setPlaceholderText("输入选修课名称进行模糊搜索")
        btn_search = QPushButton("搜索课程")
        set_button_variant(btn_search, "primary")
        btn_search.clicked.connect(self.load_available_courses)
        search_row.addWidget(self.course_search_input)
        search_row.addWidget(btn_search)
        filter_layout.addLayout(search_row)
        layout.addWidget(filter_card)

        table_card, table_layout = create_surface_card("SurfaceCard", padding=20)
        self.available_table = QTableWidget()
        self.available_table.setColumnCount(8)
        self.available_table.setHorizontalHeaderLabels(
            ["课程ID", "课程名称", "授课教师", "星期", "节次", "属性", "选课人数", "操作"]
        )
        self.available_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.available_table.setAlternatingRowColors(True)
        table_layout.addWidget(self.available_table)
        layout.addWidget(table_card, 1)

    def setup_transcript_tab(self):
        layout = QVBoxLayout(self.tab_transcript)
        layout.setSpacing(16)

        stats_row = QHBoxLayout()
        stats_row.setSpacing(16)
        self.comp_card, self.lbl_compulsory_avg, _ = create_metric_card(
            "必修课均分", note="按学分加权计算", accent=SCUT_COLORS["primary"]
        )
        self.elec_card, self.lbl_elective_avg, _ = create_metric_card(
            "选修课均分", note="按算术平均计算", accent=SCUT_COLORS["warning"]
        )
        self.total_card, self.lbl_total_avg, _ = create_metric_card(
            "总平均分", note="综合展示当前成绩表现", accent=SCUT_COLORS["success"]
        )
        stats_row.addWidget(self.comp_card)
        stats_row.addWidget(self.elec_card)
        stats_row.addWidget(self.total_card)
        layout.addLayout(stats_row)

        table_card, table_layout = create_surface_card("SurfaceCard", padding=20)
        table_layout.addWidget(create_section_header("成绩单明细", "支持导出标准 CSV 成绩单。"))
        self.transcript_table = QTableWidget()
        self.transcript_table.setColumnCount(6)
        self.transcript_table.setHorizontalHeaderLabels(["课程编号", "课程名称", "任课教师", "课程性质", "学分", "成绩"])
        self.transcript_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.transcript_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.transcript_table.setAlternatingRowColors(True)
        table_layout.addWidget(self.transcript_table)

        btn_export = QPushButton("导出标准成绩单 CSV")
        set_button_variant(btn_export, "success")
        btn_export.clicked.connect(self.export_transcript)
        table_layout.addWidget(btn_export, 0, Qt.AlignRight)
        layout.addWidget(table_card, 1)

    def on_tab_changed(self, index):
        tab_loaders = {
            0: self.load_announcements,
            1: self.load_profile,
            2: self.load_schedule,
            3: self.load_available_courses,
            4: self.load_transcript,
        }
        loader = tab_loaders.get(index)
        if loader:
            loader()

    def load_initial_data(self):
        self.load_all_data()

    def load_all_data(self):
        self.load_profile()
        self.load_available_courses()
        self.load_schedule()
        self.load_transcript()
        self.load_announcements()

    def load_profile(self):
        profile = self.db.student_get_profile(self.student_id)
        self.current_profile = profile or {}
        if not profile:
            for label in self.profile_labels.values():
                label.setText("读取失败")
            return

        self.profile_summary_name.setText(str(profile.get("name", "学生用户")))
        self.profile_summary_id.setText(f"学号 {profile.get('student_id', self.student_id)}")
        mapping = {
            "学号": profile.get("student_id", "--"),
            "姓名": profile.get("name", "--"),
            "性别": profile.get("gender", "--"),
            "所属学院": profile.get("college_name", "--"),
            "登录账号": profile.get("username", "--"),
        }
        for key, value in mapping.items():
            self.profile_labels[key].setText(str(value))

        self.profile_inputs["手机号"].setText("" if profile.get("phone") == "未填写" else str(profile.get("phone", "")))
        self.profile_inputs["邮箱"].setText("" if profile.get("email") == "未填写" else str(profile.get("email", "")))
        self.profile_inputs["身份证号"].setText("" if profile.get("id_card_no") == "未填写" else str(profile.get("id_card_no", "")))
        self.profile_password.clear()

    def save_profile_changes(self):
        phone = self.profile_inputs["手机号"].text().strip()
        email = self.profile_inputs["邮箱"].text().strip()
        id_card_no = self.profile_inputs["身份证号"].text().strip()
        current_password = self.profile_password.text()

        success, message = self.db.student_update_profile(
            self.student_id,
            current_password=current_password,
            phone=phone,
            email=email,
            id_card_no=id_card_no,
        )
        if success:
            QMessageBox.information(self, "保存成功", message)
            self.load_profile()
        else:
            QMessageBox.warning(self, "保存失败", message)

    def load_available_courses(self):
        kw = self.course_search_input.text().strip()
        courses = self.db.student_get_available_courses(self.student_id, kw)
        self.available_table.setRowCount(len(courses))
        for row_idx, row in enumerate(courses):
            cid, cname, teacher, day, time_slot, ctype, max_cap, enrolled = row
            self.available_table.setItem(row_idx, 0, QTableWidgetItem(str(cid)))
            self.available_table.setItem(row_idx, 1, QTableWidgetItem(cname))
            self.available_table.setItem(row_idx, 2, QTableWidgetItem(teacher))
            self.available_table.setItem(row_idx, 3, QTableWidgetItem(str(day)))
            self.available_table.setItem(row_idx, 4, QTableWidgetItem(time_slot))
            self.available_table.setItem(row_idx, 5, QTableWidgetItem(ctype))
            self.available_table.setItem(row_idx, 6, QTableWidgetItem(f"{enrolled} / {max_cap}"))

            btn_enroll = QPushButton("选课")
            if enrolled >= max_cap:
                btn_enroll.setText("已满")
                btn_enroll.setEnabled(False)
                set_button_variant(btn_enroll, "secondary")
            else:
                set_button_variant(btn_enroll, "success")
                btn_enroll.clicked.connect(lambda checked, c=cid: self.handle_enroll_drop(c, "enroll"))
            self.available_table.setCellWidget(row_idx, 7, btn_enroll)

    def load_schedule(self):
        schedule = self.db.student_get_schedule(self.student_id)
        time_slots = sorted(list({row[4] for row in schedule}))
        if not time_slots:
            time_slots = ["第1-2节", "第3-4节", "第5-6节", "第7-8节", "晚上"]

        self.schedule_table.setRowCount(len(time_slots))
        self.schedule_table.setVerticalHeaderLabels(time_slots)
        self.schedule_table.clearContents()

        for row_data in schedule:
            cid, cname, teacher, day, time_slot, new_date, new_time_slot, course_type, is_locked = row_data
            col_idx = day - 1
            if time_slot not in time_slots or col_idx < 0 or col_idx > 4:
                continue
            row_idx = time_slots.index(time_slot)

            cell_widget = QFrame()
            cell_widget.setObjectName("ToolbarCard")
            cell_layout = QVBoxLayout(cell_widget)
            cell_layout.setContentsMargins(10, 10, 10, 10)
            cell_layout.setSpacing(8)

            title = QLabel(f"{cname}\n{teacher}")
            title.setAlignment(Qt.AlignCenter)
            title.setWordWrap(True)
            title.setStyleSheet("font-weight: 700; background: transparent;")
            cell_layout.addWidget(title)

            type_label = QLabel(f"{course_type}课程")
            type_label.setAlignment(Qt.AlignCenter)
            type_label.setStyleSheet(
                f"color: {SCUT_COLORS['primary']}; background: transparent;" if course_type == "必修"
                else f"color: {SCUT_COLORS['success']}; background: transparent;"
            )
            cell_layout.addWidget(type_label)

            if new_date:
                adjust_label = QLabel(f"调课通知\n{new_date} {new_time_slot}")
                adjust_label.setAlignment(Qt.AlignCenter)
                adjust_label.setWordWrap(True)
                adjust_label.setStyleSheet(
                    "background: #FBEAEC; color: #A61B29; border-radius: 10px; padding: 8px; font-weight: 700;"
                )
                cell_layout.addWidget(adjust_label)

            if course_type == "选修":
                if is_locked:
                    locked_label = QLabel("教师已锁定")
                    locked_label.setAlignment(Qt.AlignCenter)
                    locked_label.setStyleSheet(
                        f"color: {SCUT_COLORS['warning']}; background: transparent; font-size: 12px;"
                    )
                    cell_layout.addWidget(locked_label)
                else:
                    btn_drop = QPushButton("退选")
                    set_button_variant(btn_drop, "danger")
                    btn_drop.clicked.connect(lambda checked, c=cid: self.handle_enroll_drop(c, "drop"))
                    cell_layout.addWidget(btn_drop)

            cell_layout.addStretch()
            self.schedule_table.setCellWidget(row_idx, col_idx, cell_widget)

        self.metric_schedule_value.setText(str(len(schedule)))

    def handle_enroll_drop(self, course_id, action):
        success, msg = self.db.student_enroll_drop_course(self.student_id, course_id, action)
        if success:
            QMessageBox.information(self, "操作成功", msg)
            self.load_all_data()
        else:
            QMessageBox.warning(self, "操作失败", msg)

    def load_transcript(self):
        data = self.db.student_get_transcript(self.student_id)
        self.transcript_table.setRowCount(len(data))

        compulsory_scores = []
        elective_scores = []

        for row_idx, row_data in enumerate(data):
            cid, cname, teacher, ctype, credits, score = row_data
            self.transcript_table.setItem(row_idx, 0, QTableWidgetItem(str(cid)))
            self.transcript_table.setItem(row_idx, 1, QTableWidgetItem(cname))
            self.transcript_table.setItem(row_idx, 2, QTableWidgetItem(teacher))

            type_item = QTableWidgetItem(ctype)
            type_item.setForeground(QColor(SCUT_COLORS["primary"] if ctype == "必修" else SCUT_COLORS["success"]))
            self.transcript_table.setItem(row_idx, 3, type_item)

            credits_val = int(credits) if credits else 0
            self.transcript_table.setItem(row_idx, 4, QTableWidgetItem(str(credits_val) if ctype == "必修" else "-"))

            score_val = float(score)
            score_item = QTableWidgetItem(f"{score_val:.1f}")
            font = score_item.font()
            font.setBold(True)
            score_item.setFont(font)
            if score_val < 60:
                score_item.setForeground(QColor(SCUT_COLORS["danger"]))
                score_item.setText(f"{score_val:.1f} (不及格)")
            self.transcript_table.setItem(row_idx, 5, score_item)

            if ctype == "必修":
                compulsory_scores.append((score_val, credits_val))
            else:
                elective_scores.append(score_val)

        if compulsory_scores:
            total_weighted_score = sum(score * credits for score, credits in compulsory_scores)
            total_credits = sum(credits for _, credits in compulsory_scores)
            comp_avg = total_weighted_score / total_credits if total_credits > 0 else 0
        else:
            comp_avg = 0

        elec_avg = sum(elective_scores) / len(elective_scores) if elective_scores else 0
        total_avg = (comp_avg + elec_avg) / 2 if compulsory_scores and elective_scores else (comp_avg or elec_avg)

        self.lbl_compulsory_avg.setText(f"{comp_avg:.2f}")
        self.lbl_elective_avg.setText(f"{elec_avg:.2f}")
        self.lbl_total_avg.setText(f"{total_avg:.2f}")
        self.metric_avg_value.setText(f"{total_avg:.2f}")
        self.metric_avg_note.setText("必修学分加权 + 选修均分综合")

    def export_transcript(self):
        path, _ = QFileDialog.getSaveFileName(
            self, "保存成绩单", f"成绩单_学号{self.student_id}.csv", "CSV Files (*.csv)"
        )
        if not path:
            return

        try:
            with open(path, mode="w", newline="", encoding="utf-8-sig") as file_obj:
                writer = csv.writer(file_obj)
                writer.writerow(["课程编号", "课程名称", "任课教师", "课程性质", "学分", "成绩"])
                for row in range(self.transcript_table.rowCount()):
                    row_data = []
                    for col in range(self.transcript_table.columnCount()):
                        item = self.transcript_table.item(row, col)
                        row_data.append(item.text() if item else "")
                    writer.writerow(row_data)

                writer.writerow([])
                writer.writerow(["【统计汇总】"])
                writer.writerow(["必修课加权平均分", self.lbl_compulsory_avg.text()])
                writer.writerow(["选修课平均分", self.lbl_elective_avg.text()])
                writer.writerow(["总平均分", self.lbl_total_avg.text()])

            QMessageBox.information(self, "导出成功", f"成绩单已成功导出至：\n{path}")
            self.db.record_export_transcript(self.student_id, path)
        except Exception as exc:
            QMessageBox.warning(self, "导出失败", f"文件导出时发生错误：\n{exc}")

    def load_announcements(self):
        data = self.db.get_announcements(self.student_id)
        self.anno_table.setRowCount(len(data))
        for row_idx, row in enumerate(data):
            self.anno_table.setItem(row_idx, 0, QTableWidgetItem(str(row[0])))
            self.anno_table.setItem(row_idx, 1, QTableWidgetItem(str(row[4])))

            author_item = QTableWidgetItem(str(row[3]))
            author_item.setForeground(QColor(SCUT_COLORS["info"]))
            self.anno_table.setItem(row_idx, 2, author_item)

            text = f"【{row[1]}】\n{row[2]}"
            self.anno_table.setItem(row_idx, 3, QTableWidgetItem(text))

        self.metric_announcement_value.setText(str(len(data)))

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
            success, msg = self.db.hide_announcement(self.student_id, ann_id)
            if success:
                QMessageBox.information(self, "操作成功", msg)
                self.load_announcements()
            else:
                QMessageBox.warning(self, "操作失败", msg)


if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    window = StudentWindow("20240001")
    window.show()
    sys.exit(app.exec_())
