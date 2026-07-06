import cv2
import numpy as np
import math
import getdistance
import get_attribute
import getGPS
import getposition
import json
import glob
import update_epsg_id
import os
import time
from PIL import Image
from scipy.interpolate import splprep, splev

# 构造任务路径的基目录  
base_path = r'S:\drone\主要方案_演示版本\images'
total_time = 0

# 更新ENU_O_epsg_id
epsg_flag_1 = 0 

# （file）颜色阈值
file_lower_color = np.array([90, 50, 50])  # 例如，蓝色1的下限
file_upper_color = np.array([130, 255, 255])

# file_lower_color = np.array([80, 50, 50])  # 例如，蓝色2的下限
# file_upper_color = np.array([150, 255, 255])

# file_lower_color = np.array([26, 0, 0])  # 例如，黄色的下限
# file_upper_color = np.array([35, 10, 10]) 

# file_lower_color = np.array([146, 100, 100])  # 例如，红色的下限
# file_upper_color = np.array([179, 255, 255])

# (file) 图片类型
file_image_type = 'F' # D or F 可见光 or 多光谱

# (single) 颜色阈值
single_lower_color = np.array([90, 50, 50])  # 例如，蓝色1的下限
single_upper_color = np.array([130, 255, 255])

# single_lower_color = np.array([80, 50, 50])  # 例如，蓝色2的下限
# single_upper_color = np.array([150, 255, 255])

# single_lower_color = np.array([26, 0, 0])  # 例如，黄色的下限
# single_upper_color = np.array([35, 10, 10]) 

# single_lower_color = np.array([146, 100, 100])  # 例如，红色的下限
# single_upper_color = np.array([179, 255, 255])

# (single) 图片类型
single_iamge_type = 'F' # D or F 可见光 or 多光谱


def get_GSD(H, f, a):
    # 计算地面采样距离（GSD）
    GSD = (H * 100) * (a / 10.0) / (f / 10.0)
    return GSD


def get_image_area(height, width, GSD):
    # 计算图像面积
    image_area = (GSD * GSD * height * width) / 10000
    return image_area


def fit_curve(points):
    # 进行样条曲线拟合
    x = [point[0][0] for point in points]
    y = [point[0][1] for point in points]
    tck, _ = splprep([x, y], s=0)
    u = np.linspace(0, 1, num=100)
    curve_points = splev(u, tck)
    return np.array(curve_points).T


# 寻找最新被创建的一个文件夹（只适合单台无人机巡检）
def find_latest_subfolder(base_path):   
    latest_folder = None   
    latest_timestamp = 0  
    SN = None  
    for folder_name in os.listdir(base_path):    
        folder_path = os.path.join(base_path, folder_name)    
        if not os.path.isdir(folder_path):  # 确保它是一个文件夹  
            continue  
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
                pass  
    if latest_folder is None:  
        return None, None  
    else:  
        return latest_folder, Sn


def file_output_json1_jpg(base_path):
    global epsg_flag_1
    processed_images = set()
    while True:
        # 获取图片文件列表
        image_folder, Sn = find_latest_subfolder(base_path)
        if image_folder is None:
            continue
        current_images = sorted(glob.glob(os.path.join(image_folder, f'*_{file_image_type}.JPG'))) 
        new_image = [img for img in current_images if img not in processed_images]
        if new_image:
            for image_file in new_image:
                # 读取图像
                filename_F = os.path.basename(image_file)
                prefix = filename_F.rsplit(f'_{file_image_type}', 1)[0]
                # 获取图片id
                id = prefix[-4:]
                image = cv2.imdecode(np.fromfile(image_file, dtype=np.uint8), cv2.IMREAD_COLOR)
                lat, lon, alt = getGPS.getgps(image_file)

                # 根据经度更新(原点、定位共用部分)ENU_O_epsg_id.json，并更新transform对象，该部分仅会被执行一次
                if epsg_flag_1 == 0:
                    update_epsg_id.get_transition_Proj(float(lon))
                    getposition.update_gussian_epsgid()
                    epsg_flag_1 = 1

                # 获取图像属性
                uav_height, uav_angle, img_width, img_height, focal_length, img_type, camera_model, a = get_attribute.get_attribute(image_file)
                
                # 在模型设计上，每张图片中，目标高度是一致的
                target_altitude = alt - uav_height

                GSD = get_GSD(uav_height, focal_length, a)
                height, width, _ = image.shape
                image_area = get_image_area(height, width, GSD)  # 计算图像总面积（平方米）

                default_data = {
                    "uavSn": Sn,
                    "lat": lat,
                    "lng": lon,
                    "alt": target_altitude,
                    "yaw": 0,
                    "photoId": id,
                    "data": []
                }

                spots_data = []  # 创建一个空列表，用于存储每个空斑的信息
                hsv_image = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)  # 将图像转换为HSV颜色空间

                mask = cv2.inRange(hsv_image, file_lower_color, file_upper_color)  # 根据阈值创建掩码
                kernel_size = 10  # 定义膨胀和腐蚀操作的核大小
                iterations = 3  # 定义膨胀和腐蚀操作的迭代次数
                kernel = np.ones((kernel_size, kernel_size), np.uint8)
                mask = cv2.dilate(mask, kernel, iterations=iterations)
                mask = cv2.erode(mask, kernel, iterations=iterations)

                contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)  # 寻找膨胀后的图像中的轮廓

                filtered_contours = []  # 创建一个空列表，用于存储筛选后的轮廓
                contour_areas = []  # 创建一个列表，用于存储每个轮廓的实际面积

                for contour in contours:
                    contour_pixels = cv2.contourArea(contour)  # 使用 cv2.contourArea 计算轮廓的像素面积
                    contour_area_ratio = contour_pixels / (height * width)  # 计算轮廓占图像的比例
                    contour_area = contour_area_ratio * image_area  # 将比例乘以图像总面积得到轮廓实际面积
                    if contour_area >= 0.6:  # 根据实际面积过滤轮廓
                        filtered_contours.append(contour)  # 将满足条件的轮廓添加到列表中
                        contour_areas.append(contour_area)  # 将轮廓的实际面积添加到列表中

                filter_image = np.zeros_like(image)
                for contour in filtered_contours:
                    cv2.drawContours(filter_image, [contour], -1, (255, 255, 255), thickness=cv2.FILLED)

                fitted_curves = [fit_curve(contour) for contour in filtered_contours]
                image_center_x = width // 2
                image_center_y = height // 2

                result_original = image.copy()
                if not filtered_contours:
                    spots_data.append({
                        "index": -1,
                        "latitude": -1,
                        "longitude": -1,
                        "altitude": -1,
                        "level": 0,
                        "square": -1,
                        "seed number": 0,
                    })
                else:
                    for i, (contour, contour_area) in enumerate(zip(filtered_contours, contour_areas)):
                        M = cv2.moments(contour)
                        if M["m00"] != 0:
                            cX = int(M["m10"] / M["m00"])
                            cY = int(M["m01"] / M["m00"])
                        else:
                            cX, cY = 0, 0  # 处理特殊情况，即轮廓的面积为0

                        cv2.circle(result_original, (cX, cY), 5, (0, 0, 255), -1)
                        cv2.putText(result_original, f"{i + 1}", (cX, cY), cv2.FONT_HERSHEY_SIMPLEX, 2, (255, 0, 0), 2)
                        pix_distance, pix_angle = getdistance.get_dis_and_ang(cX, cY, width, height)
                        bearing_true = pix_angle + uav_angle
                        if bearing_true >= 360:
                            bearing_true -= 360
                        realdis = pix_distance * GSD / 100
                        cX -= image_center_x
                        if cY > image_center_y:
                            cY = -(cY - image_center_y)
                        else:
                            cY = image_center_y - cY
                        cX_m = cX * GSD / 100
                        cY_m = cY * GSD / 100
                        target_longitude, target_latitude = getposition.get_Position(lat, lon, realdis, bearing_true)
                        spots_data.append({
                            "index": i + 1,
                            "latitude": target_latitude,
                            "longitude": target_longitude,
                            "altitude": target_altitude,
                            "level": 0,
                            "square": contour_area,  # 存储每个轮廓的实际面积
                            "seed number": 0,
                        })

                default_data["data"] = spots_data

                json_folder = f'{image_folder}/first_json'
                if not os.path.exists(json_folder):
                    os.makedirs(json_folder)
                json_file_path = os.path.join(json_folder, f"{prefix}_F.json")
                with open(json_file_path, "w") as json_file:
                    json.dump(default_data, json_file, indent=4)
                print("JSON 1文件已生成:", json_file_path)

                for curve_points in fitted_curves:
                    curve_points = np.array(curve_points, dtype=np.int32)
                    cv2.polylines(result_original, [curve_points], isClosed=False, color=(0, 0, 255), thickness=2)

                image_file_path = os.path.join(json_folder, f"{prefix}_F.JPG")
                cv2.imencode('.JPG', result_original)[1].tofile(image_file_path)

                print("图片文件已保存:", image_file_path)
                processed_images.add(image_file)
        else:
            print("没有新图片输入，等待中...")
            print("总时间:", total_time)
            time.sleep(1)


def single_output_json1(image_file,base_path,Sn):
    global epsg_flag_1
    # 读取图像
    filename_F = os.path.basename(image_file)
    prefix = filename_F.rsplit(f'_{single_iamge_type}', 1)[0]
    # 获取图片id
    id = prefix[-4:]
    # print(f"第2进程:正在识别的图片: {filename_F}")
    image = cv2.imdecode(np.fromfile(image_file, dtype=np.uint8), cv2.IMREAD_COLOR)
    lat, lon, alt = getGPS.getgps(image_file)

    # 根据经度更新(原点、定位共用部分)ENU_O_epsg_id.json，并更新transform对象，该部分仅会被执行一次
    if epsg_flag_1 == 0:
        update_epsg_id.get_transition_Proj(float(lon))
        getposition.update_gussian_epsgid()
        epsg_flag_1 = 1

    # 获取图像属性
    uav_height, uav_angle, img_width, img_height, focal_length, img_type, camera_model, a = get_attribute.get_attribute(image_file)
    
    # 在模型设计上，每张图片中，目标高度是一致的
    target_altitude = alt - uav_height

    GSD = get_GSD(uav_height, focal_length, a)
    height, width, _ = image.shape
    image_area = get_image_area(height, width, GSD)  # 计算图像总面积（平方米）
    
    default_data = {
        "uavSn": Sn,
        "lat": lat,
        "lng": lon,
        "alt": alt,
        "yaw": 0,
        "photoId": id,
        "data": []
    }

    spots_data = []  # 创建一个空列表，用于存储每个空斑的信息
    hsv_image = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)  # 将图像转换为HSV颜色空间

    mask = cv2.inRange(hsv_image, single_lower_color, single_upper_color)  # 根据阈值创建掩码
    kernel_size = 10  # 定义膨胀和腐蚀操作的核大小
    iterations = 3  # 定义膨胀和腐蚀操作的迭代次数
    kernel = np.ones((kernel_size, kernel_size), np.uint8)
    mask = cv2.dilate(mask, kernel, iterations=iterations)
    mask = cv2.erode(mask, kernel, iterations=iterations)

    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)  # 寻找膨胀后的图像中的轮廓

    filtered_contours = []  # 创建一个空列表，用于存储筛选后的轮廓
    contour_areas = []  # 创建一个列表，用于存储每个轮廓的实际面积

    for contour in contours:
        contour_pixels = cv2.contourArea(contour)  # 使用 cv2.contourArea 计算轮廓的像素面积
        contour_area_ratio = contour_pixels / (height * width)  # 计算轮廓占图像的比例
        contour_area = contour_area_ratio * image_area  # 将比例乘以图像总面积得到轮廓实际面积
        if contour_area >= 0.6:  # 根据实际面积过滤轮廓
            filtered_contours.append(contour)  # 将满足条件的轮廓添加到列表中
            contour_areas.append(contour_area)  # 将轮廓的实际面积添加到列表中

    filter_image = np.zeros_like(image)
    for contour in filtered_contours:
        cv2.drawContours(filter_image, [contour], -1, (255, 255, 255), thickness=cv2.FILLED)

    fitted_curves = [fit_curve(contour) for contour in filtered_contours]
    image_center_x = width // 2
    image_center_y = height // 2

    result_original = image.copy()
    if not filtered_contours:
        spots_data.append({
            "index": -1,
            "latitude": -1,
            "longitude": -1,
            "altitude": -1,
            "level": 0,
            "square": -1,
            "seed number": 0,
        })
    else:
        for i, (contour, contour_area) in enumerate(zip(filtered_contours, contour_areas)):
            M = cv2.moments(contour)
            if M["m00"] != 0:
                cX = int(M["m10"] / M["m00"])
                cY = int(M["m01"] / M["m00"])
            else:
                cX, cY = 0, 0  # 处理特殊情况，即轮廓的面积为0

            cv2.circle(result_original, (cX, cY), 5, (0, 0, 255), -1)
            cv2.putText(result_original, f"{i + 1}", (cX, cY), cv2.FONT_HERSHEY_SIMPLEX, 2, (255, 0, 0), 2)
            pix_distance, pix_angle = getdistance.get_dis_and_ang(cX, cY, width, height)
            bearing_true = pix_angle + uav_angle
            if bearing_true >= 360:
                bearing_true -= 360
            realdis = pix_distance * GSD / 100
            cX -= image_center_x
            if cY > image_center_y:
                cY = -(cY - image_center_y)
            else:
                cY = image_center_y - cY
            cX_m = cX * GSD / 100
            cY_m = cY * GSD / 100
            target_longitude, target_latitude = getposition.get_Position(lat, lon, realdis, bearing_true)
            spots_data.append({
                "index": i + 1,
                "latitude": target_latitude,
                "longitude": target_longitude,
                "altitude": target_altitude,
                "level": 0,
                "square": contour_area,  # 存储每个轮廓的实际面积
                "seed number": 0,
            })

    default_data["data"] = spots_data

    json_folder = f'{base_path}\\first_json'
    if not os.path.exists(json_folder):
        os.makedirs(json_folder)
    json_file_path = os.path.join(json_folder, f"{prefix}_F.json")
    with open(json_file_path, "w") as json_file:
        json.dump(default_data, json_file, indent=4)
    # print("JSON 1文件已生成:", json_file_path)

    for curve_points in fitted_curves:
        curve_points = np.array(curve_points, dtype=np.int32)
        cv2.polylines(result_original, [curve_points], isClosed=False, color=(0, 0, 255), thickness=2)

    image_file_path = os.path.join(json_folder, f"{prefix}_F.JPG")
    cv2.imencode('.JPG', result_original)[1].tofile(image_file_path)
    # print("图片文件已保存:", image_file_path)
    return image_file_path,json_file_path
# file_output_json1_jpg(base_path) 