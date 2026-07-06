import os
import json
import time
import upload
import file_NDVI
import multiprocessing
import fast_output_json1
import fast_output_json2
import second_analysis_main
import socket
import threading
import hashlib
from datetime import datetime
from starlette.responses import JSONResponse, HTMLResponse
from fastapi import FastAPI, UploadFile, File, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
import logging
import uvicorn

# 配置详细日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("udp_server_debug.log"),
        logging.StreamHandler()
    ]
)

app = FastAPI()
logger = logging.getLogger("uvicorn")

# 添加CORS中间件
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 全局参数配置
SERVER_IP = '192.168.199.229'  # 服务器绑定IP
HTTP_PORT = 5000               # HTTP服务端口
UDP_PORT = 57061               # 根据抓包使用的端口
UDP_CLIENT_PORT = 8000         # 遥控器端口

# 在全局范围内初始化队列
task_queue = multiprocessing.Queue()
result_queue = multiprocessing.Queue()
second_json_generation_queue = multiprocessing.Queue()

# 路径配置（相对于脚本所在目录）
base_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'images')
os.makedirs(base_path, exist_ok=True)

# 云服务配置
login_url = "http://8.148.10.90:8082/efapi/reseeding/user/login"
first_upload_url = "http://8.148.10.90:8082/efapi/reseeding/uav/uploadMediaResult"
second_upload_url = "http://8.148.10.90:8082/efapi/reseeding/uav/uploadFile"
usr_id = "tester"
password = "f5d1278e8109edd94e1e4197e04873b9"

# 原点位置
initial_latitude = 23.165686884
initial_longitude = 113.349418983

##############################################################################
# UDP 服务器实现
##############################################################################

class UAVUDPImageServer:
    """专门处理无人机图像传输的UDP服务器"""
    
    def __init__(self, host, port):
        self.host = host
        self.port = port
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.sock.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 1048576)  # 1MB缓冲区
        self.running = False
        self.image_cache = {}
        self.active_clients = {}

    def start(self):
        """启动UDP服务器"""
        try:
            self.sock.bind((self.host, self.port))
            logging.info(f"UDP服务器启动在 {self.host}:{self.port}")
            self.running = True
            threading.Thread(target=self.run, daemon=True).start()
        except Exception as e:
            logging.error(f"UDP服务器启动失败: {str(e)}")

    def run(self):
        """主接收循环"""
        while self.running:
            try:
                data, addr = self.sock.recvfrom(65535)  # 最大数据包大小
                client_ip, client_port = addr
                
                # 只处理来自无人机遥控器的流量
                if client_port != UDP_CLIENT_PORT:
                    continue
                
                # 创建或获取客户端会话
                if client_ip not in self.active_clients:
                    self.active_clients[client_ip] = {
                        'last_active': time.time(),
                        'sequence': 0,
                        'expected_packets': 0,
                        'packet_counter': 0,
                        'buffer': bytearray()
                    }
                    
                client_session = self.active_clients[client_ip]
                client_session['last_active'] = time.time()
                
                # 处理数据包
                self.process_packet(client_ip, data)
                
            except Exception as e:
                logging.error(f"UDP接收错误: {str(e)}", exc_info=True)

    def process_packet(self, client_ip, data):
        """处理接收到的数据包"""
        session = self.active_clients[client_ip]
        
        # 简单协议: 第1字节 = 包类型, 第2-3字节 = 当前包号, 第4-5字节 = 总包数
        if len(data) < 6:
            logging.warning(f"来自 {client_ip} 的无效数据包 (长度不足)")
            return
            
        packet_type = data[0]
        packet_number = int.from_bytes(data[1:3], 'big')
        total_packets = int.from_bytes(data[3:5], 'big')
        payload = data[5:]
        
        # 初始化图像包
        if packet_type == 0x01:  # 开始包
            session['sequence'] = packet_number
            session['expected_packets'] = total_packets
            session['packet_counter'] = 1
            session['buffer'] = bytearray()
            logging.info(f"开始新图像 {packet_number}/{total_packets} 来自 {client_ip}")
            return
            
        # 数据包 (确保顺序正确)
        if packet_type == 0x02:
            if packet_number != session['packet_counter']:
                logging.warning(f"来自 {client_ip} 的乱序包: 预期 {session['packet_counter']} 收到 {packet_number}")
                # 这里可以添加重传请求逻辑
                return
                
            session['buffer'].extend(payload)
            session['packet_counter'] += 1
            
            # 完整图像接收完成
            if session['packet_counter'] > session['expected_packets']:
                logging.info(f"完整图像接收自 {client_ip} ({len(session['buffer'])}字节)")
                self.save_and_process_image(client_ip, session['buffer'])
                session['buffer'] = bytearray()

    def save_and_process_image(self, client_ip, image_data):
        """保存和处理接收到的图像"""
        try:
            # 生成唯一文件名
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            file_hash = hashlib.md5(image_data).hexdigest()[:8]
            prefix = f"{timestamp}_{file_hash}"
            
            # 确定文件类型 (这里根据数据内容简单判断)
            file_type = "R.TIF"  # 默认可见光
            if b'Exif' in image_data[:100]:
                file_type = "JPEG"
            
            # 保存文件到适当目录
            pic_path, Sn = find_latest_subfolder_for_ip(base_path, client_ip)
            filename = f"{prefix}_{file_type}"
            file_path = os.path.join(pic_path, filename)
            
            with open(file_path, "wb") as f:
                f.write(image_data)
            
            logging.info(f"保存图片: {file_path}")
            
            # 触发处理流程
            if file_type == "R.TIF":  # 可见光图片
                # 检查是否有配对的NIR图片
                nir_filename = f"{prefix}_NIR.TIF"
                nir_path = os.path.join(pic_path, nir_filename)
                
                if os.path.exists(nir_path):
                    task_queue.put((nir_path, file_path, pic_path, Sn))
                else:
                    logging.info(f"等待配对NIR图片: {nir_filename}")
                    # 可以添加等待机制或缓存
                    
        except Exception as e:
            logging.error(f"图片保存错误: {str(e)}", exc_info=True)

# 创建UDP服务器实例
udp_image_server = UAVUDPImageServer(SERVER_IP, UDP_PORT)

##############################################################################
# 核心功能函数
##############################################################################

def find_latest_subfolder_for_ip(base_path, client_ip):
    """查找或创建客户端最新的架次文件夹"""
    logging.info(f"查找客户端 {client_ip} 的最新架次文件夹")
    latest_folder = None
    latest_timestamp = 0

    for folder_name in os.listdir(base_path):
        folder_path = os.path.join(base_path, folder_name)
        if os.path.isdir(folder_path) and client_ip in folder_name:
            timestamp_path = os.path.join(folder_path, 'timestamp.json')
            if os.path.exists(timestamp_path):
                try:
                    with open(timestamp_path, 'r') as f:
                        data = json.load(f)
                        timestamp = data['folder_created_timestamp']
                        Sn = data['SN']
                        if timestamp > latest_timestamp:
                            latest_folder = folder_path
                            latest_timestamp = timestamp
                except (FileNotFoundError, json.JSONDecodeError) as e:
                    logging.error(f"处理时间戳文件错误: {e}")

    if latest_folder is None:
        logging.info(f"未找到现有文件夹，为 {client_ip} 创建新文件夹")
        Sn = "1581F5FKD237300DGQGL"
        latest_folder = os.path.join(base_path, f"{client_ip}_{int(time.time())}")
        os.makedirs(latest_folder, exist_ok=True)
        
        # 创建文件夹结构
        first_path = os.path.join(latest_folder, "first_json")
        second_path = os.path.join(latest_folder, "second_json")
        os.makedirs(first_path, exist_ok=True)
        os.makedirs(second_path, exist_ok=True)
        
        # 创建时间戳文件
        timestamp = int(time.time())
        timestamp_data = {'folder_created_timestamp': timestamp, "SN": Sn}
        timestamp_file_path = os.path.join(latest_folder, 'timestamp.json')
        with open(timestamp_file_path, 'w') as f:
            json.dump(timestamp_data, f)
            
    return latest_folder, Sn

def server_network_status():
    """获取服务器网络状态"""
    return {
        "server_ip": SERVER_IP,
        "udp_port": UDP_PORT,
        "http_port": HTTP_PORT,
        "protocols": ["UDP/57061", "TCP/5000"],
        "drone_ip": "183.60.159.170",
        "drone_port": 8000,
        "timestamp": time.time(),
        "firewall_status": "verify using: Test-NetConnection -ComputerName 192.168.199.229 -Port 5000"
    }

##############################################################################
# API端点
##############################################################################

@app.get('/')
async def root():
    """健康检查端点"""
    status = {
        "status": "online",
        "server_ip": SERVER_IP,
        "ports": {
            "udp": f"udp://{SERVER_IP}:{UDP_PORT} (drone data)",
            "http": f"http://{SERVER_IP}:{HTTP_PORT}/"
        },
        "services": [
            "GET /diagnostics - Network diagnostics",
            "POST /upload - HTTP image upload",
            "GET /udp-status - UDP server status"
        ]
    }
    return status

@app.get('/diagnostics')
async def network_diagnostics():
    """网络诊断端点"""
    return server_network_status()

@app.get('/udp-status')
async def udp_server_status():
    """UDP服务器状态"""
    status = {
        "active_clients": len(udp_image_server.active_clients),
        "last_activity": time.time(),
        "packets_received": "real-time monitoring only",
        "image_queue": task_queue.qsize(),
        "recommendation": "Ensure drone is sending to UDP 57061"
    }
    return status

@app.post('/upload')
async def http_upload_file(request: Request, file: UploadFile = File(...)):
    """HTTP上传端点"""
    client_ip = request.client.host
    logger.info(f"HTTP上传来自 {client_ip}: {file.filename}")
    
    try:
        pic_path, Sn = find_latest_subfolder_for_ip(base_path, client_ip)
        file_path = os.path.join(pic_path, file.filename)
        
        with open(file_path, "wb") as f:
            content = await file.read()
            f.write(content)
            
        logger.info(f"保存HTTP上传: {file_path} ({len(content)}字节)")
        
        # 触发处理流程
        if '_R.TIF' in file.filename:
            # 查找配对文件
            nir_file = file.filename.replace('_R.TIF', '_NIR.TIF')
            nir_path = os.path.join(pic_path, nir_file)
            
            if os.path.exists(nir_path):
                task_queue.put((nir_path, file_path, pic_path, Sn))
                return {"status": "processing_started"}
            return {"status": "nir_file_not_found"}
            
        elif '_NIR.TIF' in file.filename:
            # 查找配对文件
            r_file = file.filename.replace('_NIR.TIF', '_R.TIF')
            r_path = os.path.join(pic_path, r_file)
            
            if os.path.exists(r_path):
                task_queue.put((file_path, r_path, pic_path, Sn))
                return {"status": "processing_started"}
            return {"status": "r_file_not_found"}
            
        return {"status": "file_saved"}
        
    except Exception as e:
        logger.error(f"HTTP上传错误: {str(e)}", exc_info=True)
        return {"status": "error", "detail": str(e)}

##############################################################################
# 处理进程函数
##############################################################################

def first_image_processor():
    """处理图片合成和空斑识别"""
    logger.info("图片处理进程启动")
    while True:
        try:
            nir_path, r_path, pic_path, Sn = task_queue.get(timeout=120)
            logger.info(f"处理图像对: {os.path.basename(nir_path)} / {os.path.basename(r_path)}")
            
            # 处理逻辑保持不变
            f_file_path = file_NDVI.couple_NDVI(r_path, nir_path, pic_path)
            second_json_generation_queue.put((f_file_path, pic_path))
            image_file_path, json_file_path = fast_output_json1.single_output_json1(f_file_path, pic_path, Sn)
            result_queue.put((image_file_path, json_file_path))
            
            logger.info(f"处理完成: {os.path.basename(f_file_path)}")
        except Exception as e:
            logger.error(f"处理错误: {str(e)}", exc_info=True)

def first_upload_process():
    """上传识别结果到云平台"""
    logger.info("上传进程启动")
    headers = None
    
    while True:
        try:
            if not headers:
                headers = upload.get_token(login_url, usr_id, password)
                
            image_file_path, json_file_path = result_queue.get(timeout=300)
            logger.info(f"上传文件: {os.path.basename(json_file_path)}")
            success = upload.first_json_upload(first_upload_url, headers, image_file_path, json_file_path)
            
            if not success:
                headers = None  # 失败时重置token
        except Exception as e:
            logger.error(f"上传错误: {str(e)}", exc_info=True)
            headers = None

def second_image_processor():
    """二次分析处理"""
    logger.info("二次分析进程启动")
    while True:
        try:
            f_file_path, pic_path = second_json_generation_queue.get(timeout=300)
            logger.info(f"二次分析: {os.path.basename(f_file_path)}")
            
            # 二次处理逻辑保持不变
            json2_path = fast_output_json2.single_process_image(f_file_path, pic_path)
            
            # 加载EPSG配置
            epsg_file = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'config', 'ENU_O_epsg_id.json')
            if not os.path.exists(epsg_file):
                epsg_file = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'ENU_O_epsg_id.json')
            if os.path.exists(epsg_file):
                with open(epsg_file, 'r') as f:  
                    data = json.load(f)  
                    ENU_O_epsg_id = data.get("ENU_O_epsg_id", "")
            else:
                ENU_O_epsg_id = ""
                
            analysis_results = second_analysis_main.second_analysis_main(
                pic_path, 
                ENU_O_epsg_id,
                initial_longitude,
                initial_latitude
            )
        except Exception as e:
            logger.error(f"二次分析错误: {str(e)}", exc_info=True)

def setup_processors():
    """启动所有处理进程"""
    logger.info("启动处理进程...")
    
    processors = [
        multiprocessing.Process(target=first_image_processor, daemon=True),
        multiprocessing.Process(target=first_upload_process, daemon=True),
        multiprocessing.Process(target=second_image_processor, daemon=True)
    ]
    
    for p in processors:
        p.start()
        
    logger.info("所有处理进程已启动")
    return processors

##############################################################################
# 主程序入口
##############################################################################

if __name__ == '__main__':
    # 启动UDP服务器
    udp_image_server.start()
    
    # 启动处理进程
    processors = setup_processors()
    
    # 启动HTTP服务器
    logger.info(f"启动HTTP服务器: http://{SERVER_IP}:{HTTP_PORT}")
    logger.info(f"UDP图像服务: {SERVER_IP}:{UDP_PORT}")
    
    # 绑定并检查网络端口
    import socket
    http_sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    http_sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    
    try:
        http_sock.bind((SERVER_IP, HTTP_PORT))
        logger.info(f"HTTP端口 {HTTP_PORT} 绑定成功")
    except OSError as e:
        logger.critical(f"HTTP端口绑定失败: {str(e)}")
        http_sock.close()
        exit(1)
    finally:
        http_sock.close()
    
    # 启动FastAPI服务器
    config = uvicorn.Config(
        app,
        host=SERVER_IP,
        port=HTTP_PORT,
        timeout_keep_alive=300,
        log_level="debug",
        access_log=True,
        workers=1
    )
    
    server = uvicorn.Server(config)
    
    try:
        server.run()
    except KeyboardInterrupt:
        logger.info("服务器正常关闭")
    finally:
        logger.info("清理资源...")
        # 正常关闭UDP套接字
        udp_image_server.running = False
        udp_image_server.sock.close()
        logger.info("UDP服务器关闭")
        
        # 终止所有进程
        for p in processors:
            p.terminate()
        logger.info("所有处理进程终止")