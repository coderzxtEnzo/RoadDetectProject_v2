from ultralytics import YOLO


def main():
    # 依然使用 yolo11s
    model = YOLO('yolo11s.pt')

    # 填写你的 yaml 文件路径
    data_path = r'D:\Graduation Project\dataset\Road Damage Dataset.v2i.yolov11\data.yaml'

    print("🔥 启动 V3 满血终极版训练 (已完美适配最新版 Ultralytics API)...")

    model.train(
        data=data_path,
        # ============ 1. 基础维度扩展 ============
        epochs=200,  # 训练 200 轮
        patience=50,  # 50 轮不涨分提前交卷
        imgsz=800,  # 【核心】放大图片，看清裂缝细纹
        batch=8,  # 适应 6GB 显存的极限批次
        device=0,
        workers=4,

        # ============ 2. 学术级核心优化 ============
        optimizer='AdamW',  # 启用更先进的 AdamW 优化器
        cos_lr=True,  # 开启余弦退火学习率，丝滑收敛
        lr0=0.001,  # 初始学习率微调
        # (已根据官方最新 API 移除过时的 fl_gamma 和 label_smoothing)

        # ============ 3. 高级数据增强特训 ============
        mosaic=1.0,  # 100% 开启马赛克拼图增强
        close_mosaic=15,  # 最后 15 轮关闭增强，进入冲刺提分阶段
        degrees=10.0,  # 允许图片轻微旋转 10 度
        mixup=0.1,  # 开启 10% 概率的图像混合

        # ============ 4. 项目配置 ============
        project='Road_Detection',
        name='roboflow_ultimate_v3',  # 生成在 V3 文件夹
        plots=True
    )


if __name__ == '__main__':
    import multiprocessing

    multiprocessing.freeze_support()
    main()