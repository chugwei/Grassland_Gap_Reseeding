"""
云平台真实验证脚本（增强版）
功能：解决登录失败问题并提供详细调试信息
"""

import requests
import logging
import json
from pathlib import Path

# 配置日志
logging.basicConfig(
    level=logging.DEBUG,  # 设置为DEBUG获取更详细信息
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('cloud_debug.log', encoding='utf-8'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger("CloudDebugger")

# 配置参数 - 替换为您的实际凭据
CLOUD_CONFIG = {
    "login_url": "http://8.148.10.90:8082/efapi/reseeding/user/login",
    "upload_url": "http://8.148.10.90:8082/efapi/reseeding/uav/uploadMediaResult",
    "usr_id": "tester",  # 替换为真实用户名
    "password": "f5d1278e8109edd94e1e4197e04873b9",  # 替换为真实密码
    "query_url": "http://8.148.10.90:8082/efapi/reseeding/uav/getMediaResults"
}

class CloudPlatformDebugger:
    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": "DroneSystemValidator/1.0",
            "Accept": "application/json"
        })
    
    def debug_login(self):
        """调试登录过程"""
        logger.info("=== 开始登录调试 ===")
        logger.debug(f"登录URL: {CLOUD_CONFIG['login_url']}")
        
        # 尝试不同内容类型
        for content_type in ["application/json", "application/x-www-form-urlencoded"]:
            logger.info(f"尝试内容类型: {content_type}")
            
            headers = {"Content-Type": content_type}
            data = {
                "usr_id": CLOUD_CONFIG["usr_id"],
                "password": CLOUD_CONFIG["password"]
            }
            
            try:
                # 尝试不同数据格式
                if content_type == "application/json":
                    response = self.session.post(
                        CLOUD_CONFIG["login_url"],
                        json=data,
                        headers=headers,
                        timeout=15
                    )
                else:
                    response = self.session.post(
                        CLOUD_CONFIG["login_url"],
                        data=data,
                        headers=headers,
                        timeout=15
                    )
                
                logger.debug(f"响应状态码: {response.status_code}")
                logger.debug(f"响应头: {response.headers}")
                logger.debug(f"响应内容: {response.text}")
                
                # 分析响应
                if response.status_code == 200:
                    try:
                        resp_data = response.json()
                        logger.info(f"API响应: {json.dumps(resp_data, indent=2)}")
                        
                        if resp_data.get("code") == 0 and resp_data.get("token"):
                            logger.info("✅ 登录成功")
                            return True, resp_data["token"]
                        elif resp_data.get("code") == -1:
                            logger.error("❌ 业务逻辑失败: 请联系管理员")
                        else:
                            logger.warning(f"⚠️ 未预期响应: code={resp_data.get('code')}")
                    except:
                        logger.warning("响应不是有效JSON")
                else:
                    logger.error(f"HTTP错误: {response.status_code}")
            
            except Exception as e:
                logger.error(f"请求异常: {str(e)}")
        
        return False, None
    
    def validate_upload(self, image_path, json_path, token=None):
        """验证文件上传"""
        if not token:
            return False, "无有效令牌"
        
        try:
            headers = {"Authorization": f"Bearer {token}"}
            files = {
                'image': (Path(image_path).name, open(image_path, 'rb'), 'image/jpeg'),
                'json': (Path(json_path).name, open(json_path, 'rb'), 'application/json')
            }
            
            logger.info(f"尝试上传到: {CLOUD_CONFIG['upload_url']}")
            response = self.session.post(
                CLOUD_CONFIG["upload_url"],
                files=files,
                headers=headers,
                timeout=30
            )
            
            logger.debug(f"上传响应: {response.status_code} {response.text}")
            return response.status_code == 200, response.text
            
        except Exception as e:
            return False, str(e)

def main():
    logger.info("=== 云平台API调试器 ===")
    debugger = CloudPlatformDebugger()
    
    # 调试登录过程
    login_ok, token = debugger.debug_login()
    
    if not login_ok:
        logger.critical("❌ 登录调试失败，请检查日志")
        return
    
    # 查找结果文件（示例路径）
    base_dir = Path(r"E:\草地demo\http server缓存5 可见光卡纸")
    latest_dir = max(
        [d for d in base_dir.glob('192.168.199.229_*') if d.is_dir()],
        key=lambda d: d.stat().st_ctime,
        default=None
    )
    
    if not latest_dir:
        logger.error("❌ 未找到结果目录")
        return
    
    first_json_dir = latest_dir / "first_json"
    result_files = list(first_json_dir.glob("*_F.jpg"))
    
    if not result_files:
        logger.error("❌ 未找到结果图片")
        return
    
    # 使用第一个结果文件
    image_file = result_files[0]
    json_file = first_json_dir / f"{image_file.stem}.json"
    
    if not json_file.exists():
        logger.error(f"❌ 未找到对应的JSON文件: {image_file}")
        return
    
    logger.info(f"使用结果文件: {image_file.name} 和 {json_file.name}")
    
    # 验证上传
    upload_ok, upload_msg = debugger.validate_upload(
        str(image_file), str(json_file), token
    )
    
    if upload_ok:
        logger.info("✅ 上传验证成功")
    else:
        logger.error(f"❌ 上传失败: {upload_msg}")

if __name__ == "__main__":
    main()