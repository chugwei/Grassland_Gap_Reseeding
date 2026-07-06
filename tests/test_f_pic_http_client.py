import os
import requests
import time
import re

# 服务端URL
upload_url = "http://192.168.199.188:5000/upload"

# 文件夹路径
folder_path = r"F:\草地demo\http server缓存1\192.168.8.5"

# 打印文件夹中的所有文件名
all_files = os.listdir(folder_path)
print("所有文件:", all_files)

# 遍历文件夹，找到所有NIR波段图片
nir_files = [f for f in all_files if re.search(r'_NIR.*\.TIF$', f, re.IGNORECASE)]
print("NIR波段文件:", nir_files)

for nir_file in nir_files:
    start_time = time.time()
    # 提取文件名（不包含扩展名）
    base_name, _ = os.path.splitext(nir_file)
    # 构造R波段图片的文件名（替换_NIR为_R）
    r_file = base_name.replace('_NIR', '_R') + ".TIF"
    print("对应的R波段文件:", r_file)
    
    # 构造文件完整路径
    nir_path = os.path.join(folder_path, nir_file)
    r_path = os.path.join(folder_path, r_file)
      
    # 上传NIR波段图片
    with open(nir_path, "rb") as nir_image_file:
        files = {
            'file': (nir_file, nir_image_file, 'image/tiff')
        }
        response = requests.post(upload_url, files=files)
        # 打印响应结果
        print(f"文件 {nir_file} 上传结果: {response.status_code}")
        if response.status_code == 200:
            print("上传成功")
            # 如果需要，可以打印服务端的响应文本
            print(response.text)
        else:
            print(f"出现错误，错误信息：{response.text}")
    end_time = time.time()
    print(f"本次上传花费的时间: {end_time - start_time}s")

    # 上传R波段图片
    if os.path.exists(r_path):
        with open(r_path, "rb") as r_image_file:
            files = {
                'file': (r_file, r_image_file, 'image/tiff')
            }
            response = requests.post(upload_url, files=files)
            # 打印响应结果
            print(f"文件 {r_file} 上传结果: {response.status_code}")
            if response.status_code == 200:
                print("上传成功")
                # 如果需要，可以打印服务端的响应文本
                print(response.text)
            else:
                print(f"出现错误，错误信息：{response.text}")
    else:
        print(f"找不到与 {nir_file} 对应的R波段图片 {r_file}")
    end_time = time.time()
    print(f"本次上传花费的时间: {end_time - start_time}s")
