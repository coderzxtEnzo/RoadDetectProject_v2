import os
import xml.etree.ElementTree as ET


def main():
    # --- 1. 配置路径 (请确保路径正确) ---
    # xml_folder: 原数据集里存放 .xml 文件的文件夹
    xml_folder = r'D:\你的路径\Attain_Dataset\annotations'
    # txt_folder: 转换后存放 YOLO .txt 文件的目标文件夹
    txt_folder = r'D:\你的路径\Attain_Dataset\labels'

    # 如果 labels 文件夹不存在，程序会自动帮你创建一个
    if not os.path.exists(txt_folder):
        os.makedirs(txt_folder)

    # --- 2. 核心设置：定义你的“黄金类别”及编号 ---
    # 字典的左边是原始数据集里标签的名字（请随便打开一个 xml 文件，严格核对里面的 <name> 标签拼写）
    # 字典的右边是你重新赋予的 YOLO 类别编号 (0, 1, 2...)
    # 💡 魔法在这里：凡是不在这个字典里的类别，脚本会无情地自动丢弃！
    classes_to_keep = {
        'Longitudinal Crack': 0,  # 类别 0：纵向裂缝 (请替换成真实 XML 里的英文名)
        'Transverse Crack': 1,  # 类别 1：横向裂缝
        'Pothole': 2  # 类别 2：坑洼
    }

    # --- 下面的转换逻辑你不需要改 ---
    def convert_to_yolo_bbox(size, box):
        """将 XML 的 [左上角, 右下角] 绝对坐标，转换为 YOLO 的 [中心点, 宽高] 比例坐标"""
        dw = 1. / size[0]
        dh = 1. / size[1]
        x_center = (box[0] + box[1]) / 2.0
        y_center = (box[2] + box[3]) / 2.0
        w = box[1] - box[0]
        h = box[3] - box[2]
        # 归一化
        return (x_center * dw, y_center * dh, w * dw, h * dh)

    print("🚀 开始清洗并转换数据集...")
    success_count = 0

    for xml_file in os.listdir(xml_folder):
        if not xml_file.endswith('.xml'):
            continue

        xml_path = os.path.join(xml_folder, xml_file)
        tree = ET.parse(xml_path)
        root = tree.getroot()

        # 获取图片的真实宽高
        size = root.find('size')
        w = int(size.find('width').text)
        h = int(size.find('height').text)

        txt_name = xml_file.replace('.xml', '.txt')
        txt_path = os.path.join(txt_folder, txt_name)

        with open(txt_path, 'w', encoding='utf-8') as out_file:
            for obj in root.iter('object'):
                cls_name = obj.find('name').text

                # 【过滤网】：如果这个病害不在我们的保留名单里，直接跳过！
                if cls_name not in classes_to_keep:
                    continue

                cls_id = classes_to_keep[cls_name]

                # 提取边界框坐标
                xmlbox = obj.find('bndbox')
                b = (float(xmlbox.find('xmin').text), float(xmlbox.find('xmax').text),
                     float(xmlbox.find('ymin').text), float(xmlbox.find('ymax').text))

                # 坐标转换
                yolo_bbox = convert_to_yolo_bbox((w, h), b)

                # 写入 txt 文件 (格式：类别编号 x中心 y中心 宽度 高度)
                out_file.write(f"{cls_id} {' '.join([str(a) for a in yolo_bbox])}\n")

        success_count += 1

    print(f"✅ 转换大功告成！共处理了 {success_count} 个文件。")
    print(f"现在你的 {txt_folder} 文件夹里，全是干干净净的精简版 YOLO 标签了！")


if __name__ == '__main__':
    main()