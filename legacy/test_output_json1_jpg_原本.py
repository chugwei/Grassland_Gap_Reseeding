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
from scipy.interpolate import interp1d
from scipy import interpolate
from scipy.interpolate import splprep, splev


# 构造任务路径的基目录  
base_path = r'F:\\草地demo\\主要方案'  
total_time = 0
#更新ENU_O_epsg_id
epsg_flag_1 = 0 


def get_GSD(H, f, a):
    GSD = (H * 100) * (a / 10.0) / (f / 10.0)
    return GSD


def get_image_area(height, width, GSD):
    image_area = (GSD * GSD * height * width) / 10000
    return image_area


def euclidean_distance(point1, point2):
    return math.sqrt((point2[0] - point1[0])**2 + (point2[1] - point1[1])**2)


def min_distance_between_contours(contour1, contour2):
    min_distance = float('inf')  # 初始化最小距离为正无穷大

    # 遍历第一个轮廓的所有点
    for point1 in contour1:
        # 遍历第二个轮廓的所有点
        for point2 in contour2:
            # 计算当前两个点之间的距离
            distance = euclidean_distance(point1[0], point2[0])

            # 更新最小距离
            if distance < min_distance:
                min_distance = distance

    return min_distance


def rectangles_overlap(rect1, rect2):
    x1, y1, w1, h1 = rect1
    x2, y2, w2, h2 = rect2
    if x1 < x2 + w2 and x1 + w1 > x2 and y1 < y2 + h2 and y1 + h1 > y2:
        return True
    else:
        return False
def fit_curve(points):
    x = [point[0][0] for point in points]
    y = [point[0][1] for point in points]

    # 进行样条曲线拟合
    tck, _ = splprep([x, y], s=0)

    # 生成拟合后的曲线上的点
    u = np.linspace(0, 1, num=100)
    curve_points = splev(u, tck)

    return np.array(curve_points).T


#寻找最新被创建的一个文件夹（只适合单台无人机巡检）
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
                # 处理文件不存在或JSON解析错误的情况    
                pass  
  
    # 如果没有找到有效的文件夹，返回包含两个None的元组  
    if latest_folder is None:  
        return None, None  
    else:  
        return latest_folder, Sn

processed_images = set()


while True:
    # 获取图片文件列表
    image_folder,Sn = find_latest_subfolder(base_path)
    if image_folder == None:
        continue
    current_images = sorted(glob.glob(os.path.join(image_folder, '*_F.JPG')))
    new_image = [img for img in current_images if img not in processed_images]
    if new_image:
        #通过type锁定upload.py，再未传输完所有识别图和Json文件时，不允许获取其他子文件夹的路径
        type_data = {'type':0}
        type_file_path = os.path.join(f'{image_folder}/first_json', 'type.json')
        with open(type_file_path, 'w') as f:  
            json.dump(type_data, f)  
        print("图片正在处理")
        for image_file in new_image:
            start_time = time.time()  # 记录开始时间
            # 读取图像
            filename_F = os.path.basename(image_file)
            # 去掉后缀 '_F' 并提取前缀部分
            prefix = filename_F.rsplit('_F', 1)[0]
            # 获取图片id
            id = prefix[-4:]
            print(f"正在处理文件的前缀: {prefix}")
            image=cv2.imdecode(np.fromfile(image_file,dtype=np.uint8),cv2.IMREAD_COLOR)
            lat, lon, alt = getGPS.getgps(image_file)

            # 根据经度更新(原点、定位共用部分)ENU_O_epsg_id.json，并更新transform对象，该部分仅会被执行一次
            if epsg_flag_1 == 0 :
                update_epsg_id.get_transition_Proj(float(lon))
                getposition.update_gussian_epsgid()
                epsg_flag_1 = 1

            filename = os.path.basename(image_file)
            uav_height, uav_angle, img_width, img_height, focal_length, img_type, camera_model, a = get_attribute.get_attribute(
                image_file)
            
            # 在模型设计上，每张图片中，目标高度是一致的
            target_altitude = alt - uav_height

            GSD = get_GSD(uav_height, focal_length, a)
            #print(f"GSD: {GSD}cm")
            # 获取原始图像的分辨率和像素总数
            height, width, _ = image.shape
            total_pixels = height * width
            image_area = get_image_area(height, width, GSD)
            pixel_area = image_area / total_pixels
            default_data = {
                "uavSn": Sn,
                "lat": lat,
                "lng": lon,
                "alt": alt,
                "yaw": 0,
                "photoId": id,
                "data": []
            }

            # 创建一个空列表，用于存储每个空斑的信息
            spots_data = []
            # 将图像转换为HSV颜色空间
            hsv_image = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)

            lower_color = np.array([90, 50, 50])  # 例如，蓝色的下限
            upper_color = np.array([130, 255, 255])

            # 根据阈值创建掩码
            mask = cv2.inRange(hsv_image, lower_color, upper_color)

            # 对掩码进行膨胀和腐蚀操作，以填补空洞
            kernel_size = 10  # 定义膨胀和腐蚀操作的核大小
            iterations = 3  # 定义膨胀和腐蚀操作的迭代次数
            kernel = np.ones((kernel_size, kernel_size), np.uint8)
            mask = cv2.dilate(mask, kernel, iterations=iterations)
            mask = cv2.erode(mask, kernel, iterations=iterations)

            # 寻找膨胀后的图像中的轮廓
            contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

            # 计算每个封闭区域内的所有像素总数，并统计所有封闭区域的像素总数和实际面积
            total_contour_pixels = 0
            total_contour_area = 0
            mid_time = time.time()
            for i, contour in enumerate(contours):
                # 在轮廓内创建一个掩码
                contour_mask = np.zeros_like(mask)
                cv2.drawContours(contour_mask, [contour], 0, 255, -1)
                # 计算轮廓内的像素总数
                contour_pixels = np.sum(contour_mask == 255)
                # 计算轮廓内的实际面积
                contour_area = pixel_area * contour_pixels
                total_contour_pixels += contour_pixels
                total_contour_area += contour_area
            filter_image = np.zeros_like(image)
            # 根据轮廓的面积来决定是否保留轮廓
            filtered_contours = []  # 创建一个空列表，用于存储筛选后的轮廓

            for i, contour in enumerate(contours):
                contour_mask = np.zeros_like(mask)
                cv2.drawContours(contour_mask, [contour], 0, 255, -1)
                contour_pixels = np.sum(contour_mask == 255)
                contour_area = pixel_area * contour_pixels
                if contour_area >= 0.6:
                    filtered_contours.append(contour)  # 将满足条件的轮廓添加到列表中
                    cv2.drawContours(filter_image, [contour], -1, (255, 255, 255), thickness=cv2.FILLED)
            fitted_curves = [fit_curve(contour) for contour in filtered_contours]

            # filtered_contours 现在包含了筛选完成的轮廓
            image_center_x = width // 2
            image_center_y = height // 2
            filtered_contours.sort(key=lambda c: cv2.moments(c)["m10"] / cv2.moments(c)["m00"])
            result_original = image.copy()
            mid_end_time = time.time()

            if not filtered_contours:
                spot_info1 = {
                    "index": -1,
                    "latitude": -1,
                    "longitude": -1,
                    "altitude": -1,
                    "level": 0,
                    "square": -1,
                    "seed number": 0,
                }
                spots_data.append(spot_info1)
            else:
                for i, contour in enumerate(filtered_contours):
                    # 计算轮廓的质心
                    M = cv2.moments(contour)
                    cX = int(M["m10"] / M["m00"])
                    cY = int(M["m01"] / M["m00"])
                    cv2.circle(result_original, (cX, cY), 5, (0, 0, 255), -1)
                    text = f"{i + 1}"
                    cv2.putText(result_original, text, (cX, cY),
                                cv2.FONT_HERSHEY_SIMPLEX, 2, (255, 0, 0), 2)
                    pix_distance, pix_angle = getdistance.get_dis_and_ang(cX, cY, width, height)
                    # 将中心点坐标相对于图像中心点重新计算
                    # 以下这行代码在132行已执行，重复执行无意义
                    # uav_height, uav_angle, img_width, img_height, focal_length, img_type, camera_model, a = get_attribute.get_attribute(image_file)
                    bearing_true = pix_angle + uav_angle
                    if bearing_true >= 360:
                        bearing_true = bearing_true - 360
                    realdis = pix_distance * GSD / 100
                    # 将中心点坐标相对于图像中心点重新计算
                    cX -= image_center_x
                    if cY > image_center_y:  # 如果质心在图像的下半部分
                        cY = -(cY - image_center_y)  # 将 y 坐标设为负值
                    else:  # 如果质心在图像的上半部分
                        cY = image_center_y - cY  # 将 y 坐标设为正值
                    cX_m = cX * GSD / 100  # 将GSD从厘米转换为米
                    cY_m = cY * GSD / 100

                    # 从exif获取无人机经纬度
                    # 以下代码在123行已执行，重复执行无意义
                    # lat, lon, alt = getGPS.getgps(image_file)
                    # 通过真实距离和方位角计算目标的GPS位置
                    target_longitude, target_latitude = getposition.get_Position(lat, lon, realdis, bearing_true)
                    # 更新目标位置的大地高
                    # 以下这行代码可放在开头仅被执行一次
                    # target_altitude = alt - uav_height
                    # 计算轮廓面积
                    contour_mask = np.zeros_like(mask)
                    cv2.drawContours(contour_mask, [contour], 0, 255, -1)
                    contour_pixels = np.sum(contour_mask == 255)
                    contour_area = pixel_area * contour_pixels
                    spot_info1 = {
                        "index": i + 1,
                        "latitude": target_latitude,
                        "longitude": target_longitude,
                        "altitude": target_altitude,
                        "level": 0,
                        "square": contour_area,
                        "seed number": 0,
                    }

                    # 将当前空斑的信息添加到列表中
                    spots_data.append(spot_info1)
                    cY_abs = abs(cY)
                    # 在filter_image上标记中心点为红色


            default_data["data"] = spots_data

            # 指定要保存的 JSON 文件路径
            # 假设您希望将 JSON 文件放入的文件夹名为 folder_name
            json_folder = f'{image_folder}/first_json(原来)'  # 指定的文件夹名

            # 确保文件夹存在，如果不存在则创建
            if not os.path.exists(json_folder):
                os.makedirs(json_folder)

            # 构建完整的 JSON 文件路径
            json_file_path = os.path.join(json_folder, f"{prefix}_F.json")

            # 将整个字典写入 JSON 文件中
            with open(json_file_path, "w") as json_file:
                json.dump(default_data, json_file, indent=4)

            print("JSON 1文件已生成:", json_file_path)


            for curve_points in fitted_curves:
                curve_points = np.array(curve_points, dtype=np.int32)
                cv2.polylines(result_original, [curve_points], isClosed=False, color=(0, 0, 255), thickness=2)

            # 显示融合后的轮廓图像
            image_file_path = os.path.join(json_folder, f"{prefix}_F.JPG")

            # 将图像保存到指定的文件夹中
            cv2.imencode('.JPG',result_original)[1].tofile(image_file_path)
            end_time = time.time()  # 记录结束时间
            print("插值耗时时间计算:",mid_end_time - mid_time)
            processing_time = end_time - start_time  # 计算处理时间
            total_time = total_time + processing_time
            print("图片文件已保存:", image_file_path)
            print("处理时间: {:.2f} 秒".format(processing_time))
            processed_images.add(image_file)
    else:
        print("没有新图片输入，等待中...")
        print("总时间:",total_time)
        #表明upload.py文件可以去寻找其他子文件夹了
        type_data = {'type':1}
        type_file_path = os.path.join(f'{image_folder}/first_json', 'type.json')
        with open(type_file_path, 'w') as f:  
            json.dump(type_data, f)  

        time.sleep(1)  # 等待一段时间后再次检查文件夹中是否有新的图片加入

