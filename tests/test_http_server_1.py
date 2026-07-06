from flask import Flask, request, jsonify  
import os  
import json
import file_NDVI
import time
import requests


app = Flask(__name__)  
  
# 构造任务路径的基目录  
base_path = r'F:\\草地demo\\http server1缓存' 

#server2的ip
ip_server2 = "192.168.199.186"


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
        timestamp_data = {'folder_created_timestamp': timestamp,"SN":"Null"}  
        timestamp_file_path = os.path.join(latest_folder, 'timestamp.json')  
        with open(timestamp_file_path, 'w') as f:  
            json.dump(timestamp_data, f)
        # 创建first_json目录存放识别图和json1文件
        # 创建second_json目录存放补播路径点list
        first_path = os.path.join(latest_folder,"first_json")
        second_path = os.path.join(latest_folder,"second_json")
        os.makedirs(first_path)
        os.makedirs(second_path)
        #创建type.json
        type_data = {'type':1}
        type_file_path = os.path.join(first_path, 'type.json')
        with open(type_file_path, 'w') as f:  
            json.dump(type_data, f)  
  
    return latest_folder,Sn


def http_client_pic(nir_file_path,f_file_path,client_ip):
    # 配置上传文件的URL  
    upload_url = f'http://{ip_server2}:8000/upload'  # Flask服务器的URL

    #获取图片名
    nir_file = os.path.basename(nir_file_path)
    f_file = os.path.basename(f_file_path)  
    
    # 发送POST请求并上传文件  
        # 使用with语句同时打开两个文件  
    with open(nir_file_path, "rb") as nir_image_file, open(f_file_path, "rb") as f_image_file:  
        # 发送POST请求，包含两个文件  
        files = {  
            'f_file': (f_file, f_image_file, 'image/jpeg'),
        }
        data = {'client_ip': client_ip} 
        response = requests.post(upload_url, files=files,data=data)
    # 检查响应状态码并打印结果  
    if response.status_code == 200:  
        print('文件上传成功！')  
        print(response.text)  # 打印返回的文本内容，如果服务器返回JSON，你可以使用response.json()  
    else:  
        print(f'文件上传失败，状态码：{response.status_code}')  
        print(response.text)  # 打印返回的文本内容


def http_client_json(file_path):
    # 配置上传文件的URL  
    upload_url = f'http://{ip_server2}:8000/upload_flights'  # Flask服务器的URL  
    
    # 发送POST请求并上传文件  
    with open(file_path, 'rb') as file:  
        files = {'name_flights': file}  # 注意这里不需要指定文件名、内容类型和文件名  
        response = requests.post(upload_url, files=files)  
    
    # 检查响应状态码并打印结果  
    if response.status_code == 200:  
        print('文件上传成功！')  
        print(response.text)  # 打印返回的文本内容，如果服务器返回JSON，你可以使用response.json()  
    else:  
        print(f'文件上传失败，状态码：{response.status_code}')  
        print(response.text)  # 打印返回的文本内容


def http_client_second_json(file_path):
    # 配置上传文件的URL  
    upload_url = f'http://{ip_server2}:8000/upload_flights_second'  # Flask服务器的URL  
    
    # 发送POST请求并上传文件  
    with open(file_path, 'rb') as file:  
        files = {'second_analysis_request': file}  # 注意这里不需要指定文件名、内容类型和文件名  
        response = requests.post(upload_url, files=files)  
    
    # 检查响应状态码并打印结果  
    if response.status_code == 200:  
        print('文件上传成功！')  
        print(response.text)  # 打印返回的文本内容，如果服务器返回JSON，你可以使用response.json()  
    else:  
        print(f'文件上传失败，状态码：{response.status_code}')  
        print(response.text)  # 打印返回的文本内容


@app.route('/upload', methods=['POST'])  
def upload_file():  
    if 'nir_file' in request.files and 'r_file' in request.files:  
        nir_file = request.files['nir_file']  
        r_file = request.files['r_file']  
        
        # 获取客户端IP  
        client_ip = request.remote_addr

        # 根据客户端ip寻找架次子文件夹 
        pic_path,Sn = find_latest_subfolder_for_ip(base_path,client_ip)

        # 保存NIR图片  
        nir_file_path = os.path.join(pic_path, nir_file.filename)  
        nir_file.save(nir_file_path)  
        
        # 保存R图片  
        r_file_path = os.path.join(pic_path, r_file.filename)  
        r_file.save(r_file_path)  
  
        #合成_F图片
        f_file_path = file_NDVI.couple_NDVI(r_file_path,nir_file_path,pic_path)
        
        # #将_F.JPG图片上传至http_server_2中
        try:
            http_client_pic(nir_file_path,f_file_path,client_ip)
        except:
            pass

        # 返回成功响应  
        return jsonify({'status': 'success', 'nir_file': nir_file.filename, 'r_file': r_file.filename}), 200  
    else:  
        # 缺少文件时返回错误响应  
        return jsonify({'error': '必须上传nir_file和r_file两个文件'}), 400  


@app.route('/upload_flights', methods=['POST'])  # 新的路由，用于接收name_flights.json  
def upload_flights_file():  
    if 'name_flights' in request.files:  
        json_file = request.files['name_flights']  
  
        # 检查文件是否是.json格式（可选）  
        if not json_file.filename.endswith('.json'):  
            return jsonify({'error': '必须上传.json格式的文件'}), 400  
  
        # 读取文件内容  
        try:  
            file_content = json_file.read().decode('utf-8')  
            data = json.loads(file_content)  
        except json.JSONDecodeError:  
            return jsonify({'error': '无法解析JSON文件'}), 400  
  
        # 获取客户端IP  
        client_ip = request.remote_addr  
        
        # 根据name, flights和client_ip构造子文件夹路径
        subfolder_path = os.path.join(base_path, f"{data['name']}-{data['flights']}-{client_ip}")
        try:
            os.makedirs(subfolder_path)
        except:
            pass  

        # 根据子文件夹，创建base_path/name_flights_1.json
        name_flights_data = {
            "name": data['name'] ,
            "flights": data['flights'],
            "SN":data['SN'],
            "ip":client_ip
        }
        name_flights_path = os.path.join(base_path, 'name_flights_1.json')  
        with open(name_flights_path, 'w') as f:  
            json.dump(name_flights_data, f , indent=4) 

        #将name_flights_1.json转发给http_server2
        try :
            http_client_json(name_flights_path)
        except:
            pass

        #创建first_json目录用于存放巡检阶段的图片和文件
        first_path = os.path.join(subfolder_path,"first_json")
        #创建second_json目录用于存放补播阶段的补播路径点list
        second_path = os.path.join(subfolder_path,"second_json")
        try:
            os.makedirs(first_path)
            os.makedirs(second_path)
        except:
            pass
        #创建type.json
        type_data = {'type':1}
        type_file_path = os.path.join(first_path, 'type.json')
        with open(type_file_path, 'w') as f:  
            json.dump(type_data, f)

        # 创建timestamp.json文件并写入时间戳  
        timestamp = int(time.time())  # 获取当前时间戳  
        timestamp_data = {'folder_created_timestamp': timestamp,"SN":data['SN']}                           
        timestamp_file_path = os.path.join(subfolder_path, 'timestamp.json')  
        with open(timestamp_file_path, 'w') as f:  
            json.dump(timestamp_data, f)  

        # 返回成功响应  
        return jsonify({'status': 'success', 'folder': subfolder_path}), 200  
    else:  
        # 缺少文件时返回错误响应  
        return jsonify({'error': '必须上传name_flights文件'}), 400


@app.route('/upload_flights_second', methods=['POST'])  # 新的路由，用于接收second_analysis_request.json
def upload_flights_second_file():
    if 'second_analysis_request' in request.files:
        json_file = request.files['second_analysis_request']

        # 检查文件是否是.json格式（可选）
        if not json_file.filename.endswith('.json'):
            return jsonify({'error': '必须上传.json格式的文件'}), 400

        second_json_path = os.path.join(base_path, 'second_analysis_request.json')

        # 获取客户端IP  
        client_ip = request.remote_addr

        # 读取文件内容并写入目标文件
        try:
            data = json.load(json_file)
            json_data = {
                "name": data['name'] ,
                "flights": data['flights'],
                "SN":data['SN'],
                "Original_longitude":data['Original_longitude'],
                "Original_latitude":data['Original_latitude'],
                "ip":client_ip
            }
            with open(second_json_path, 'w') as f:
                json.dump(json_data, f, indent=4)
        except json.JSONDecodeError:
            return jsonify({'error': '无效的 JSON 文件'}), 400
        
        #将second_analysis_request.json文件转发给http_server_2
        try :
            http_client_second_json(second_json_path)
        except:
            pass

        return jsonify({'message': '文件上传成功'}), 200
    else:
        return jsonify({'error': '缺少文件 second_analysis_request'}), 400


if __name__ == '__main__':  
    app.run(host='192.168.199.186', port=5000, debug=False)
