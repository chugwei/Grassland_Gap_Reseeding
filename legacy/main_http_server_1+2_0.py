import os
import json
import time
import upload
import file_NDVI
import multiprocessing
import fast_output_json1
import fast_output_json2
import second_analysis_main
from starlette.responses import JSONResponse
from fastapi import FastAPI, UploadFile, File, HTTPException, Request
import logging

###################################################################################################################################################################################
# 参数声明部分
###################################################################################################################################################################################

# 配置详细日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("server_debug.log"),
        logging.StreamHandler()
    ]
)

app = FastAPI()

# 在全局范围内初始化队列
task_queue = multiprocessing.Queue()
result_queue = multiprocessing.Queue()
second_json_generation_queue = multiprocessing.Queue()

base_path = r'E:/草地demo/http server缓存5 可见光卡纸'

# 登录API的URL和端口  
login_url = "http://8.148.10.90:8082/efapi/reseeding/user/login"  

# 登录所需的用户ID和密码  
usr_id = "tester"  
password = "f5d1278e8109edd94e1e4197e04873b9"  
# password = "tester"  
  
# 上传图片和JSON的API URL和端口  
first_upload_url = "http://8.148.10.90:8082/efapi/reseeding/uav/uploadMediaResult"

# 上传二次分析结果的API URL和端口
second_upload_url = "http://8.148.10.90:8082/efapi/reseeding/uav/uploadFile"

# host ip
host = '192.168.199.229'

# host port 
port = 5000

# 原点的经度和纬度
initial_latitude = 23.165686884
initial_longitude = 113.349418983

# initial_latitude = 49.445357 
# initial_longitude = 120.156075

###################################################################################################################################################################################
# 函数声明部分
###################################################################################################################################################################################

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
        Sn = "Null"  
        latest_folder = os.path.join(base_path, client_ip)  
        os.makedirs(latest_folder, exist_ok=True)  
        
        # 创建文件夹结构
        first_path = os.path.join(latest_folder, "first_json")
        second_path = os.path.join(latest_folder, "second_json")
        os.makedirs(first_path, exist_ok=True)
        os.makedirs(second_path, exist_ok=True)
        
        # 创建时间戳文件
        timestamp = int(time.time())
        timestamp_data = {'folder_created_timestamp': timestamp, "SN": "Null"}  
        timestamp_file_path = os.path.join(latest_folder, 'timestamp.json')  
        with open(timestamp_file_path, 'w') as f:  
            json.dump(timestamp_data, f)
            
    return latest_folder, Sn

def first_image_processor(task_queue, result_queue, second_json_generation_queue):
    """处理图片合成和空斑识别"""
    logging.info("第2进程: 已启动")
    total_time = 0
    while True:
        try:
            nir_path, r_path, pic_path, Sn = task_queue.get(timeout=120)  # 120秒超时
            logging.info(f"第2进程: 接收到新任务 - NIR: {os.path.basename(nir_path)}, R: {os.path.basename(r_path)}")
            start_time = time.time()
            filename_NIR = os.path.basename(nir_path)
            prefix = filename_NIR.rsplit('_MS_NIR', 1)[0]
            logging.info(f"第2进程: 开始处理图片 {prefix}")

            # 合成_F图片
            f_file_path = file_NDVI.couple_NDVI(r_path, nir_path, pic_path)
            logging.info(f"第2进程: 成功合成NDVI图像: {os.path.basename(f_file_path)}")

            # 将合成后的NDVI指数图放入二次分析队列
            logging.info(f"第2进程: 将 {prefix}_F.JPG 放入第4进程队列")
            second_json_generation_queue.put((f_file_path, pic_path))

            # 识别并提取空斑中心点
            logging.info(f"第2进程: 开始识别空斑")
            image_file_path, json_file_path = fast_output_json1.single_output_json1(f_file_path, pic_path, Sn)
            logging.info(f"第2进程: 完成识别, 识别图: {os.path.basename(image_file_path)}, JSON: {os.path.basename(json_file_path)}")
            
            # 将结果放入队列
            logging.info(f"第2进程: 将结果放入第3进程队列")
            result_queue.put((image_file_path, json_file_path))

            end_time = time.time()
            duration = end_time - start_time
            total_time += duration
            logging.info(f"第2进程: 本次处理耗时: {duration:.2f}秒, 总耗时: {total_time:.2f}秒")
            
        except multiprocessing.queues.Empty:
            logging.warning("第2进程: 任务队列已空超过120秒，继续等待...")
        except Exception as e:
            logging.error(f"第2进程: 处理任务时出现异常：{str(e)}", exc_info=True)
            time.sleep(5)  # 防止错误循环

def first_upload_process(result_queue):
    """上传识别图和JSON文件到云平台"""
    logging.info("第3进程: 已启动")
    headers = None
    upload_attempts = 0
    
    while True:
        try:
            # 获取认证token
            if not headers:
                logging.info("第3进程: 尝试获取认证token")
                headers = upload.get_token(login_url, usr_id, password)
                if headers:
                    logging.info("第3进程: 成功获取认证token")
                    upload_attempts = 0  # 重置尝试次数
                else:
                    logging.error("第3进程: 获取token失败")
                    time.sleep(10)
                    continue
            
            # 从队列获取文件
            logging.info("第3进程: 等待接收文件...")
            image_file_path, json_file_path = result_queue.get(timeout=180)  # 3分钟超时
            
            # 尝试上传
            logging.info(f"第3进程: 准备上传文件 - 识别图: {os.path.basename(image_file_path)}, JSON: {os.path.basename(json_file_path)}")
            success = upload.first_json_upload(first_upload_url, headers, image_file_path, json_file_path)
            
            if success:
                logging.info("第3进程: 文件上传成功")
                upload_attempts = 0  # 重置尝试次数
            else:
                upload_attempts += 1
                logging.warning(f"第3进程: 上传失败，尝试次数: {upload_attempts}")
                
                # 连续失败5次后重新获取token
                if upload_attempts >= 5:
                    logging.info("第3进程: 连续上传失败5次，尝试重新获取token")
                    headers = upload.get_token(login_url, usr_id, password)
                    upload_attempts = 0
            
        except multiprocessing.queues.Empty:
            logging.warning("第3进程: 结果队列已空超过180秒，继续等待...")
        except Exception as e:
            logging.error(f"第3进程: 处理过程中出现异常: {str(e)}", exc_info=True)
            headers = None  # 触发重新获取token
            time.sleep(10)

def second_image_processor(second_json_generation_queue):
    """二次分析处理"""
    logging.info("第4进程: 已启动")
    json2_count = 0
    ndvi_images = []
    analysis_threshold = 3  # 设置为3张图片进行测试，实际应为30
    
    while True:
        try:
            # 获取NDVI图像
            image_file_path, pic_path = second_json_generation_queue.get(timeout=300)  # 5分钟超时
            logging.info(f"第4进程: 接收到新NDVI图像: {os.path.basename(image_file_path)}")
            
            # 生成JSON2
            logging.info(f"第4进程: 为 {os.path.basename(image_file_path)} 生成JSON2")
            json2_path = fast_output_json2.single_process_image(image_file_path, pic_path)
            
            if json2_path:
                logging.info(f"第4进程: 成功生成JSON2: {os.path.basename(json2_path)}")
                json2_count += 1
                ndvi_images.append(image_file_path)
            else:
                logging.error("第4进程: JSON2生成失败")
            
            # 达到阈值后进行二次分析
            if json2_count >= analysis_threshold:
                logging.info(f"第4进程: 达到阈值 ({analysis_threshold}张图片), 开始二次分析")
                
                # 加载EPSG配置
                epsg_file = r'E:\草地demo\http server缓存5 可见光卡纸\(原点、定位共用部分)ENU_O_epsg_id.json'
                if os.path.exists(epsg_file):
                    try:
                        with open(epsg_file, 'r') as f:  
                            data = json.load(f)  
                            ENU_O_epsg_id = data.get("ENU_O_epsg_id", "")
                    except Exception as e:
                        logging.error(f"第4进程: 读取EPSG文件失败: {str(e)}")
                        ENU_O_epsg_id = ""
                else:
                    logging.error("第4进程: EPSG配置文件不存在")
                    ENU_O_epsg_id = ""
                
                # 执行二次分析
                try:
                    analysis_results = second_analysis_main.second_analysis_main(
                        pic_path, 
                        ENU_O_epsg_id,
                        initial_longitude,
                        initial_latitude
                    )
                    logging.info(f"第4进程: 二次分析完成, 结果: {analysis_results}")
                except Exception as e:
                    logging.error(f"第4进程: 二次分析失败: {str(e)}", exc_info=True)
                
                # 重置计数
                json2_count = 0
                ndvi_images = []
            
            logging.info(f"第4进程: 已处理JSON2数量: {json2_count}")
                
        except multiprocessing.queues.Empty:
            logging.warning("第4进程: NDVI队列已空超过300秒，继续等待...")
        except Exception as e:
            logging.error(f"第4进程: 处理过程中出现异常: {str(e)}", exc_info=True)
            time.sleep(10)

def setup_processors():
    """启动所有子进程"""
    logging.info("启动处理进程...")
    
    processor2 = multiprocessing.Process(
        target=first_image_processor, 
        args=(task_queue, result_queue, second_json_generation_queue),
        daemon=True
    )
    
    processor3 = multiprocessing.Process(
        target=first_upload_process, 
        args=(result_queue,),
        daemon=True
    )
    
    processor4 = multiprocessing.Process(
        target=second_image_processor, 
        args=(second_json_generation_queue,),
        daemon=True
    )
    
    processor2.start()
    processor3.start()
    processor4.start()
    
    logging.info("所有处理进程已成功启动")
    return processor2, processor3, processor4

###################################################################################################################################################################################
# 主要路由
###################################################################################################################################################################################

@app.post('/upload')
async def upload_file(request: Request, file: UploadFile = File(...)):
    """接收无人机图片的主要端点"""
    logging.info(f"第1进程: 接收到来自 {request.client.host} 的文件: {file.filename}")
    start_time = time.time()
    
    try:
        # 获取客户端IP
        client_ip = request.client.host
        
        # 检查文件类型
        if '_F' in file.filename:
            logging.info(f"第1进程: 跳过_F波段文件: {file.filename}")
            return JSONResponse(content={'status': 'skipped', 'message': '_F file skipped'}, status_code=200)
        
        # 创建/获取文件夹
        pic_path, Sn = find_latest_subfolder_for_ip(base_path, client_ip)
        Sn = "1581F5FKD237300DGQGL"  # 测试用固定SN
        
        # 保存文件
        file_path = os.path.join(pic_path, file.filename)
        logging.info(f"第1进程: 保存文件到 {file_path}")
        
        with open(file_path, "wb") as f:
            content = await file.read()
            f.write(content)
            logging.info(f"第1进程: 已保存 {len(content)} 字节")
        
        # 确定文件类型和对应文件
        prefix = file.filename.rsplit('_', 1)[0]
        if '_NIR' in file.filename:
            corresponding_filename = f"{prefix}_R.TIF"
        else:
            corresponding_filename = f"{prefix}_NIR.TIF"
        
        # 检查对应文件是否存在
        corresponding_file_path = os.path.join(pic_path, corresponding_filename)
        
        if os.path.exists(corresponding_file_path):
            logging.info(f"第1进程: 找到匹配文件 {corresponding_filename}")
            
            # 确定文件对路径
            if '_NIR' in file.filename:
                nir_file_path = file_path
                r_file_path = corresponding_file_path
            else:
                nir_file_path = corresponding_file_path
                r_file_path = file_path
            
            # 放入处理队列
            task_queue.put((nir_file_path, r_file_path, pic_path, Sn))
            logging.info(f"第1进程: 已将任务放入队列: NIR={os.path.basename(nir_file_path)}, R={os.path.basename(r_file_path)}")
            
            end_time = time.time()
            duration = end_time - start_time
            logging.info(f"第1进程: 任务处理完成, 耗时: {duration:.2f}秒")
            
            return JSONResponse(
                content={
                    'status': 'success',
                    'message': 'Files ready for processing',
                    'sn': Sn,
                    'client_ip': client_ip
                },
                status_code=200
            )
        else:
            logging.info(f"第1进程: 未找到匹配文件 {corresponding_filename}, 等待中...")
            return JSONResponse(
                content={
                    'status': 'partial',
                    'message': 'Waiting for matching file',
                    'client_ip': client_ip
                },
                status_code=200
            )
            
    except Exception as e:
        logging.error(f"第1进程: 处理错误: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=500,
            detail=f"Processing error: {str(e)}"
        )

###################################################################################################################################################################################
# 主程序入口
###################################################################################################################################################################################

if __name__ == '__main__':
    # 启动所有处理进程
    setup_processors()
    
    # 启动FastAPI服务器
    logging.info(f"启动服务器: http://{host}:{port}")
    import uvicorn
    uvicorn.run(
        app, 
        host=host, 
        port=port,
        timeout_keep_alive=300  # 5分钟保持活动
    )