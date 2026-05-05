import os
import xml.etree.ElementTree as ET


def main():
    # 1. 填入你的两个 TXT 文件夹路径
    txt_folders = [
        r'D:\Graduation Project\dataset\Attain\Attain_SMP_OS_V1.0\Labels',  # 第一个 txt 文件夹
        r'D:\Graduation Project\dataset\Attain\Attain_SMP_WS_V1.0\Labels'  # 第二个 txt 文件夹
    ]

    # 2. 填入你的 XML 文件夹路径
    xml_folder = r'D:\Graduation Project\dataset\Attain\Attain_SMP_WS_V2.0\Labels'

    # --- 任务A：侦探 XML 里的真实名字 ---
    print("🔍 正在扫描 XML 文件夹，提取病害真实名称...")
    unique_names = set()
    if os.path.exists(xml_folder):
        for file in os.listdir(xml_folder):
            if file.endswith('.xml'):
                tree = ET.parse(os.path.join(xml_folder, file))
                root = tree.getroot()
                for obj in root.findall('object'):
                    name_element = obj.find('name')
                    if name_element is not None:
                        unique_names.add(name_element.text)
        print(f"✅ 破案了！XML里总共有 {len(unique_names)} 种病害，它们分别是：")
        for name in unique_names:
            print(f"  - {name}")
    else:
        print("❌ 找不到 XML 文件夹，请检查路径。")

    print("\n" + "-" * 40 + "\n")

    # --- 任务B：侦探所有 TXT 里的数字编号 ---
    print("🔍 正在扫描两个 TXT 文件夹，提取数字编号...")
    unique_ids = set()
    for folder in txt_folders:
        if os.path.exists(folder):
            for file in os.listdir(folder):
                if file.endswith('.txt'):
                    with open(os.path.join(folder, file), 'r', encoding='utf-8') as f:
                        for line in f:
                            parts = line.strip().split()
                            if parts:
                                unique_ids.add(int(parts[0]))
        else:
            print(f"❌ 找不到 TXT 文件夹: {folder}")

    # 排序并打印
    sorted_ids = sorted(list(unique_ids))
    print(f"✅ 破案了！所有的 TXT 里总共使用了 {len(sorted_ids)} 个数字编号，它们分别是：")
    print(f"  {sorted_ids}")


if __name__ == '__main__':
    main()