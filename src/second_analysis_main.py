"""
模块功能：生成空斑补播路径点，并上传至云平台第三页
"""
import os
import time 
import upload
import zipfile
import get_list
import requests
import file_NDVI
import plot_json_image
import fast_output_json2
from datetime import datetime
import reseed_points_genaration


###################################################################################################################################################################################
# 参数声明部分
###################################################################################################################################################################################

input_folder = r'S:\drone\主要方案_演示版本\images\192.168.199.129'

epsg_code = 'EPSG:32651'

# initial_latitude = 30.449739426 
# initial_longitude = 114.504225290

# 演示专用原点
initial_latitude = 49.445357 
initial_longitude = 120.156075

# initial_latitude = 23.165686884
# initial_longitude = 113.349418983

# 上传二次分析结果的API URL和端口
# second_upload_url = "http://3w5y776698.zicp.vip/efapi/reseeding/uav/uploadFile"
second_upload_url = "http://8.148.10.90:8082/efapi/reseeding/uav/uploadFile"
# 登录API的URL和端口  
# login_url = "http://3w5y776698.zicp.vip/efapi/reseeding/user/login"  
login_url = "http://8.148.10.90:8082/efapi/reseeding/user/login"  

# 登录所需的用户ID和密码  
usr_id = "tester"  
password = "f5d1278e8109edd94e1e4197e04873b9"  
  


###################################################################################################################################################################################
# 函数声明部分
###################################################################################################################################################################################
#*********************************************************************************************************************************************************************************#
# 函数功能：（模块主要函数）生成空斑补播路径点，并上传至云平台第三页
# 函数输入： 子文件夹 原点的经度、纬度
# 函数输出： 
#*********************************************************************************************************************************************************************************#  
def second_analysis_main(input_folder,epsg_code,initial_longitude,initial_latitude):

    folder_path =  f'{input_folder}\second_json'
    output_folder = f'{input_folder}\second_json'

    # -1. 合成NDVI图片:
    # file_NDVI.file_NDVI(input_folder,input_folder)

    # 0.读取文件夹内的图片，生成_2.json文件，存储空斑端点信息
    # fast_output_json2.file_process_images(input_folder,output_folder)

    # 1.生成最终的补播区域，并将顶点记录下来，保存为final_area_endpoints.json
    plot_json_image.process_and_save(folder_path,output_folder,epsg_code,initial_longitude,initial_latitude)

    # 2.根据补播区域，生成连续、单点投放补播路径点
    reseed_points_genaration.get_reseeding_path_points(folder_path)

    # 3.排序（跳过）

    # 4.生成连续、单点投放补播路径点的经纬度list
    single_list_path, continuous_list_path = get_list.get_list(folder_path,epsg_code)
    
    # 4.5 演示专用单点投放11点
    # single_list_path = r"C:\Users\11049\OneDrive\Desktop\single_list_2024.json"

    # 5.将连续区域list和单点投放区域list压缩成zip
    ymdcms_timestamp = datetime.now().strftime("%Y%m%d%H%M%S")# 年月日时分秒的时间戳
    now = datetime.now()
    timestamp = now.timestamp() # 秒数时间戳
    zip_filename = os.path.join(output_folder, f'gap_points_{ymdcms_timestamp}.zip')
    with zipfile.ZipFile(zip_filename, 'w') as zipf:
        zipf.write(single_list_path, os.path.basename(single_list_path))
        zipf.write(continuous_list_path, os.path.basename(continuous_list_path))

    # 6.get_token
    headers = upload.get_token(login_url, usr_id, password)

    # 7.将zip文件上传至云平台
    with open(zip_filename, 'rb') as zip_file:
        files = {'file': (os.path.basename(zip_filename), zip_file, 'application/zip')}
        # handleDate需要毫秒级时间戳
        data = {'handleUuid': ymdcms_timestamp,'handleDate': int(float(timestamp)*1000)}
        response = requests.post(second_upload_url, files=files, data= data ,headers=headers)
    if response.status_code == 200:
        print("第4进程:二次分析结果上传云平台成功！")
    else:
        print(f"第4进程:二次分析结果上传云平台失败， status code: {response.status_code}")



###################################################################################################################################################################################
# 模块测试接口
###################################################################################################################################################################################
# second_analysis_main(input_folder,epsg_code,initial_longitude,initial_latitude)
