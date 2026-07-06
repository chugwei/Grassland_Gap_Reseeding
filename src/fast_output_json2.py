import cv2
import numpy as np
import math
import getdistance
import get_attribute
import getGPS
import getposition
import json
import glob
import os
import time


# 更新ENU_O_epsg_id
epsg_flag_2 = 0 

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

def crop_image(image, top_left, bottom_right):
    return image[top_left[1]:bottom_right[1], top_left[0]:bottom_right[0]]

def file_process_images(input_folder, output_folder):

    global epsg_flag_2
# 更新transform对象，该部分仅会被执行一次
    if epsg_flag_2 == 0:
        getposition.update_gussian_epsgid()
    epsg_flag_2 = 1

# 获取图片文件列表
    image_folder = input_folder
    processed_images = set()
    current_images = sorted(glob.glob(os.path.join(image_folder, f'*_{file_image_type}.JPG')))
    new_image = [img for img in current_images if img not in processed_images]

    if new_image:
        print("图片正在处理")
        for image_file in new_image:
            start_1pic_time_time = time.time()
            # 读取图像
            filename_F = os.path.basename(image_file)
            # 去掉后缀 '_F' 并提取前缀部分
            prefix = filename_F.rsplit(f'_{file_image_type}', 1)[0]#_F
            print(f"正在处理文件的前缀: {prefix}")
            # 获取图片id
            id = prefix[-4:]
        
            image=cv2.imdecode(np.fromfile(image_file,dtype=np.uint8),cv2.IMREAD_COLOR)
            lat, lon, alt = getGPS.getgps(image_file)
            uav_height, uav_angle, img_width, img_height, focal_length, img_type, camera_model, a = get_attribute.get_attribute(
                image_file)
            GSD = get_GSD(uav_height, focal_length, a)

            # 获取原始图像的分辨率和像素总数
            height, width, _ = image.shape
            total_pixels = height * width
            image_area = get_image_area(height, width, GSD)
            pixel_area = image_area / total_pixels
            default_data = {
                "pic_centre_lat": lat,
                "pic_centre_lng": lon,
                "pic_centre_alt": alt,
                "pic_uav_angle": uav_angle,
                "pic_Id": id,
                "gap": [],
                "area": [],
            }
            # 将图像转换为HSV颜色空间
            hsv_image = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)

            # 根据阈值创建掩码
            mask = cv2.inRange(hsv_image, file_lower_color, file_upper_color)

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
            
            
            filtered_contours = []  # 创建一个空列表，用于存储筛选后的轮廓

            for contour in contours:
                contour_pixels = cv2.contourArea(contour)
                contour_area = pixel_area * contour_pixels
                if contour_area >= 0.6:
                    filtered_contours.append(contour)  # 将满足条件的轮廓添加到列表中
                    total_contour_pixels += contour_pixels
                    total_contour_area += contour_area

            # 创建一个空白图像，与原始图像大小一致
            filter_image = np.zeros_like(image)
            # 对筛选后的轮廓进行处理
            for contour in filtered_contours:
                cv2.drawContours(filter_image, [contour], -1, (255, 255, 255), thickness=cv2.FILLED)

            filter_gray = cv2.cvtColor(filter_image, cv2.COLOR_BGR2GRAY)
            # 使用 Canny 边缘检测算法找到黑白分界线
            edges = cv2.Canny(filter_gray, 30, 150)
            kernel_size = 3
            kernel = np.ones((kernel_size, kernel_size), np.uint8)
            dilated_edges = cv2.dilate(edges, kernel, iterations=1)
            # 在黑白图像上绘制边界
            result_with_edges = cv2.cvtColor(filter_gray, cv2.COLOR_GRAY2BGR)  # 将灰度图像转换为 BGR 格式
            result_with_edges[dilated_edges != 0] = [0, 255, 255]  # 在边缘位置绘制黄色线条
            # 创建一个与原始图像大小相同的空白图像
            boundary_image = np.zeros((height, width), dtype=np.uint8)
            # 在空白图像上绘制加粗后的边界
            boundary_image[dilated_edges != 0] = 255  # 在加粗后的边缘位置绘制白色线条
            image[boundary_image == 255] = [0, 0, 255]
            # filtered_contours 现在包含了筛选完成的轮廓
            image_center_x = width // 2
            image_center_y = height // 2
            filtered_contours.sort(key=lambda c: cv2.moments(c)["m10"] / cv2.moments(c)["m00"])

            num_contours = len(filtered_contours)
            min_distances_matrix = np.zeros((num_contours, num_contours))
            # 使用 NumPy 数组来存储轮廓点以加速距离计算
            contour_points = [np.array(contour).reshape(-1, 2) for contour in filtered_contours]

            num_contours = len(filtered_contours)
            min_distances_matrix = np.full((num_contours, num_contours), np.inf)

            for i in range(num_contours):
                for j in range(i + 1, num_contours):
                    dist_matrix = np.linalg.norm(contour_points[i][:, None] - contour_points[j], axis=2)
                    min_distance = np.min(dist_matrix) * GSD / 100
                    min_distances_matrix[i, j] = min_distance
                    min_distances_matrix[j, i] = min_distance

            contour_sets = []  # 用于存储轮廓的集合
            for i, contour1 in enumerate(filtered_contours):
                contour_in_set = False
                for contour_set in contour_sets:
                    for contour2 in contour_set:
                        dist_matrix = np.linalg.norm(np.array(contour1).reshape(-1, 2)[:, None] - np.array(contour2).reshape(-1, 2), axis=2)
                        min_distance = np.min(dist_matrix) * GSD / 100
                        if min_distance <= 0.5:
                            contour_set.append(contour1)
                            contour_in_set = True
                            break
                if not contour_in_set:
                    contour_sets.append([contour1])

            counter1 = 1
            counter2 = 1
            spots_data1 = []
            spots_data2 = []
            if not filtered_contours:
                spot_info1 = {
                    "index": -1,
                    "edge_point_for_gap_pic_center": [],
                    "edge_point_for_gap_center": [],
                    "square": -1,
                }
                spots_data1.append(spot_info1)
                spot_info2 = {
                    "index": -1,
                    "edge_point_for_area_pic_center": [],
                    "edge_point_for_area_center": [],
                    "gap_rate": -1,
                }
                spots_data2.append(spot_info2)
            else:
                for contour_set in contour_sets:
                    approx_set = []  # 用于存储当前集合中所有轮廓的近似轮廓
                    for contour in contour_set:
                        contour_mask = np.zeros_like(mask)
                        cv2.drawContours(contour_mask, [contour], 0, 255, -1)
                        contour_pixels = np.sum(contour_mask == 255)
                        contour_area = pixel_area * contour_pixels
                        M_gap = cv2.moments(contour)
                        cX_gap = int(M_gap["m10"] / M_gap["m00"])
                        cY_gap = int(M_gap["m01"] / M_gap["m00"])
                        pix_distance_gap, pix_angle_gap = getdistance.get_dis_and_ang(cX_gap, cY_gap, width, height)
                        # 将中心点坐标相对于图像中心点重新计算
                        bearing_true = pix_angle_gap + uav_angle
                        if bearing_true >= 360:
                            bearing_true = bearing_true - 360
                        realdis_gap = pix_distance_gap * GSD / 100
                        # 通过真实距离和方位角计算目标的GPS位置
                        target_longitude_gap, target_latitude_gap = getposition.get_Position(lat, lon, realdis_gap, bearing_true)
                        spot_info1 = {
                            "index": counter1,
                            "latitude": target_latitude_gap,
                            "longitude": target_longitude_gap,
                            "edge_point_for_gap_center": [],
                            "edge_point_for_gap_pic_center": [],
                            "square": contour_area,

                        }
                        epsilon = 0.01 * cv2.arcLength(contour, True)
                        approx = cv2.approxPolyDP(contour, epsilon, True)
                        image_center_x = width // 2
                        image_center_y = height // 2
                        edge_points_for_gap_center = []
                        edge_points_for_gap_pic_center = []
                        for point in approx:
                            x, y = point[0]
                            relative_x_for_gap_center = x - cX_gap
                            relative_y_for_gap_center = - (y - cY_gap)
                            relative_x_for_gap_pic_center = x - image_center_x
                            relative_y_for_gap_pic_center = - (y - image_center_y)
                            edge_point_x_for_gap_center = relative_x_for_gap_center * GSD / 100
                            edge_point_y_for_gap_center = relative_y_for_gap_center * GSD / 100
                            edge_point_x_for_gap_pic_center = relative_x_for_gap_pic_center * GSD / 100
                            edge_point_y_for_gap_pic_center = relative_y_for_gap_pic_center * GSD / 100
                            #print(f"({edge_point_x}, {edge_point_y})")
                            edge_points_for_gap_center.append([edge_point_x_for_gap_center, edge_point_y_for_gap_center])
                            edge_points_for_gap_pic_center.append([edge_point_x_for_gap_pic_center, edge_point_y_for_gap_pic_center])
                        spot_info1["edge_point_for_gap_center"] = edge_points_for_gap_center
                        spot_info1["edge_point_for_gap_pic_center"] = edge_points_for_gap_pic_center
                        spots_data1.append(spot_info1)
                        approx_set.append(approx)
                        cv2.drawContours(filter_image, [approx], -1, (0, 255, 0), 2)
                        counter1 += 1
                        # 将当前集合中所有轮廓的近似轮廓堆叠成一个数组
                    merged_contour = np.vstack(approx_set)
                    # 计算凸包
                    hull = cv2.convexHull(merged_contour)
                    # 计算凸包的面积
                    hull_area = cv2.contourArea(hull)
                    # 计算集合内所有轮廓的总面积
                    total_contour_set_area = sum(cv2.contourArea(approx) for approx in approx_set)
                    # 计算比率
                    if hull_area <= 0:
                        pass
                    else:
                        ratio = (total_contour_set_area / hull_area) * 100
                        #print(
                        #f"补播区域{counter2}空斑面积: {total_contour_set_area * pixel_area}㎡ , 补播区域面{counter2}积: {hull_area * pixel_area}㎡")
                    # 绘制凸包
                        M_area = cv2.moments(hull)
                        cX_area = int(M_area["m10"] / M_area["m00"])
                        cY_area = int(M_area["m01"] / M_area["m00"])
                        pix_distance_area, pix_angle_area = getdistance.get_dis_and_ang(cX_area, cY_area, width, height)
                        # 将中心点坐标相对于图像中心点重新计算
                        bearing_true = pix_angle_area + uav_angle
                        if bearing_true >= 360:
                            bearing_true = bearing_true - 360
                        realdis_area = pix_distance_area * GSD / 100
                        # 通过真实距离和方位角计算目标的GPS位置
                        target_longitude_area, target_latitude_area = getposition.get_Position(lat, lon, realdis_area,
                                                                                                bearing_true)
                        spot_info2 = {
                            "index": counter2,
                            "latitude": target_latitude_area,
                            "longitude": target_longitude_area,
                            "edge_point_for_area_center": [],
                            "edge_point_for_area_pic_center": [],
                            "gap_rate": ratio,
                        }
                        edge_points_for_area_center = []
                        edge_points_for_area_pic_center = []
                        for point in hull.squeeze():
                            x, y = point
                            relative_x_for_area_center = x - cX_area
                            relative_y_for_area_center = - (y - cY_area)
                            relative_x_for_area_pic_center = x - image_center_x
                            relative_y_for_area_pic_center = - (y - image_center_y)
                            edge_point_x_for_area_center = relative_x_for_area_center * GSD / 100
                            edge_point_y_for_area_center = relative_y_for_area_center * GSD / 100
                            edge_point_x_for_area_pic_center = relative_x_for_area_pic_center * GSD / 100
                            edge_point_y_for_area_pic_center = relative_y_for_area_pic_center * GSD / 100
                            # print(f"({edge_point_x}, {edge_point_y})")
                            edge_points_for_area_center.append(
                                [edge_point_x_for_area_center, edge_point_y_for_area_center])
                            edge_points_for_area_pic_center.append(
                                [edge_point_x_for_area_pic_center, edge_point_y_for_area_pic_center])
                        spot_info2["edge_point_for_area_center"] = edge_points_for_area_center
                        spot_info2["edge_point_for_area_pic_center"] = edge_points_for_area_pic_center
                        spots_data2.append(spot_info2)
                        counter2 += 1
            default_data["gap"] = spots_data1
            default_data["area"] = spots_data2
            json_folder = output_folder  # 指定新的文件夹名
            if not os.path.exists(json_folder):
                os.makedirs(json_folder)

            # 构建完整的 JSON 文件路径
            json_file_path = os.path.join(json_folder, f"{prefix}_F_2.json")

            # 将整个字典写入 JSON 文件中
            with open(json_file_path, "w") as json_file:
                json.dump(default_data, json_file, indent=4, separators=(',', ':'))

            # print("JSON 2文件已生成:", json_file_path)
            processed_images.add(image_file)
            end_1pic_time_time = time.time()
            print("处理一张图片需要时间",end_1pic_time_time - start_1pic_time_time)
    

#*********************************************************************************************************************************************************************************#
# 函数功能：通过颜色阈值，对NDVI指数图中的非植被进行识别，并提取位置、面积等信息
# 函数输入：NDVI指数图
# 函数输出： 空斑的位置、面积等信息（json2）
#*********************************************************************************************************************************************************************************#
def single_process_image(image_file,output_folder):
    # 读取图像
    filename_F = os.path.basename(image_file)
    # 去掉后缀 '_F' 并提取前缀部分
    prefix = filename_F.rsplit(f'_{single_iamge_type}', 1)[0]
    # 获取图片id
    id = prefix[-4:]

    image=cv2.imdecode(np.fromfile(image_file,dtype=np.uint8),cv2.IMREAD_COLOR)
    lat, lon, alt = getGPS.getgps(image_file)
    uav_height, uav_angle, img_width, img_height, focal_length, img_type, camera_model, a = get_attribute.get_attribute(
        image_file)
    GSD = get_GSD(uav_height, focal_length, a)

    # 获取原始图像的分辨率和像素总数
    height, width, _ = image.shape

    # 计算裁剪区域的坐标
    top_left = (width // 4, 0)
    bottom_right = (width * 3 // 4, height)
    # 裁剪图像
    image = crop_image(image, top_left, bottom_right)
    height, width, _ = image.shape
    total_pixels = height * width
    image_area = get_image_area(height, width, GSD)
    pixel_area = image_area / total_pixels
    default_data = {
        "pic_centre_lat": lat,
        "pic_centre_lng": lon,
        "pic_centre_alt": alt,
        "pic_uav_angle": uav_angle,
        "pic_Id": id,
        "gap": [],
        "area": [],
    }
    # 将图像转换为HSV颜色空间
    hsv_image = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)

    # 根据阈值创建掩码
    mask = cv2.inRange(hsv_image, single_lower_color, single_upper_color)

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
    
    filtered_contours = []  # 创建一个空列表，用于存储筛选后的轮廓

    for contour in contours:
        contour_pixels = cv2.contourArea(contour)
        contour_area = pixel_area * contour_pixels
        if contour_area >= 0.6:
            filtered_contours.append(contour)  # 将满足条件的轮廓添加到列表中
            total_contour_pixels += contour_pixels
            total_contour_area += contour_area

    # 创建一个空白图像，与原始图像大小一致
    filter_image = np.zeros_like(image)
    # 对筛选后的轮廓进行处理
    for contour in filtered_contours:
        cv2.drawContours(filter_image, [contour], -1, (255, 255, 255), thickness=cv2.FILLED)

    filter_gray = cv2.cvtColor(filter_image, cv2.COLOR_BGR2GRAY)
    # 使用 Canny 边缘检测算法找到黑白分界线
    edges = cv2.Canny(filter_gray, 30, 150)
    kernel_size = 3
    kernel = np.ones((kernel_size, kernel_size), np.uint8)
    dilated_edges = cv2.dilate(edges, kernel, iterations=1)
    # 在黑白图像上绘制边界
    result_with_edges = cv2.cvtColor(filter_gray, cv2.COLOR_GRAY2BGR)  # 将灰度图像转换为 BGR 格式
    result_with_edges[dilated_edges != 0] = [0, 255, 255]  # 在边缘位置绘制黄色线条
    # 创建一个与原始图像大小相同的空白图像
    boundary_image = np.zeros((height, width), dtype=np.uint8)
    # 在空白图像上绘制加粗后的边界
    boundary_image[dilated_edges != 0] = 255  # 在加粗后的边缘位置绘制白色线条
    image[boundary_image == 255] = [0, 0, 255]
    # filtered_contours 现在包含了筛选完成的轮廓
    image_center_x = width // 2
    image_center_y = height // 2
    filtered_contours.sort(key=lambda c: cv2.moments(c)["m10"] / cv2.moments(c)["m00"])

    num_contours = len(filtered_contours)
    min_distances_matrix = np.zeros((num_contours, num_contours))
    # 使用 NumPy 数组来存储轮廓点以加速距离计算
    contour_points = [np.array(contour).reshape(-1, 2) for contour in filtered_contours]

    num_contours = len(filtered_contours)
    min_distances_matrix = np.full((num_contours, num_contours), np.inf)

    for i in range(num_contours):
        for j in range(i + 1, num_contours):
            dist_matrix = np.linalg.norm(contour_points[i][:, None] - contour_points[j], axis=2)
            min_distance = np.min(dist_matrix) * GSD / 100
            min_distances_matrix[i, j] = min_distance
            min_distances_matrix[j, i] = min_distance

    contour_sets = []  # 用于存储轮廓的集合
    for i, contour1 in enumerate(filtered_contours):
        contour_in_set = False
        for contour_set in contour_sets:
            for contour2 in contour_set:
                dist_matrix = np.linalg.norm(np.array(contour1).reshape(-1, 2)[:, None] - np.array(contour2).reshape(-1, 2), axis=2)
                min_distance = np.min(dist_matrix) * GSD / 100
                if min_distance <= 1.5:
                    contour_set.append(contour1)
                    contour_in_set = True
                    break
        if not contour_in_set:
            contour_sets.append([contour1])

    counter1 = 1
    counter2 = 1
    spots_data1 = []
    spots_data2 = []
    if not filtered_contours:
        spot_info1 = {
            "index": -1,
            "edge_point_for_gap_pic_center": [],
            "edge_point_for_gap_center": [],
            "square": -1,
        }
        spots_data1.append(spot_info1)
        spot_info2 = {
            "index": -1,
            "edge_point_for_area_pic_center": [],
            "edge_point_for_area_center": [],
            "gap_rate": -1,
        }
        spots_data2.append(spot_info2)
    else:
        for contour_set in contour_sets:
            approx_set = []  # 用于存储当前集合中所有轮廓的近似轮廓
            for contour in contour_set:
                contour_mask = np.zeros_like(mask)
                cv2.drawContours(contour_mask, [contour], 0, 255, -1)
                contour_pixels = np.sum(contour_mask == 255)
                contour_area = pixel_area * contour_pixels
                M_gap = cv2.moments(contour)
                cX_gap = int(M_gap["m10"] / M_gap["m00"])
                cY_gap = int(M_gap["m01"] / M_gap["m00"])
                pix_distance_gap, pix_angle_gap = getdistance.get_dis_and_ang(cX_gap, cY_gap, width, height)
                # 将中心点坐标相对于图像中心点重新计算
                bearing_true = pix_angle_gap + uav_angle
                if bearing_true >= 360:
                    bearing_true = bearing_true - 360
                realdis_gap = pix_distance_gap * GSD / 100
                # 通过真实距离和方位角计算目标的GPS位置
                target_longitude_gap, target_latitude_gap = getposition.get_Position(lat, lon, realdis_gap, bearing_true)
                spot_info1 = {
                    "index": counter1,
                    "latitude": target_latitude_gap,
                    "longitude": target_longitude_gap,
                    "edge_point_for_gap_center": [],
                    "edge_point_for_gap_pic_center": [],
                    "square": contour_area,

                }
                epsilon = 0.01 * cv2.arcLength(contour, True)
                approx = cv2.approxPolyDP(contour, epsilon, True)
                image_center_x = width // 2
                image_center_y = height // 2
                edge_points_for_gap_center = []
                edge_points_for_gap_pic_center = []
                for point in approx:
                    x, y = point[0]
                    relative_x_for_gap_center = x - cX_gap
                    relative_y_for_gap_center = - (y - cY_gap)
                    relative_x_for_gap_pic_center = x - image_center_x
                    relative_y_for_gap_pic_center = - (y - image_center_y)
                    edge_point_x_for_gap_center = relative_x_for_gap_center * GSD / 100
                    edge_point_y_for_gap_center = relative_y_for_gap_center * GSD / 100
                    edge_point_x_for_gap_pic_center = relative_x_for_gap_pic_center * GSD / 100
                    edge_point_y_for_gap_pic_center = relative_y_for_gap_pic_center * GSD / 100
                    #print(f"({edge_point_x}, {edge_point_y})")
                    edge_points_for_gap_center.append([edge_point_x_for_gap_center, edge_point_y_for_gap_center])
                    edge_points_for_gap_pic_center.append([edge_point_x_for_gap_pic_center, edge_point_y_for_gap_pic_center])
                spot_info1["edge_point_for_gap_center"] = edge_points_for_gap_center
                spot_info1["edge_point_for_gap_pic_center"] = edge_points_for_gap_pic_center
                spots_data1.append(spot_info1)
                approx_set.append(approx)
                cv2.drawContours(filter_image, [approx], -1, (0, 255, 0), 2)
                counter1 += 1
                # 将当前集合中所有轮廓的近似轮廓堆叠成一个数组
            merged_contour = np.vstack(approx_set)
            # 计算凸包
            hull = cv2.convexHull(merged_contour)
            # 计算凸包的面积
            hull_area = cv2.contourArea(hull)
            # 计算集合内所有轮廓的总面积
            total_contour_set_area = sum(cv2.contourArea(approx) for approx in approx_set)
            # 计算比率
            if hull_area <= 0:
                pass
            else:
                ratio = (total_contour_set_area / hull_area) * 100
                #print(
                #f"补播区域{counter2}空斑面积: {total_contour_set_area * pixel_area}㎡ , 补播区域面{counter2}积: {hull_area * pixel_area}㎡")
            # 绘制凸包
                M_area = cv2.moments(hull)
                cX_area = int(M_area["m10"] / M_area["m00"])
                cY_area = int(M_area["m01"] / M_area["m00"])
                pix_distance_area, pix_angle_area = getdistance.get_dis_and_ang(cX_area, cY_area, width, height)
                # 将中心点坐标相对于图像中心点重新计算
                bearing_true = pix_angle_area + uav_angle
                if bearing_true >= 360:
                    bearing_true = bearing_true - 360
                realdis_area = pix_distance_area * GSD / 100
                # 通过真实距离和方位角计算目标的GPS位置
                target_longitude_area, target_latitude_area = getposition.get_Position(lat, lon, realdis_area,
                                                                                        bearing_true)
                spot_info2 = {
                    "index": counter2,
                    "latitude": target_latitude_area,
                    "longitude": target_longitude_area,
                    "edge_point_for_area_center": [],
                    "edge_point_for_area_pic_center": [],
                    "gap_rate": ratio,
                }
                edge_points_for_area_center = []
                edge_points_for_area_pic_center = []
                for point in hull.squeeze():
                    x, y = point
                    relative_x_for_area_center = x - cX_area
                    relative_y_for_area_center = - (y - cY_area)
                    relative_x_for_area_pic_center = x - image_center_x
                    relative_y_for_area_pic_center = - (y - image_center_y)
                    edge_point_x_for_area_center = relative_x_for_area_center * GSD / 100
                    edge_point_y_for_area_center = relative_y_for_area_center * GSD / 100
                    edge_point_x_for_area_pic_center = relative_x_for_area_pic_center * GSD / 100
                    edge_point_y_for_area_pic_center = relative_y_for_area_pic_center * GSD / 100
                    # print(f"({edge_point_x}, {edge_point_y})")
                    edge_points_for_area_center.append(
                        [edge_point_x_for_area_center, edge_point_y_for_area_center])
                    edge_points_for_area_pic_center.append(
                        [edge_point_x_for_area_pic_center, edge_point_y_for_area_pic_center])
                spot_info2["edge_point_for_area_center"] = edge_points_for_area_center
                spot_info2["edge_point_for_area_pic_center"] = edge_points_for_area_pic_center
                spots_data2.append(spot_info2)
                counter2 += 1
    default_data["gap"] = spots_data1
    default_data["area"] = spots_data2
    json_folder = f'{output_folder}\\second_json'  # JSON2存放路径
    if not os.path.exists(json_folder):
        os.makedirs(json_folder)

    # 构建完整的 JSON 文件路径
    json_file_path = os.path.join(json_folder, f"{prefix}_F_2.json")

    # 将整个字典写入 JSON 文件中
    with open(json_file_path, "w") as json_file:
        json.dump(default_data, json_file, indent=4, separators=(',', ':'))

    print("第4进程：JSON 2文件已生成:", json_file_path)

# start_time = time.time()
# input_folder = r'F:\草地demo\http server缓存5 可见光卡纸\192.168.8.5'
# output_folder = r'F:\草地demo\http server缓存5 可见光卡纸\192.168.8.5\second_json'
# file_process_images(input_folder, output_folder)
# end_time = time.time()
# print("处理时间为：", end_time - start_time)