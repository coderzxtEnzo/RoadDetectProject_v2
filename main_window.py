import sys
import cv2
from PyQt5.QtWidgets import QApplication, QMainWindow, QPushButton, QLabel, QVBoxLayout, QHBoxLayout, QWidget, \
    QFileDialog, QMessageBox
from PyQt5.QtGui import QImage, QPixmap
from PyQt5.QtCore import Qt
from ultralytics import YOLO


class RoadDetectionSystem(QMainWindow):
    def __init__(self):
        super().__init__()
        # 1. 设置软件主窗口
        self.setWindowTitle("智能路面损坏检测系统 v1.0 (毕设专用版)")
        self.resize(1000, 700)

        # 2. 挂载你千辛万苦炼出来的 AI 大脑！
        print("⏳ 正在加载 YOLOv11 终极版模型，请稍候...")
        try:
            # 【核心修改区】把这里的路径换成你刚才 V3 跑出来的 best.pt 的绝对路径！
            self.model = YOLO(
                r'D:\Graduation Project\RoadDetectProject_v2\runs\detect\Road_Detection\roboflow_ultimate_v3\weights\best.pt')
            print("✅ 模型加载成功！")
        except Exception as e:
            QMessageBox.critical(self, "错误", f"模型加载失败，请检查路径！\n{e}")
            sys.exit()

        self.current_image_path = None  # 记录当前加载的图片路径

        # 3. 搭建 UI 界面
        self.init_ui()

    def init_ui(self):
        # 创建主控件和布局
        main_widget = QWidget()
        self.setCentralWidget(main_widget)
        main_layout = QVBoxLayout(main_widget)

        # 图像显示区域 (黑板)
        self.image_label = QLabel("请点击下方按钮上传路面照片")
        self.image_label.setAlignment(Qt.AlignCenter)
        self.image_label.setStyleSheet(
            "QLabel { background-color : #2e2e2e; color : white; font-size: 20px; border: 2px solid #555;}")
        main_layout.addWidget(self.image_label, stretch=1)

        # 按钮控制区域
        btn_layout = QHBoxLayout()

        self.btn_upload = QPushButton("📂 上传路面照片")
        self.btn_upload.setMinimumHeight(50)
        self.btn_upload.setStyleSheet("font-size: 16px; font-weight: bold;")
        self.btn_upload.clicked.connect(self.upload_image)

        self.btn_detect = QPushButton("🚀 一键智能检测")
        self.btn_detect.setMinimumHeight(50)
        self.btn_detect.setStyleSheet("font-size: 16px; font-weight: bold; background-color: #4CAF50; color: white;")
        self.btn_detect.clicked.connect(self.start_detection)

        btn_layout.addWidget(self.btn_upload)
        btn_layout.addWidget(self.btn_detect)

        main_layout.addLayout(btn_layout)

    def upload_image(self):
        # 打开文件选择对话框
        file_name, _ = QFileDialog.getOpenFileName(self, "选择路面照片", "", "Image Files (*.png *.jpg *.jpeg *.bmp)")
        if file_name:
            self.current_image_path = file_name
            self.display_image(file_name)

    def start_detection(self):
        if not self.current_image_path:
            QMessageBox.warning(self, "提示", "老板，请先上传一张照片呀！")
            return

        self.image_label.setText("🕵️‍♂️ 正在努力检测中...")
        QApplication.processEvents()  # 刷新界面状态

        # 呼叫 YOLO 进行预测！
        # conf=0.25 表示只显示置信度大于 25% 的框，过滤掉垃圾信息
        results = self.model.predict(source=self.current_image_path, conf=0.25, imgsz=800)

        # 提取画好框的图像数组 (BGR 格式)
        annotated_img = results[0].plot()

        # 把 OpenCV 的图像转换成 PyQt 能看懂的格式并显示
        self.display_image_from_array(annotated_img)

    def display_image(self, path):
        # 从本地路径读取并显示原图
        pixmap = QPixmap(path)
        # 按比例缩放图片以适应窗口
        scaled_pixmap = pixmap.scaled(self.image_label.width(), self.image_label.height(), Qt.KeepAspectRatio,
                                      Qt.SmoothTransformation)
        self.image_label.setPixmap(scaled_pixmap)

    def display_image_from_array(self, img_array):
        # 将 OpenCV 的 BGR 图像转换为 RGB
        img_rgb = cv2.cvtColor(img_array, cv2.COLOR_BGR2RGB)
        h, w, ch = img_rgb.shape
        bytes_per_line = ch * w
        # 转换为 QImage
        q_img = QImage(img_rgb.data, w, h, bytes_per_line, QImage.Format_RGB888)
        pixmap = QPixmap.fromImage(q_img)
        # 缩放并显示
        scaled_pixmap = pixmap.scaled(self.image_label.width(), self.image_label.height(), Qt.KeepAspectRatio,
                                      Qt.SmoothTransformation)
        self.image_label.setPixmap(scaled_pixmap)


if __name__ == '__main__':
    # 启动应用的固定咒语
    app = QApplication(sys.argv)
    window = RoadDetectionSystem()
    window.show()
    sys.exit(app.exec_())