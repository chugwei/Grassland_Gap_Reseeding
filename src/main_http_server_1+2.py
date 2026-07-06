"""
功能：启用四个进程，同时完成接收图片、合成NDVI指数图并识别其中的空斑信息、上传空斑识别图和空斑信息（云平台第二页）、生成并上传空斑类型和位置（云平台第三页）
"""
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



###################################################################################################################################################################################
# 参数声明部分
###################################################################################################################################################################################

app = FastAPI()

# 在全局范围内初始化队列
task_queue = multiprocessing.Queue()
result_queue = multiprocessing.Queue()
second_json_generation_queue = multiprocessing.Queue()

base_path = r'E:\主要方案_演示版本\images'
# base_path = r'F:\草地demo\http server缓存5 可见光卡纸'

# 确保路径存在
if not os.path.exists(base_path):
    print(f"错误：路径 {base_path} 不存在！")
    os.makedirs(base_path, exist_ok=True)
    print(f"已创建路径: {base_path}")

# 验证写入权限
test_file = os.path.join(base_path, "test_write.txt")
try:
    with open(test_file, "w") as f:
        f.write("测试写入权限")
    os.remove(test_file)
    print("路径写入权限验证通过")
except Exception as e:
    print(f"路径写入权限错误: {str(e)}")
    # 尝试修复权限
    import stat
    os.chmod(base_path, stat.S_IRWXU | stat.S_IRWXG | stat.S_IRWXO)
    print("已尝试修复权限，请重新运行")

# 登录API的URL和端口  
# login_url = "http://3w5y776698.zicp.vip/efapi/reseeding/user/login"  
login_url = "http://8.148.10.90:8082/efapi/reseeding/user/login"  

# 登录所需的用户ID和密码  
usr_id = "tester"  
password = "f5d1278e8109edd94e1e4197e04873b9"  
  
# 上传图片和JSON的API URL和端口  
# first_upload_url = "http://3w5y776698.zicp.vip/efapi/reseeding/uav/uploadMediaResult"  
first_upload_url = "http://8.148.10.90:8082/efapi/reseeding/uav/uploadMediaResult"
# first_upload_url = "https://xh.yixiangchenpi.com/API/AD/LogRequestBody"

# 上传二次分析结果的API URL和端口
# second_upload_url = "http://3w5y776698.zicp.vip/efapi/reseeding/uav/uploadFile"
second_upload_url = "http://8.148.10.90:8082/efapi/reseeding/uav/uploadFile"

# host ip
host = '192.168.199.228'
# host = '172.20.10.14'

# host port 
port = 5000

# 原点的经度和纬度：在遥控器rtk自定义配置中查看
# initial_latitude = 30.449739426 
# initial_longitude = 114.504225290

# 演示专用原点
# initial_latitude = 49.445357 
# initial_longitude = 120.156075

initial_latitude = 23.165686884
initial_longitude = 113.349418983



###################################################################################################################################################################################
# 函数声明部分
###################################################################################################################################################################################

#*********************************************************************************************************************************************************************************#
# 函数功能: 寻找某台无人机最新的架次文件夹
# 函数输入：任务基目录、客户端ip
# 函数输出：架次文件夹路径，无人机的SN码
#*********************************************************************************************************************************************************************************#
def find_latest_subfolder_for_ip(base_path, client_ip):  
    latest_folder = None  
    latest_timestamp = 0  
  
    for folder_name in os.listdir(base_path):  
        folder_path = os.path.join(base_path, folder_name)  
        # 检查子文件夹是否是一个目录且名字中包含客户端IP  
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
                except (FileNotFoundError, json.JSONDecodeError):  
                    # 处理文件不存在或JSON解析错误的情况  
                    pass 

    # 如果没有找到匹配的子文件夹，则创建一个新的子文件夹  
    if latest_folder is None:
        Sn = "Null"  
        latest_folder = os.path.join(base_path, client_ip)  
        os.makedirs(latest_folder, exist_ok=True)  
        # 创建timestamp.json文件并写入时间戳  
        timestamp = int(time.time())  # 获取当前时间戳  
        timestamp_data = {'folder_created_timestamp': timestamp, "SN": "Null"}  
        timestamp_file_path = os.path.join(latest_folder, 'timestamp.json')  
        with open(timestamp_file_path, 'w') as f:  
            json.dump(timestamp_data, f)
        # 创建first_json目录存放识别图和json1文件
        # 创建second_json目录存放补播路径点list文件
        first_path = os.path.join(latest_folder, "first_json")
        second_path = os.path.join(latest_folder, "second_json")
        os.makedirs(first_path)
        os.makedirs(second_path)

    return latest_folder, Sn


#*********************************************************************************************************************************************************************************#
# 函数功能： 启用第2个进程，合成NIR波段和R波段图片为NDVI指数图，并从NDVI指数图中识别空斑得到识别图和json1文件
# 函数输入： 由主进程队列得到的NIR波段和R波段图片路径，NDVI指数图保存路径，无人Sn码
# 函数输出： 识别图和Json1文件路径的队列
#*********************************************************************************************************************************************************************************#
def first_image_processor(task_queue, result_queue, second_json_generation_queue):

    print("第2进程: 已启动,等待接收nir和r波段图片地址")
    total_time = 0
    while True:
        nir_path, r_path, pic_path, Sn = task_queue.get()
        start_time = time.time()
        filename_NIR = os.path.basename(nir_path)
        prefix = filename_NIR.rsplit('_MS_NIR', 1)[0]
        print(f"第2进程: 开始处理图片 {prefix}_F.JPG")

        try:
        # 合成_F图片
            f_file_path = file_NDVI.couple_NDVI(r_path, nir_path, pic_path)

            # 将合成后的NDVI指数图放入二次分析队列
            print(f"第2进程: 图片{prefix}_F.JPG合成完成,正在放入第4进程队列...")
            second_json_generation_queue.put((f_file_path, pic_path))

            # 识别并提取空斑中心点(一次分析)
            image_file_path, json_file_path = fast_output_json1.single_output_json1(f_file_path, pic_path, Sn)
            print(f"第2进程: 图片{prefix}_F.JPG合成、识别处理完成,正在放入第3进程队列...")
            result_queue.put((image_file_path, json_file_path))

        except Exception as e:
            print(f"第2进程: 处理任务时出现异常：{e}")
            end_time = time.time()
            total_time = total_time + end_time - start_time
            print(f"第2进程: 本次处理图片的耗时: {end_time - start_time} 秒")
            print(f"第2进程: 总耗时共:{total_time} 秒")
            continue  # 跳过本次循环，继续处理下一个任务
            # print(f"第2进程: 处理任务时出现异常：{e}")
            # end_time = time.time()
            # total_time = total_time + end_time - start_time
            # print(f"第2进程: 本次处理图片的耗时: {end_time - start_time} 秒")
            # print(f"第2进程: 总耗时共:{total_time} 秒")


#*********************************************************************************************************************************************************************************#
# 函数功能： 启用第3个进程，通过http 客户端上传识别图和JSON1文件
# 函数输入： 由第2进程队列得到的识别图路径和json1文件路径
# 函数输出： 上传状态
#*********************************************************************************************************************************************************************************#
def first_upload_process(result_queue):

    print("第3进程: 已启动,等待接收识别图片和first.json文件地址")

    # 初始化token
    headers = "0"
    while True:
        # 如果token 为“0",则表示未登录或登录失败
        if headers == "0":
            try: 
                # 获取token
                headers = upload.get_token(login_url, usr_id, password)
                # 连接上云平台了，但获取token还是失败
                if headers == "0" :
                    print("第3进程: 已可连接云平台，但登录失败，请检查账号和密码是否正确")
                    time.sleep(3)
                    continue
                # 第一次登陆进云平台且获取token成功
                else:
                    # 如果从队列中收到新的img_path或json_path，那么则尝试上传（直接使用队列的阻塞机制等待）
                    image_file_path, json_file_path = result_queue.get()
                    upload.first_json_upload(first_upload_url, headers, image_file_path, json_file_path)
            # 如果get_token步骤不能实现，那么最可能是由网络原因引起的
            except:
                # print("第3进程: 登录失败或超时,请检查云平台上传url,算法服务器与云平台之间的网络连接状况")
                time.sleep(3)
                continue
        
        else:
                # 成功获取token后的第二次开始，使用同一个token，不断上传
                try:
                    # 如果从管道中收到新的img_path或json_path，那么则尝试上传(直接使用队列的阻塞机制等待)
                    image_file_path, json_file_path = result_queue.get()
                    upload.first_json_upload(first_upload_url, headers, image_file_path, json_file_path)
                except:
                    print("第3进程: 上传失败或超时，请检查算法服务器与云平台之间的网络连接状况")
                    continue


#*********************************************************************************************************************************************************************************#
# 函数功能： 启用第4个进程，通过管道接收合成后的NDVI指数图，并分析得出json2，5张图片后，二次分析，上传航点zip
# 函数输入： NDVI指数图的路径
# 函数输出： second_json文件夹下的json2
#*********************************************************************************************************************************************************************************#
def second_image_processor(second_json_generation_queue):
    print("第4进程: 已启动,等待接收NDVI指数图的路径")
    # 生成json2的计数
    json2_count = 0
    while True:
        image_file_path, pic_path = second_json_generation_queue.get()
        # 生成json2
        fast_output_json2.single_process_image(image_file_path, pic_path)
        # 接收满5张图片后，进行二次分析并上传图片
        if json2_count == 5:
            print("第4进程：现在开始二次分析。")
            _epsg_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'config', 'ENU_O_epsg_id.json')
            if not os.path.exists(_epsg_path):
                _epsg_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'ENU_O_epsg_id.json')
            with open(_epsg_path, 'r') as file:  
                data = json.load(file)      
            if "ENU_O_epsg_id" in data:  
                ENU_O_epsg_id = data["ENU_O_epsg_id"]  
                second_analysis_main.second_analysis_main(pic_path,ENU_O_epsg_id,initial_longitude,initial_latitude)
        json2_count = json2_count + 1
        print(f"第4进程： 已经生成json2的数量：{json2_count}")
      

#*********************************************************************************************************************************************************************************#
# 函数功能：创建子进程2,子进程3，子进程4的初始化服务
# 函数输入： 
# 函数输出：
#*********************************************************************************************************************************************************************************#
def setup_processors():
    processor2 = multiprocessing.Process(target=first_image_processor, args=(task_queue, result_queue, second_json_generation_queue))
    processor3 = multiprocessing.Process(target=first_upload_process, args=(result_queue,))
    processor4 = multiprocessing.Process(target=second_image_processor, args=(second_json_generation_queue,))
    processor2.start()
    processor3.start()
    processor4.start()
    return processor2, processor3, processor4


#*********************************************************************************************************************************************************************************#
# 函数功能：（主路由函数）从遥控器中接收无人机的NIR波段和R波段图片
# 函数输入： 
# 函数输出：NIR波段和R波段图片路径，NDVI指数图保存路径，无人Sn码
#*********************************************************************************************************************************************************************************#
@app.post('/upload')
async def upload_file(request: Request, file: UploadFile = File(...)):
    start_time = time.time()  # 开始时间

    # 获取文件名和客户端 IP
    filename = file.filename
    client_ip = request.client.host  # This should be modified to get the real client IP in production

    # 检查文件类型，如果是 '_F' 波段的文件，不做任何处理
    if '_F' in filename:
        print(f"第1进程: 接收到 _F 波段文件: {filename}, 不做处理")
        return JSONResponse(content={'status': 'received', 'message': '_F file received, no processing done'}, status_code=200)

    try:
        # 根据客户端ip寻找架次子文件夹 
        pic_path, Sn = find_latest_subfolder_for_ip(base_path, client_ip)
        Sn = "1581F5FKD237300DGQGL"  # 暂时写死的 Sn

        # 生成文件路径并保存文件
        file_path = os.path.join(pic_path, filename)
        with open(file_path, "wb") as f:
            f.write(await file.read())

        # 提取文件的前缀
        prefix = filename.rsplit('_', 1)[0]

        # 检查 pic_path 文件夹下是否存在对应的另一种波段的文件
        if '_NIR' in filename:
            corresponding_filename = f"{prefix}_R.TIF"
        elif '_R' in filename:
            corresponding_filename = f"{prefix}_NIR.TIF"
        else:
            print(f"第1进程: 未能识别的文件类型: {filename}")
            raise HTTPException(status_code=400, detail="Unrecognized file type")

        corresponding_file_path = os.path.join(pic_path, corresponding_filename)
        
        # 如果对应文件存在，则将一对文件放入队列
        if os.path.exists(corresponding_file_path):
            if '_NIR' in filename:
                nir_file_path = file_path
                r_file_path = corresponding_file_path
            else:
                nir_file_path = corresponding_file_path
                r_file_path = file_path

            # 将结果放入队列
            task_queue.put((nir_file_path, r_file_path, pic_path, Sn))

            print(f"第1进程: 算法服务器已成功保存 NIR 波段图片: {os.path.basename(nir_file_path)}, R 波段图片: {os.path.basename(r_file_path)}")

            end_time = time.time()  # 结束时间
            elapsed_time = end_time - start_time
            print(f"第1进程: 文件接收和处理耗时: {elapsed_time:.2f}秒")
            return JSONResponse(content={'status': 'success', 'message': 'Files uploaded and processing started'}, status_code=200)
        else:
            return JSONResponse(content={'status': 'partial', 'message': 'Single file uploaded, waiting for matching file'}, status_code=200)
    except Exception as e:
        print(f"第1进程: 算法服务器在处理图片时出错, 客户端IP: {client_ip}, 错误信息: {str(e)}")
        raise HTTPException(status_code=500, detail="An error occurred while processing the image")


#*********************************************************************************************************************************************************************************#
# 函数功能：（程序主函数）启动主进程，合成和识别进程，上传进程,二次分析进程
# 函数输入： 
# 函数输出：
#*********************************************************************************************************************************************************************************#
if __name__ == '__main__':
    # 启动子进程
    processor2, processor3, processor4 = setup_processors()
    # 启动主进程
    import uvicorn
    uvicorn.run(app, host=host, port=port)
