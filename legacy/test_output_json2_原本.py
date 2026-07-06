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
    

def process_images(input_folder, output_folder):
# 获取图片文件列表
    image_folder = input_folder
    processed_images = set()
    current_images = sorted(glob.glob(os.path.join(image_folder, '*_F.JPG')))
    new_image = [img for img in current_images if img not in processed_images]

    if new_image:
        print("图片正在处理")
        for image_file in new_image:
            # 读取图像
            filename_F = os.path.basename(image_file)
            # 去掉后缀 '_F' 并提取前缀部分
            prefix = filename_F.rsplit('_F', 1)[0]
            print(f"正在处理文件的前缀: {prefix}")
            # 获取图片id
            id = prefix[-4:]
            # tif_file = os.path.join(image_folder, f"{prefix}_MS_NIR.TIF")
            image=cv2.imdecode(np.fromfile(image_file,dtype=np.uint8),cv2.IMREAD_COLOR)
            lat, lon, alt = getGPS.getgps(image_file)
            uav_height, uav_angle, img_width, img_height, focal_length, img_type, camera_model, a = get_attribute.get_attribute(
                image_file)
            filename = os.path.basename(image_file)
            GSD = get_GSD(uav_height, focal_length, a)
            print(f"GSD: {GSD}cm")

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

                #print(f"Gap {i + 1}: {contour_pixels} pixels；{contour_area:.2f} ㎡")

            # 输出原始图像的分辨率和像素总数
            #print(f"原图分辨率: {width}x{height}")
            #print(f"原图像素总数: {total_pixels}")
            #print(f"图片实际占地面积: {image_area} ㎡")
            #print(f"单个像素占地面积: {pixel_area} ㎡")

            # 输出所有封闭区域内的像素总数和与原图像总像素的比值
            #print(f"空斑像素总数: {total_contour_pixels}")
            #print(f"空斑占比: {(total_contour_pixels / total_pixels) * 100}%")

            # 输出所有封闭区域的实际面积总和
            #print(f"空斑总面积: {total_contour_area} ㎡")
            #print(f"空斑面积占比: {(total_contour_area / image_area) * 100}%")

            # 创建一个空白图像，与原始图像大小一致
            filter_image = np.zeros_like(image)

            # 根据轮廓的面积来决定是否保留轮廓
            filtered_contours = []  # 创建一个空列表，用于存储筛选后的轮廓

            for i, contour in enumerate(contours):
                contour_mask = np.zeros_like(mask)
                cv2.drawContours(contour_mask, [contour], 0, 255, -1)
                contour_pixels = cv2.contourArea(contour)
                contour_area = pixel_area * contour_pixels
                if contour_area >= 0.6:
                    filtered_contours.append(contour)  # 将满足条件的轮廓添加到列表中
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
            # 初始化已计算的最小距离对集合
            computed_distances = set()

            for i, contour1 in enumerate(filtered_contours):
                for j, contour2 in enumerate(filtered_contours):
                    if i != j and (j, i) not in computed_distances:  # 跳过相同的轮廓和已计算的距离
                        min_distance = min_distance_between_contours(contour1, contour2) * GSD / 100
                        min_distances_matrix[i][j] = min_distance
                        #print(f"空斑 {i + 1} 和 空斑 {j + 1}的最近距离为: {min_distance}m")
                        # 将已计算的距离添加到集合中
                        computed_distances.add((i, j))
            contour_sets = []  # 用于存储轮廓的集合
            for i, contour1 in enumerate(filtered_contours):
                # 判断当前轮廓是否已被归为某个集合
                contour_in_set = False
                for contour_set in contour_sets:
                    for contour2 in contour_set:
                        if min_distance_between_contours(contour1, contour2) * GSD / 100 <= 3.5:
                            contour_set.append(contour1)
                            contour_in_set = True
                            break
                # 如果当前轮廓不属于任何已有的集合，则创建一个新的集合并添加该轮廓
                if not contour_in_set:
                    contour_sets.append([contour1])
                    # 在原始图像和分割后的图像上绘制轮廓
            # 遍历轮廓集合，计算每个集合内所有轮廓的总面积和对应外接多边形的面积，计算比率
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
                    lat, lon, alt = getGPS.getgps(image_file)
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
                        uav_height, uav_angle, img_width, img_height, focal_length, img_type, camera_model, a = get_attribute.get_attribute(
                            image_file)
                        bearing_true = pix_angle_gap + uav_angle
                        if bearing_true >= 360:
                            bearing_true = bearing_true - 360
                        realdis_gap = pix_distance_gap * GSD / 100
                        getposition.update_gussian_epsgid()
                        # 从exif获取无人机经纬度
                        lat, lon, alt = getGPS.getgps(image_file)
                        # 获取图片的各项数据(待修改成全从exif中获取)
                        # 合成真方位角(最大值不超过360°)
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
                        uav_height, uav_angle, img_width, img_height, focal_length, img_type, camera_model, a = get_attribute.get_attribute(
                            image_file)
                        bearing_true = pix_angle_area + uav_angle
                        if bearing_true >= 360:
                            bearing_true = bearing_true - 360
                        realdis_area = pix_distance_area * GSD / 100
                        getposition.update_gussian_epsgid()
                        # 从exif获取无人机经纬度
                        lat, lon, alt = getGPS.getgps(image_file)
                        # 获取图片的各项数据(待修改成全从exif中获取)
                        # 合成真方位角(最大值不超过360°)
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

            print("JSON 2文件已生成:", json_file_path)
            processed_images.add(image_file)

start_time = time.time()
input_folder = r'F:\草地demo\主要方案\大疆巡检机-2024.06.12.15.52-192.168.199.186'
output_folder = r'F:\草地demo\主要方案\大疆巡检机-2024.06.12.15.52-192.168.199.186\second_json'
process_images(input_folder, output_folder)
end_time = time.time()
print("处理时间为：", end_time - start_time)