from ultralytics import YOLO

def main():
    # 1. 挂载基础模型（用 s 版本跑得快，适合做第一版验证）
    model = YOLO('yolo11s.pt')

    # 2. 填写刚才配好的 yaml 文件路径
    data_path = r'D:\Graduation Project\dataset\Road Damage Dataset.v2i.yolov11\data.yaml'

    # 3. 开始炼丹！
    model.train(
        data=data_path,
        epochs=100,            # 5000张图跑100轮足够看出效果了
        imgsz=640,             # 保持默认 640，速度最快
        batch=16,              # 16 的批次完美吃满 3070 的 8G 显存
        device=0,              # 调用你的独立显卡
        workers=4,             # 4个线程搬运数据
        project='Road_Detection',
        name='roboflow_clean_v1', # 起个新名字，方便和之前 RDD2022 的结果区分
        plots=True             # 自动画出损失曲线和 mAP 曲线图，直接留作论文配图！
    )

if __name__ == '__main__':
    import multiprocessing
    multiprocessing.freeze_support()
    main()