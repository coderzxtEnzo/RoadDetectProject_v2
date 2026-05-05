import os


def clean_labels(input_folder, output_folder):
    keep_and_remap = {
        '0': '0',  # Alligator
        '2': '1',  # Lateral-Crack
        '3': '2',  # Longitudinal-Crack
        '7': '3'  # pothole
    }

    if not os.path.exists(input_folder):
        print(f"⚠️ 跳过：找不到文件夹 {input_folder}")
        return

    if not os.path.exists(output_folder):
        os.makedirs(output_folder)

    count = 0
    for filename in os.listdir(input_folder):
        if not filename.endswith('.txt'):
            continue

        in_path = os.path.join(input_folder, filename)
        out_path = os.path.join(output_folder, filename)

        # 【核心修复】：为路径加上 Windows 长路径魔法前缀 "\\?\"
        # 这一步能彻底绕过 260 个字符的系统限制！
        long_in_path = "\\\\?\\" + os.path.abspath(in_path)
        long_out_path = "\\\\?\\" + os.path.abspath(out_path)

        # 注意：这里改为使用 long_in_path 和 long_out_path
        with open(long_in_path, 'r', encoding='utf-8') as f_in, \
                open(long_out_path, 'w', encoding='utf-8') as f_out:

            for line in f_in:
                parts = line.strip().split()
                if not parts:
                    continue

                old_id = parts[0]
                if old_id in keep_and_remap:
                    new_id = keep_and_remap[old_id]
                    f_out.write(f"{new_id} {' '.join(parts[1:])}\n")
        count += 1
    print(f"✅ 成功清洗 {count} 个文件 -> 存入 {output_folder}")


def main():
    # 你的真实根目录
    base_dir = r'D:\Graduation Project\dataset\Road Damage Dataset.v2i.yolov11'

    # 纠正后的路径：先进入 train/valid/test，再进入 labels
    old_train = os.path.join(base_dir, 'train', 'labels')
    old_val = os.path.join(base_dir, 'valid', 'labels')
    old_test = os.path.join(base_dir, 'test', 'labels')

    # 新路径
    new_train = os.path.join(base_dir, 'train', 'labels_clean')
    new_val = os.path.join(base_dir, 'valid', 'labels_clean')
    new_test = os.path.join(base_dir, 'test', 'labels_clean')

    print("🚀 开始清洗训练集 (Train)...")
    clean_labels(old_train, new_train)

    print("🚀 开始清洗验证集 (Valid)...")
    clean_labels(old_val, new_val)

    print("🚀 开始清洗测试集 (Test)...")
    clean_labels(old_test, new_test)

    print("🎉 大功告成！超长文件名危机解除！")


if __name__ == '__main__':
    main()