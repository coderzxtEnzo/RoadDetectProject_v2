import sys
import cv2
import sqlite3
import datetime
import time
import numpy as np
from PIL import Image, ImageDraw, ImageFont  # 【新增】用于解决 OpenCV 不支持中文标框的问题
from PyQt5.QtWidgets import QApplication, QMainWindow, QPushButton, QLabel, QVBoxLayout, QHBoxLayout, QWidget, \
    QFileDialog, QMessageBox, QTableWidget, QTableWidgetItem, QHeaderView, QComboBox, QGroupBox, QFormLayout
from PyQt5.QtGui import QImage, QPixmap, QFont
from PyQt5.QtCore import Qt, QTimer
from ultralytics import YOLO


class MunicipalRoadSystem(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("市政工程路面智能巡检与派单系统 v5.0")
        self.resize(1400, 850)

        self.class_names = {0: '网状裂缝', 1: '横向裂缝', 2: '纵向裂缝', 3: '坑洼'}
        self.defect_cooldowns = {}
        self.session_defects = []  # 【新增】记录本次任务查出的所有病害，用于写报告
        self.total_recorded = 0

        self.init_db()

        print("⏳ 正在加载 AI 引擎，请稍候...")
        try:
            # ⚠️ 务必替换为你自己的 best.pt 路径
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

    # ==================== 1. 数据库升级 (多表联动) ====================
    def init_db(self):
        self.conn = sqlite3.connect('municipal_defects.db')
        self.cursor = self.conn.cursor()

        # 表1：病害记录表 (增加路段字段)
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
                                road_section
                                TEXT,
                                defect_type
                                TEXT,
                                confidence
                                REAL,
                                severity
                                TEXT
                            )
                            ''')

        # 表2：路段负责人数据库
        self.cursor.execute('''
                            CREATE TABLE IF NOT EXISTS managers
                            (
                                id
                                INTEGER
                                PRIMARY
                                KEY
                                AUTOINCREMENT,
                                road_section
                                TEXT,
                                manager_name
                                TEXT,
                                phone
                                TEXT
                            )
                            ''')

        # 初始化一些测试用的负责人数据 (如果表是空的)
        self.cursor.execute("SELECT COUNT(*) FROM managers")
        if self.cursor.fetchone()[0] == 0:
            mock_data = [
                ("高新区学院路", "张建国 (高级工程师)", "138-0000-1111"),
                ("滨海大道南段", "李志强 (项目经理)", "139-0000-2222"),
                ("建设路立交桥", "王海波 (养护队长)", "137-0000-3333")
            ]
            self.cursor.executemany("INSERT INTO managers (road_section, manager_name, phone) VALUES (?, ?, ?)",
                                    mock_data)

        self.conn.commit()
        print("📁 市政数据库已就绪！")

    # ==================== 2. UI 界面布局 ====================
    def init_ui(self):
        main_widget = QWidget()
        self.setCentralWidget(main_widget)
        main_layout = QHBoxLayout(main_widget)

        # ====== 左侧区域：控制台与影像 ======
        left_layout = QVBoxLayout()

        # 【新增】业务设置面板
        setup_group = QGroupBox("📋 巡检任务初始化")
        setup_group.setStyleSheet(
            "QGroupBox { font-weight: bold; border: 1px solid gray; margin-top: 10px;} QGroupBox::title { subcontrol-origin: margin; left: 10px; padding: 0 3px;}")
        setup_layout = QHBoxLayout()

        setup_layout.addWidget(QLabel("📍 当前巡检路段："))
        self.road_combo = QComboBox()
        self.road_combo.setMinimumHeight(35)
        # 从数据库动态读取路段
        self.cursor.execute("SELECT road_section FROM managers")
        roads = [row[0] for row in self.cursor.fetchall()]
        self.road_combo.addItems(roads)
        setup_layout.addWidget(self.road_combo)
        setup_group.setLayout(setup_layout)
        left_layout.addWidget(setup_group)

        self.image_label = QLabel("请选择路段后，上传影像开始巡检")
        self.image_label.setAlignment(Qt.AlignCenter)
        self.image_label.setStyleSheet(
            "background-color: #1e1e1e; color: #4CAF50; font-size: 24px; font-weight: bold; border: 3px solid #333;")
        self.image_label.setMinimumSize(850, 600)
        left_layout.addWidget(self.image_label)

        btn_layout = QHBoxLayout()
        self.btn_img = QPushButton("🖼️ 抓拍静态照片")
        self.btn_img.clicked.connect(self.upload_image)
        self.btn_video = QPushButton("🎥 启动视频巡检")
        self.btn_video.clicked.connect(self.upload_video)
        self.btn_stop = QPushButton("⏹️ 结束本次任务并生成报告")
        self.btn_stop.clicked.connect(self.stop_and_report)  # 【修改】绑上了生成报告的方法
        self.btn_stop.setEnabled(False)

        for btn in [self.btn_img, self.btn_video, self.btn_stop]:
            btn.setMinimumHeight(45)
            btn.setFont(QFont("微软雅黑", 12, QFont.Bold))
            btn_layout.addWidget(btn)

        left_layout.addLayout(btn_layout)
        main_layout.addLayout(left_layout, stretch=7)

        # ====== 右侧区域：日志大屏 ======
        right_layout = QVBoxLayout()
        title_label = QLabel("📊 高危病害拦截日志")
        title_label.setFont(QFont("微软雅黑", 16, QFont.Bold))
        title_label.setAlignment(Qt.AlignCenter)
        right_layout.addWidget(title_label)

        self.stats_label = QLabel("本次任务发现：0 处异常")
        self.stats_label.setFont(QFont("微软雅黑", 14))
        self.stats_label.setStyleSheet("color: #FF5722; font-weight: bold;")
        right_layout.addWidget(self.stats_label)

        self.table = QTableWidget(0, 3)
        self.table.setHorizontalHeaderLabels(['抓拍时间', '病害类型', '危险评级'])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        right_layout.addWidget(self.table)

        main_layout.addLayout(right_layout, stretch=3)

    # ==================== 3. 核心业务与底层绘制 ====================
    def upload_image(self):
        self.road_combo.setEnabled(False)  # 巡检开始，锁定路段
        file_name, _ = QFileDialog.getOpenFileName(self, "选择路面照片", "", "Image Files (*.png *.jpg *.jpeg)")
        if file_name:
            frame = cv2.imread(file_name)
            self.run_yolo_and_update_ui(frame)
            self.stop_and_report()  # 单张图测完直接出报告

    def upload_video(self):
        file_name, _ = QFileDialog.getOpenFileName(self, "选择行车视频", "", "Video Files (*.mp4 *.avi)")
        if file_name:
            self.session_defects.clear()  # 清空上一趟任务的数据
            self.road_combo.setEnabled(False)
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
                self.stop_and_report()  # 视频播完，自动出报告

    # 【新增】纯手工底层渲染：完美解决中文标框！
    def draw_chinese_boxes(self, img_array, boxes):
        # 将 OpenCV 的 BGR 转成 PIL 支持的 RGB
        img_pil = Image.fromarray(cv2.cvtColor(img_array, cv2.COLOR_BGR2RGB))
        draw = ImageDraw.Draw(img_pil)

        # ⚠️ 这里调用了 Windows 自带的微软雅黑字体，绝大多数电脑都有
        try:
            font = ImageFont.truetype("msyh.ttc", 20)
        except:
            font = ImageFont.load_default()  # 如果实在找不到，用默认备用

        for box in boxes:
            x1, y1, x2, y2 = box.xyxy[0].tolist()
            cls_id = int(box.cls[0])
            conf = float(box.conf[0])
            name = self.class_names.get(cls_id, "未知")

            # 画矩形框 (绿色，线宽 3)
            draw.rectangle([x1, y1, x2, y2], outline=(0, 255, 0), width=3)

            # 画中文标签底色背景和文字
            label = f"{name} {conf:.2f}"
            draw.rectangle([x1, y1 - 25, x1 + 150, y1], fill=(0, 255, 0))  # 文字背景
            draw.text((x1 + 5, y1 - 25), label, font=font, fill=(0, 0, 0))  # 黑色中文文字

        # 转回 OpenCV 格式返回
        return cv2.cvtColor(np.array(img_pil), cv2.COLOR_RGB2BGR)

    def run_yolo_and_update_ui(self, frame):
        img_area = frame.shape[0] * frame.shape[1]
        current_road = self.road_combo.currentText()

        # 用 YOLO 推理，但不让它自己画图
        results = self.model.predict(source=frame, conf=0.30, imgsz=800, verbose=False)
        boxes = results[0].boxes

        # 调用我们自己写的 PIL 中文画图功能！
        annotated_frame = self.draw_chinese_boxes(frame, boxes)
        self.display_image_from_array(annotated_frame)

        current_time_sec = time.time()

        for box in boxes:
            cls_id = int(box.cls[0])
            conf = float(box.conf[0])
            name = self.class_names.get(cls_id, "未知")

            x1, y1, x2, y2 = box.xyxy[0]
            area_ratio = ((x2 - x1) * (y2 - y1)) / img_area
            severity = "🔴 严重" if area_ratio > 0.05 else ("🟡 中等" if area_ratio > 0.01 else "🟢 轻微")

            if severity in ["🔴 严重", "🟡 中等"]:
                last_record_time = self.defect_cooldowns.get(name, 0)
                if current_time_sec - last_record_time > 2.0:
                    self.defect_cooldowns[name] = current_time_sec

                    now_time = datetime.datetime.now()
                    time_ui = now_time.strftime("%H:%M:%S")
                    time_db = now_time.strftime("%Y-%m-%d %H:%M:%S")

                    # 写库
                    self.cursor.execute(
                        "INSERT INTO defect_records (detect_time, road_section, defect_type, confidence, severity) VALUES (?,?,?,?,?)",
                        (time_db, current_road, name, round(conf, 2), severity))
                    self.conn.commit()

                    # 记录到本次会话，准备写报告
                    self.session_defects.append({"type": name, "sev": severity})

                    # 更新大屏
                    self.total_recorded += 1
                    self.stats_label.setText(f"本次任务发现：{self.total_recorded} 处异常")

                    self.table.insertRow(0)
                    self.table.setItem(0, 0, QTableWidgetItem(time_ui))
                    self.table.setItem(0, 1, QTableWidgetItem(name))
                    self.table.setItem(0, 2, QTableWidgetItem(severity))

    # ==================== 4. 生成业务派单报告 ====================
    def stop_and_report(self):
        self.timer.stop()
        if self.video_capture:
            self.video_capture.release()
            self.video_capture = None

        self.btn_stop.setEnabled(False)
        self.btn_img.setEnabled(True)
        self.btn_video.setEnabled(True)
        self.road_combo.setEnabled(True)

        if not self.session_defects:
            QMessageBox.information(self, "任务结束", "本次巡检未发现严重病害，道路状况良好！")
            return

        # 1. 查出当前路段的负责人
        current_road = self.road_combo.currentText()
        self.cursor.execute("SELECT manager_name, phone FROM managers WHERE road_section=?", (current_road,))
        manager_info = self.cursor.fetchone()
        m_name = manager_info[0] if manager_info else "未分配"
        m_phone = manager_info[1] if manager_info else "暂无"

        # 2. 统计病害
        severe_count = sum(1 for d in self.session_defects if d["sev"] == "🔴 严重")
        total_count = len(self.session_defects)

        need_dispatch = "【紧急派单】" if severe_count > 0 else "【列入常规养护计划】"

        # 3. 生成报告文本
        report_text = f"""
=======================================
     市政工程路面智能巡检派单报告
=======================================
巡检时间：{datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")}
巡检路段：{current_road}

---------------------------------------
【负责人信息】
责任人：{m_name}
联系电话：{m_phone}
---------------------------------------
【巡检结果总结】
本次巡检共拦截需处理病害：{total_count} 处。
其中严重病害：{severe_count} 处。

【系统处理建议】
状态：{need_dispatch}
请负责人查收详情并安排施工队进行现场复核与修补。
=======================================
"""
        # 保存为文本文件
        file_name = f"巡检报告_{current_road}_{datetime.datetime.now().strftime('%m%d_%H%M')}.txt"
        with open(file_name, "w", encoding="utf-8") as f:
            f.write(report_text)

        QMessageBox.information(self, "巡检结束", f"发现 {total_count} 处异常！\n已自动生成派单报告：\n{file_name}")

    def display_image_from_array(self, img_array):
        img_rgb = cv2.cvtColor(img_array, cv2.COLOR_BGR2RGB)
        h, w, ch = img_rgb.shape
        q_img = QImage(img_rgb.data, w, h, ch * w, QImage.Format_RGB888)
        self.image_label.setPixmap(
            QPixmap.fromImage(q_img).scaled(self.image_label.width(), self.image_label.height(), Qt.KeepAspectRatio,
                                            Qt.SmoothTransformation))

    def closeEvent(self, event):
        if hasattr(self, 'conn'):
            self.conn.close()
        event.accept()


if __name__ == '__main__':
    app = QApplication(sys.argv)
    window = MunicipalRoadSystem()
    window.show()
    sys.exit(app.exec_())