"""
模块功能:读取巡检阶段识别之后的图片和json文件,并一一对应组成files,通过http接口发送至草地补播平台。
"""
import os
import json
import time
import shutil
import requests
import datetime
from PIL import Image



###################################################################################################################################################################################
# 参数声明部分
###################################################################################################################################################################################

# 登录API的URL和端口  
login_url = "http://3w5y776698.zicp.vip/efapi/reseeding/user/login"  
  
# 登录所需的用户ID和密码  
usr_id = "tester"  
password = "f5d1278e8109edd94e1e4197e04873b9"  
  
  
# 上传图片和JSON的API URL和端口  
upload_url = "http://3w5y776698.zicp.vip/efapi/reseeding/uav/uploadMediaResult"  

img_path = r'F:\草地demo\http server缓存5 可见光卡纸\192.168.199.155\first_json\DJI_20240724162334_0183_F.JPG'
json_path = r'F:\草地demo\http server缓存5 可见光卡纸\192.168.199.155\first_json\DJI_20240724162334_0183_F.json'



###################################################################################################################################################################################
# 函数声明部分
###################################################################################################################################################################################

#*********************************************************************************************************************************************************************************#
# 函数功能：登录草地补播云平台，获取上传所需的token
# 函数输入： 登录所需的url，账号，密码
# 函数输出： token
#*********************************************************************************************************************************************************************************#
def get_token(login_url,usr_id,password):

    # 发送登录请求  
    login_data = {  
        "userId": usr_id,  
        "userPwd": password  
    }  
    response = requests.post(login_url, data=login_data)
    # 检查登录响应状态码，确保登录成功  
    if response.status_code == 200:  
        # 获取登录成功后的令牌或其他身份验证信息  
        token = response.json()["message"]  # 假设登录成功后返回的JSON包含名为"message"的token字段  
        headers = {"token": token}  # 根据实际情况设置请求头，可能需要包含其他身份验证信息  
        print("第3进程: token: ",headers)
        return headers
    else:  
        return "0"
    

#*********************************************************************************************************************************************************************************#
# 函数功能： （模块主函数）通过http client,上传识别图像和json文件至草地补播云平台
# 函数输入： 上传所需的url,token,图片路径和json路径
# 函数输出： 上传状态
#*********************************************************************************************************************************************************************************#
def first_json_upload(upload_url, headers, img_path, json_path):
    if os.path.exists(img_path) and os.path.exists(json_path):
        
        # 压缩图像到500KB
        target_size_kb = 500
        step = 5
        initial_quality = 95
        
        # 打开原始图像
        img = Image.open(img_path)
        
        # 获取原始图像大小
        initial_size_kb = os.path.getsize(img_path) / 1024
        
        # 如果初始图像大小已经小于目标大小，则无需压缩
        if initial_size_kb > target_size_kb:
            quality = initial_quality
            while quality > 0:
                # 保存图像并检查大小
                img.save(img_path, quality=quality)
                new_size_kb = os.path.getsize(img_path) / 1024
                
                if new_size_kb <= target_size_kb:
                    break
                
                quality -= step
            
            # 检查最终压缩结果
            if new_size_kb > target_size_kb:
                print(f"无法将图像压缩至 {target_size_kb}KB 以下，当前大小为 {new_size_kb:.2f}KB")
        
        # 获取压缩后的图像数据
        with open(f'{img_path}', 'rb') as image_file:
            image_data = image_file.read()
        
        with open(f"{json_path}", 'r') as json_file:
            json_content = json_file.read()

        # 获取文件名
        img_name = os.path.basename(img_path)
        json_name = os.path.basename(json_path)

        # 准备上传文件的数据格式
        files = {
            'photo': (f'{img_name}', image_data, 'image/jpeg'),
            'jsonFile': (f'{json_name}', json_content.encode('utf-8'), 'application/json')
        }
        
        # 发送post请求
        response1 = requests.post(upload_url, files=files, headers=headers)

        # 检查响应状态码，如果上传成功
        if response1.status_code == 200:  
            print(f"第3进程: 图片:{img_name}和JSON1文件:{json_name}上传成功!")
            # print(response1.text)  # 打印出响应内容以供调试  
        else:
            print(f"第3进程: 图片:{img_name}和JSON1文件:{json_name}上传失败!图片和json1文件已保存至算法服务器的本地文件夹")   
            # print(response1.text)  # 打印出响应内容以供调试


#***********************************************************************************************************************************************************************************#
# 函数功能：第三个进程的测试主函数
# 函数输入：图片路径，json路径
# 函数输出： 上传状态
#***********************************************************************************************************************************************************************************#
def suibian(img_path,json_path):
    # 初始化token
    headers = "0"
    while True:
        # 如果token 为“0",则表示未登录或登录失败
        if headers == "0":
            # try: 
                # 获取token
                headers = get_token(login_url,usr_id,password)
                # 连接上云平台了，但获取token还是失败
                if headers == "0" :
                    print("已可连接云平台，但登录失败，账号或密码错误")
                    continue
                # 登陆进云平台且获取token成功
                else :
                    # 如果从管道中收到新的img_path或json_path，那么则尝试上传（直接使用队列的阻塞机制等待）
                    first_json_upload(upload_url,headers,img_path,json_path)
            # except:
            #     print("登录失败或超时,请检查云平台上传url,算法服务器与云平台之间的网络连接状况")
            #     continue
        
        else:
                # 如果从管道中收到新的img_path或json_path，那么则尝试上传(直接使用队列的阻塞机制等待)
                # 成功获取token后的第二次开始，使用同一个token，不断上传
                try:
                    first_json_upload(upload_url,headers,img_path,json_path)
                except:
                    print("上传失败或超时，请检查算法服务器与云平台之间的网络连接状况")
                    continue



###################################################################################################################################################################################
# 模块测试接口
###################################################################################################################################################################################
# suibian(img_path,json_path)
