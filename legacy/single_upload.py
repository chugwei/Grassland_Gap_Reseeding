
"""
single_upload_with_login.py
先登录拿 token，再上传单张图片到 first_upload_url
"""

import requests
import mimetypes
import os

# -------------- 用户必填 --------------
FILE_PATH = r"E:\草地demo\http server缓存5 可见光卡纸\192.168.199.129\DJI_20250830154606_0027_F.JPG"  # 本地要上传的文件
LOGIN_URL = "http://8.148.10.90:8082/efapi/reseeding/user/login"
UP_URL    = "http://8.148.10.90:8082/efapi/reseeding/uav/uploadMediaResult"
USR_ID    = "tester"          # 与原代码保持一致
PASSWORD  = "f5d1278e8109edd94e1e4197e04873b9"
# -------------------------------------

def get_token():
    """照搬原 login 逻辑"""
    login_body = {"usrId": USR_ID, "password": PASSWORD}
    resp = requests.post(LOGIN_URL, json=login_body, timeout=10)
    resp.raise_for_status()
    data = resp.json()
    if data.get("code") != 0:
        raise RuntimeError("登录失败: " + data.get("message", "unknown"))
    return {"Authorization": "Bearer " + data["data"]}

def upload_one(file_path: str, headers: dict):
    mime, _ = mimetypes.guess_type(file_path)
    with open(file_path, "rb") as f:
        files = {"file": (os.path.basename(file_path), f, mime or "image/jpeg")}
        resp = requests.post(UP_URL, files=files, headers=headers, timeout=30)
    print("Status:", resp.status_code)
    print("Response:", resp.text[:300])

def main():
    print("Step1 登录...")
    hdr = get_token()
    print("Step2 上传...")
    upload_one(FILE_PATH, hdr)
    print("Done!")

if __name__ == "__main__":
    main()