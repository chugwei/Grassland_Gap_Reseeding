# generate_F_test_images.py
import os
import numpy as np
from PIL import Image, ImageDraw
import cv2

def generate_F_test_images(output_dir, num_images=10, image_size=(1920, 1080)):
    """
    生成用于测试的 _F.JPG 图像（可见光图，带蓝色空斑）
    - 背景：绿色草地
    - 空斑：蓝色圆形（匹配 HSV 蓝色阈值）
    """
    os.makedirs(output_dir, exist_ok=True)
    print(f"📁 输出目录: {output_dir}")
    print(f"🖼️  生成 {num_images} 张 _F.JPG 测试图像...")

    for i in range(1, num_images + 1):
        # 创建绿色背景 (BGR: 绿色 = (0, 255, 0))
        img = np.full((*image_size[::-1], 3), (0, 255, 0), dtype=np.uint8)  # 注意：cv2 是 (H, W, C)

        # 在中心画一个蓝色圆形空斑 (BGR: 蓝色 = (255, 0, 0))
        center = (image_size[0] // 2, image_size[1] // 2)
        radius = max(30, min(image_size) // 8)
        cv2.circle(img, center, radius, (255, 0, 0), -1)  # BGR 蓝色

        # 可选：加一些噪声或纹理让草地更真实
        # noise = np.random.randint(-20, 20, img.shape, dtype=np.int16)
        # img = np.clip(img.astype(np.int16) + noise, 0, 255).astype(np.uint8)

        # 保存为 _F.JPG
        filename = f"TEST_{i:04d}_F.JPG"
        filepath = os.path.join(output_dir, filename)
        cv2.imencode('.JPG', img)[1].tofile(filepath)
        print(f"✅ {filename}")

    print(f"\n🎉 完成！共生成 {num_images} 张 _F.JPG 测试图。")
    print("💡 这些图可直接用于 fast_output_json1 测试（蓝色空斑匹配 HSV 阈值）")


if __name__ == "__main__":
    OUTPUT_DIR = r"F:\Myprojects\草地demo\本地测试图片"  # ← 你的测试图片目录
    generate_F_test_images(OUTPUT_DIR, num_images=11, image_size=(1920, 1080))