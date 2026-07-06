# test_local_images.py
import os
import json
import time
import fast_output_json1
import fast_output_json2
import second_analysis_main

# ================== 配置区 ==================
# 本地测试图片目录（必须包含 _F.JPG 文件，如 TEST_0001_F.JPG）
LOCAL_IMAGE_DIR = r"F:\Myprojects\草地demo\本地测试图片"

# 输出根目录（模拟架次文件夹）
OUTPUT_BASE_DIR = r"F:\Myprojects\草地demo\本地测试输出"
os.makedirs(OUTPUT_BASE_DIR, exist_ok=True)

# 模拟无人机 SN
SN = "TEST_SN_001"

# 原点经纬度（与主程序一致）
initial_latitude = 23.165686884
initial_longitude = 113.349418983

# 二次分析触发阈值（处理多少张图后触发）
BATCH_SIZE = 6

# 坐标系配置文件路径（自动定位到 config/ 目录）
_script_dir = os.path.dirname(os.path.abspath(__file__))
COORD_CONFIG_FILE = os.path.join(_script_dir, '..', 'config', 'ENU_O_epsg_id.json')
if not os.path.exists(COORD_CONFIG_FILE):
    COORD_CONFIG_FILE = os.path.join(_script_dir, 'ENU_O_epsg_id.json')
# ===========================================

def main():
    # 创建输出子目录
    pic_path = os.path.join(OUTPUT_BASE_DIR, "test_run")
    first_json_dir = os.path.join(pic_path, "first_json")
    second_json_dir = os.path.join(pic_path, "second_json")
    os.makedirs(first_json_dir, exist_ok=True)
    os.makedirs(second_json_dir, exist_ok=True)

    # 获取所有 _F.JPG 文件
    f_files = [f for f in os.listdir(LOCAL_IMAGE_DIR) if f.endswith('_F.JPG')]
    print(f"找到 {len(f_files)} 张 _F.JPG 测试图像")

    if not f_files:
        print("❌ 未找到 _F.JPG 文件！请先运行 generate_F_test_images.py 生成测试图。")
        return

    processed_count = 0

    for f_file in sorted(f_files):
        f_file_path = os.path.join(LOCAL_IMAGE_DIR, f_file)
        print(f"\n>>> 直接处理 _F.JPG: {f_file}")

        # ========== 一次分析：空斑识别（使用原有颜色阈值逻辑） ==========
        try:
            result = fast_output_json1.single_output_json1(f_file_path, pic_path, SN)
            if result is None:
                print("  × 一次分析返回 None")
                continue
            image_file_path, json_file_path = result
            print(f"  → 一次分析完成: 识别图={os.path.basename(image_file_path)}, JSON1={os.path.basename(json_file_path)}")
        except Exception as e:
            print(f"  × 一次分析失败: {e}")
            import traceback
            traceback.print_exc()
            continue

        # ========== 二次分析准备：生成 json2 ==========
        try:
            # 注意：fast_output_json2 可能也依赖 EXIF，如失败可暂时注释
            fast_output_json2.single_process_image(f_file_path, pic_path)
            print(f"  → JSON2 已生成")
        except Exception as e:
            print(f"  × JSON2 生成失败（可忽略）: {e}")

        processed_count += 1

        # ========== 触发二次分析 ==========
        if processed_count >= BATCH_SIZE:
            print(f"\n>>> 触发二次分析（已处理 {processed_count} 张图）")
            try:
                if not os.path.exists(COORD_CONFIG_FILE):
                    print(f"  × 坐标配置文件不存在: {COORD_CONFIG_FILE}")
                    # 创建一个默认配置（测试用）
                    with open(COORD_CONFIG_FILE, 'w', encoding='utf-8') as f:
                        json.dump({"ENU_O_epsg_id": "EPSG:32650"}, f, ensure_ascii=False, indent=2)
                    print("  → 已创建默认坐标配置文件")

                with open(COORD_CONFIG_FILE, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                ENU_O_epsg_id = data.get("ENU_O_epsg_id")
                if not ENU_O_epsg_id:
                    raise ValueError("坐标配置文件中缺少 'ENU_O_epsg_id'")

                second_analysis_main.second_analysis_main(pic_path, ENU_O_epsg_id, initial_longitude, initial_latitude)
                print("  → 二次分析完成")
            except Exception as e:
                print(f"  × 二次分析失败: {e}")
                import traceback
                traceback.print_exc()
            break  # 只测试一次批次，可注释掉以处理全部

    print(f"\n✅ 本地测试完成！共处理 {processed_count} 张 _F.JPG 图像")
    print(f"输出目录: {pic_path}")

if __name__ == '__main__':
    main()