import sys
import cv2
import sqlite3
import csv
import datetime
import time  # 【新增】用于时间戳和防抖冷却
from PyQt5.QtWidgets import QApplication, QMainWindow, QPushButton, QLabel, QVBoxLayout, QHBoxLayout, QWidget, \
    QFileDialog, QMessageBox, QTableWidget, QTableWidgetItem, QHeaderView
from PyQt5.QtGui import QImage, QPixmap, QFont
from PyQt5.QtCore import Qt, QTimer
from ultralytics import YOLO


class AdvancedRoadDetectionSystem(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("智能路面病害检测与数据归档系统 v4.0 (企业控制台版)")
        self.resize(1300, 800)

        self.class_names = {0: '网状裂缝', 1: '横向裂缝', 2: '纵向裂缝', 3: '坑洼'}

        # 【新增】防抖冷却字典：记录每种病害上一次被写入数据库的时间
        self.defect_cooldowns = {}
        self.total_recorded = 0  # 记录本次巡检总共抓拍了多少个问题

        self.init_db()

        print("⏳ 正在加载 AI 引擎，请稍候...")
        try:
            # 填入你的 best.pt 路径
            self.model = YOLO(
                r'D:\Graduation Project\RoadDetectProject_v2\runs\detect\Road_Detection\roboflow_ultimate_v3\weights\best.pt')
            print("✅ 模型加载成功！")
        except Exception as e:
            QMessageBox.critical(self, "错误", f"模型加载失败！\n{e}")
            sys.exit()

        self.video_capture = None
        self.timer = QTimer()
        self.timer.timeout.connect(self.process_video_frame)

        self.init_ui()

    # ==================== 数据库逻辑 ====================
    def init_db(self):
        self.conn = sqlite3.connect('defects_log.db')
        self.cursor = self.conn.cursor()
        self.cursor.execute('''
                            CREATE TABLE IF NOT EXISTS defect_records
                            (
                                id
                                INTEGER
                                PRIMARY
                                KEY
                                AUTOINCREMENT,
                                detect_time
                                TEXT,
                                defect_type
                                TEXT,
                                confidence
                                REAL,
                                severity
                                TEXT,
                                suggested_action
                                TEXT
                            )
                            ''')
        self.conn.commit()

    def record_to_db(self, detect_time_full, defect_type, conf, severity, action):
        self.cursor.execute('''
                            INSERT INTO defect_records (detect_time, defect_type, confidence, severity, suggested_action)
                            VALUES (?, ?, ?, ?, ?)
                            ''', (detect_time_full, defect_type, conf, severity, action))
        self.conn.commit()

    def export_report(self):
        self.cursor.execute("SELECT * FROM defect_records ORDER BY id DESC")  # 导出时最新的排在最前面
        records = self.cursor.fetchall()

        if not records:
            QMessageBox.information(self, "提示", "数据库目前为空，没有可导出的记录。")
            return

        file_path, _ = QFileDialog.getSaveFileName(self, "保存维修清单", "路面病害维修派单表.csv", "CSV Files (*.csv)")
        if file_path:
            with open(file_path, 'w', newline='', encoding='utf-8-sig') as f:
                writer = csv.writer(f)
                writer.writerow(['记录编号', '检测时间', '病害类型', 'AI置信度', '严重程度', '工程部处理建议'])
                writer.writerows(records)
            QMessageBox.information(self, "成功", f"🎉 派单表已成功导出！")

    # ==================== UI 界面 ====================
    def init_ui(self):
        main_widget = QWidget()
        self.setCentralWidget(main_widget)
        main_layout = QHBoxLayout(main_widget)

        # 左侧区
        left_layout = QVBoxLayout()
        self.image_label = QLabel("请上传照片或行车视频开始巡检")
        self.image_label.setAlignment(Qt.AlignCenter)
        self.image_label.setStyleSheet(
            "background-color: #1e1e1e; color: #4CAF50; font-size: 24px; font-weight: bold; border: 3px solid #333;")
        self.image_label.setMinimumSize(800, 600)
        left_layout.addWidget(self.image_label)

        btn_layout = QHBoxLayout()
        self.btn_img = QPushButton("🖼️ 抓拍静态照片")
        self.btn_img.clicked.connect(self.upload_image)
        self.btn_video = QPushButton("🎥 启动视频巡检")
        self.btn_video.clicked.connect(self.upload_video)
        self.btn_stop = QPushButton("⏹️ 结束巡检")
        self.btn_stop.clicked.connect(self.stop_video)
        self.btn_stop.setEnabled(False)

        for btn in [self.btn_img, self.btn_video, self.btn_stop]:
            btn.setMinimumHeight(45)
            btn.setFont(QFont("微软雅黑", 12, QFont.Bold))
            btn_layout.addWidget(btn)

        left_layout.addLayout(btn_layout)
        main_layout.addLayout(left_layout, stretch=7)

        # 右侧：日志流数据大屏
        right_layout = QVBoxLayout()
        title_label = QLabel("📊 实时高危病害拦截日志")
        title_label.setFont(QFont("微软雅黑", 16, QFont.Bold))
        title_label.setAlignment(Qt.AlignCenter)
        right_layout.addWidget(title_label)

        self.stats_label = QLabel("本次巡检累计拦截：0 处")
        self.stats_label.setFont(QFont("微软雅黑", 14))
        self.stats_label.setStyleSheet("color: #FF5722; font-weight: bold;")
        right_layout.addWidget(self.stats_label)

        self.table = QTableWidget(0, 4)
        # 【修改】表头变成了时间流格式
        self.table.setHorizontalHeaderLabels(['抓拍时间', '病害类型', '危险评级', '派单动作'])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        right_layout.addWidget(self.table)

        self.btn_export = QPushButton("📑 一键生成工程派单 (Excel)")
        self.btn_export.setMinimumHeight(50)
        self.btn_export.setStyleSheet("background-color: #FF9800; color: white; font-size: 14px; font-weight: bold;")
        self.btn_export.clicked.connect(self.export_report)
        right_layout.addWidget(self.btn_export)

        main_layout.addLayout(right_layout, stretch=3)

    # ==================== 业务流转 ====================
    def upload_image(self):
        self.stop_video()
        file_name, _ = QFileDialog.getOpenFileName(self, "选择路面照片", "", "Image Files (*.png *.jpg *.jpeg)")
        if file_name:
            self.image_label.setText("🕵️‍♂️ AI 正在分析...")
            QApplication.processEvents()
            frame = cv2.imread(file_name)
            self.run_yolo_and_update_ui(frame)

    def upload_video(self):
        file_name, _ = QFileDialog.getOpenFileName(self, "选择行车视频", "", "Video Files (*.mp4 *.avi)")
        if file_name:
            self.video_capture = cv2.VideoCapture(file_name)
            self.btn_stop.setEnabled(True)
            self.btn_img.setEnabled(False)
            self.btn_video.setEnabled(False)
            self.timer.start(30)

    def process_video_frame(self):
        if self.video_capture:
            ret, frame = self.video_capture.read()
            if ret:
                self.run_yolo_and_update_ui(frame)
            else:
                self.stop_video()

    def stop_video(self):
        self.timer.stop()
        if self.video_capture:
            self.video_capture.release()
            self.video_capture = None
        self.btn_stop.setEnabled(False)
        self.btn_img.setEnabled(True)
        self.btn_video.setEnabled(True)

    def run_yolo_and_update_ui(self, frame):
        img_area = frame.shape[0] * frame.shape[1]
        results = self.model.predict(source=frame, conf=0.30, imgsz=800, verbose=False)

        annotated_frame = results[0].plot()
        self.display_image_from_array(annotated_frame)

        boxes = results[0].boxes
        current_time_sec = time.time()  # 获取当前时间秒数，用于算冷却

        for box in boxes:
            cls_id = int(box.cls[0])
            conf = float(box.conf[0])
            name = self.class_names.get(cls_id, "未知")

            x1, y1, x2, y2 = box.xyxy[0]
            box_area = (float(x2) - float(x1)) * (float(y2) - float(y1))
            area_ratio = box_area / img_area

            if area_ratio > 0.05:
                severity = "🔴 严重"
                action = "紧急派单"
            elif area_ratio > 0.01:
                severity = "🟡 中等"
                action = "列入计划"
            else:
                severity = "🟢 轻微"
                action = "日常巡视"

            # 【核心逻辑】：只有中等或严重的病害，才进入日志流和数据库
            if severity in ["🔴 严重", "🟡 中等"]:
                # 检查该病害的冷却时间（同类型病害，2秒内不再重复记录）
                last_record_time = self.defect_cooldowns.get(name, 0)
                if current_time_sec - last_record_time > 2.0:
                    # 1. 刷新冷却时间
                    self.defect_cooldowns[name] = current_time_sec

                    # 2. 准备时间戳
                    now_time = datetime.datetime.now()
                    time_ui = now_time.strftime("%H:%M:%S")  # 界面上只看几点几分
                    time_db = now_time.strftime("%Y-%m-%d %H:%M:%S")  # 数据库存完整时间

                    # 3. 记录到 SQLite 数据库
                    self.record_to_db(time_db, name, round(conf, 2), severity, action)

                    # 4. 更新计分板
                    self.total_recorded += 1
                    self.stats_label.setText(f"本次巡检累计拦截：{self.total_recorded} 处")

                    # 5. 更新 UI 表格（始终插入到第 0 行，也就是最顶端）
                    self.table.insertRow(0)
                    self.table.setItem(0, 0, QTableWidgetItem(time_ui))
                    self.table.setItem(0, 1, QTableWidgetItem(name))
                    self.table.setItem(0, 2, QTableWidgetItem(severity))
                    self.table.setItem(0, 3, QTableWidgetItem(action))

                    # 6. 保护内存：如果表格超过 50 行，删除最后一行
                    if self.table.rowCount() > 50:
                        self.table.removeRow(50)

    def display_image_from_array(self, img_array):
        img_rgb = cv2.cvtColor(img_array, cv2.COLOR_BGR2RGB)
        h, w, ch = img_rgb.shape
        bytes_per_line = ch * w
        q_img = QImage(img_rgb.data, w, h, bytes_per_line, QImage.Format_RGB888)
        pixmap = QPixmap.fromImage(q_img)
        scaled_pixmap = pixmap.scaled(self.image_label.width(), self.image_label.height(), Qt.KeepAspectRatio,
                                      Qt.SmoothTransformation)
        self.image_label.setPixmap(scaled_pixmap)

    def closeEvent(self, event):
        if hasattr(self, 'conn'):
            self.conn.close()
        event.accept()


if __name__ == '__main__':
    app = QApplication(sys.argv)
    window = AdvancedRoadDetectionSystem()
    window.show()
    sys.exit(app.exec_())