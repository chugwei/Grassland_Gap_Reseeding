from flask import Flask, request, jsonify  
import os  
import json
import time
import fast_output_json1
import second_analysis_main
import update_epsg_id

app = Flask(__name__)  
  
# 构造任务路径的基目录  
base_path = r'F:\\草地demo\\http server2缓存'  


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
  

#寻找二次处理的子文件夹
def find_subfolder(base_path, keywords):
    for root, dirs, files in os.walk(base_path):
        for dir_name in dirs:
            if all(keyword in dir_name for keyword in keywords):
                return os.path.join(root, dir_name)
    return None


@app.route('/upload', methods=['POST'])  
def upload_file():  
    if  'f_file' in request.files:    
        f_file = request.files['f_file']

        # 获取client_ip表单数据  
        client_ip = request.form.get('client_ip') 

        # 根据客户端ip寻找架次子文件夹 
        pic_path,Sn = find_latest_subfolder_for_ip(base_path,client_ip)   
       
        # 保存_F图片  
        f_file_path = os.path.join(pic_path, f_file.filename)  
        f_file.save(f_file_path)

        # 识别并提取空斑中心点(一次处理)
        try:
            fast_output_json1.single_output_json1(f_file_path,pic_path,Sn)
        except:
            pass

        # 返回成功响应  
        return jsonify({'status': 'success', 'f_file': f_file.filename}), 200   
    else:  
        # 缺少文件时返回错误响应  
        return jsonify({'error': '必须上传f_file文件'}), 400  
    

@app.route('/upload_flights', methods=['POST'])  # 新的路由，用于上传name_flights.json  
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
  
        # 根据name, flights和client_ip构造子文件夹路径
        subfolder_path = os.path.join(base_path, f"{data['name']}-{data['flights']}-{data['ip']}") 
        try:
            os.makedirs(subfolder_path)

            #创建first_json目录用于存放巡检阶段的图片和文件
            #创建second_json目录用于存放补播阶段的经纬度list
            first_path = os.path.join(subfolder_path,"first_json")
            second_path = os.path.join(subfolder_path,"second_json")
            os.makedirs(first_path)
            os.makedirs(second_path)
            #创建type.json
            type_data = {'type':1}
            type_file_path = os.path.join(first_path, 'type.json')
            with open(type_file_path, 'w') as f:  
                json.dump(type_data, f)  
        except:
            pass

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
    epsg_code = 'epsg:32652'
    if 'second_analysis_request' in request.files:
        json_file = request.files['second_analysis_request']

        # 检查文件是否是.json格式（可选）
        if not json_file.filename.endswith('.json'):
            return jsonify({'error': '必须上传.json格式的文件'}), 400

        # 读取json文件内容
        try:
            json_data = json.load(json_file)
            name = json_data['name']
            flights = json_data['flights']
            ip = json_data['ip']
            Original_longitude = json_data['Original_longitude']
            Original_latitude = json_data['Original_latitude']
            epsg_code = update_epsg_id.get_transition_Proj(float(Original_longitude))
        except (json.JSONDecodeError, KeyError):
            return jsonify({'error': '无效的 JSON 文件或缺少必要的键'}), 400
        
        # 寻找子文件夹
        subfolder = find_subfolder(base_path, [name, flights])
        if not subfolder:
            subfolder = find_subfolder(base_path, [ip])
            if not subfolder:
                return jsonify({'error': '二次处理失败，未找到待处理架次'}), 400
        
        print("已经找到需要二次处理的子文件夹:",subfolder)
        # 进行二次处理
        try:
            second_analysis_main.second_analysis_main(subfolder,epsg_code,Original_longitude,Original_latitude)
        except:
            return jsonify({'error': '二次处理失败'}), 400 
        
        return jsonify({'message': '文件上传成功'}), 200
    else:
        return jsonify({'error': '缺少文件 second_analysis_request'}), 400 
  

if __name__ == '__main__':  
    app.run(host='192.168.199.186', port=8000, debug=False)
