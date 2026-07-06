import os
import requests
from concurrent.futures import ThreadPoolExecutor

def upload_file(url, file_path):
    try:
        with open(file_path, 'rb') as f:
            print(f"Uploading {os.path.basename(file_path)}...")
            r = requests.post(url, files={'file': f}, timeout=30)
            return r.json()
    except Exception as e:
        return {"error": str(e)}

# 测试参数
SERVER_URL = "http://192.168.199.229:5000/upload"
TEST_FILES = [
    r"E:/Desktop/主要方案_演示版本/DJI_20230215103951_0003_MS_NIR.TIF",
    r"E:/Desktop/主要方案_演示版本/DJI_20230215103951_0003_MS_R.TIF",
    r"E:/Desktop/主要方案_演示版本/DJI_20230215103951_0003_MS_RE.TIF"
]

# 并发测试
with ThreadPoolExecutor(max_workers=5) as executor:
    results = list(executor.map(
        lambda f: upload_file(SERVER_URL, f), 
        TEST_FILES
    ))

for file, result in zip(TEST_FILES, results):
    print(f"{os.path.basename(file)}: {result}")