import os
import json
from pyproj import Proj, transform
import numpy as np
import matplotlib.pyplot as plt
from pyproj import Transformer
from shapely.geometry import Polygon, Point, box
from shapely.ops import unary_union
import cv2
import time 
from scipy.spatial import KDTree

# 获取网格范围的函数
def get_grid_range(initial, grid_interval, range_size):
    start = initial - range_size / 2
    end = initial + range_size / 2
    return np.arange(start, end, grid_interval)

# 判断点是否在网格中的函数
def is_point_in_grid(x, y, grid_x, grid_y, grid_interval):
    return grid_x <= x < grid_x + grid_interval and grid_y <= y < grid_y + grid_interval

# 计算多边形面积的函数
def calculate_polygon_area(points):
    n = len(points)
    area = 0
    for i in range(n):
        x1, y1 = points[i]
        x2, y2 = points[(i + 1) % n]
        area += x1 * y2 - y1 * x2
    return abs(area) / 2

# 计算多边形周长的函数
def calculate_polygon_perimeter(points):
    n = len(points)
    perimeter = 0
    for i in range(n):
        x1, y1 = points[i]
        x2, y2 = points[(i + 1) % n]
        distance = np.sqrt((x2 - x1) ** 2 + (y2 - y1) ** 2)
        perimeter += distance
    return perimeter

# 计算两个特征向量之间相似度的函数
def calculate_similarity(feature_vector1, feature_vector2):
    return np.linalg.norm(np.array(feature_vector1) - np.array(feature_vector2))

# 定义Gap_Category类
class Gap_Category:
    def __init__(self):
        self.gap_feature_vectors = []
        self.gap_pic_center_points = []
        self.gap_edge_points_for_gap_center = []
        self.gap_rotated_points = []
        self.gap_rotated_angle = []
        self.gap_center = []
        self.dif = []
    def __len__(self):
        return len(self.gap_feature_vectors)

# 定义Area_Category类
class Area_Category:
    def __init__(self):
        self.area_feature_vectors = []
        self.area_pic_center_points = []
        self.area_edge_points_for_area_center = []
        self.area_rotated_points = []
        self.area_rotated_angle = []
        self.area_center = []
        self.dif = []
    def __len__(self):
        return len(self.area_feature_vectors)

# 绘制多边形的函数
def plot_polygon(ax, points, line_color, point_color, marker_size=1):
    points_closed = np.vstack([points, points[0]])
    ax.plot(points_closed[:, 0], points_closed[:, 1], color=line_color, linewidth=1)
    ax.plot(points[:, 0], points[:, 1], color=point_color, marker='o', markersize=marker_size)

# 旋转点的函数
def rotate_points(points, center_point, rotation_matrix):
    translated_points = points - center_point
    rotated_points = np.dot(rotation_matrix, translated_points.T).T
    rotated_points += center_point
    return rotated_points

#************************************************************************************************************************************************************************************#
# 函数功能：将json2文件融合得到最终区域的端点坐标和作业地块图
# 函数输入：json2文件
# 函数输出：最终补播区域的端点文件和作业地块图
#************************************************************************************************************************************************************************************#
def process_and_save(folder_path, output_folder, epsg_code, initial_longitude, initial_latitude):
    
    # 确保输出文件夹存在
    if not os.path.exists(output_folder):
        os.makedirs(output_folder)

    # 获取所有以_2.json结尾的文件
    json_files = sorted([f for f in os.listdir(folder_path) if f.endswith('_2.json')])
    transformer = Transformer.from_crs("EPSG:4326", epsg_code)

    # 将初始经纬度转换为平面坐标
    initial_x, initial_y = transformer.transform(initial_latitude, initial_longitude)
    grid_length = 25.82  # 网格长度
    grid_interval = grid_length  # 网格间隔
    range_size = 500  # 范围大小

    # 创建多个图形和坐标轴
    fig1, ax1 = plt.subplots(figsize=(6, 6))
    fig2, ax2 = plt.subplots(figsize=(6, 6))
    fig3, ax3 = plt.subplots(figsize=(6, 6))
    fig4, ax4 = plt.subplots(figsize=(6, 6))
    fig5, ax5 = plt.subplots(figsize=(6, 6))

    # 设置坐标轴的范围和网格线
    for ax in [ax1, ax2, ax3, ax4, ax5]:
        ax.set_xlim(initial_x - range_size / 2, initial_x + range_size / 2)
        ax.set_ylim(initial_y - range_size / 2, initial_y + range_size / 2)
        ax.axhline(initial_x, color='black', linewidth=0.8)
        ax.axvline(initial_y, color='black', linewidth=0.8)
        ax.set_xticks([])
        ax.set_yticks([])
        ax.spines['right'].set_visible(False)
        ax.spines['top'].set_visible(False)

    # 设置第5个图的网格线
    x_range = get_grid_range(initial_x, grid_interval, range_size)
    y_range = get_grid_range(initial_y, grid_interval, range_size)
    for x in x_range:
        ax5.axvline(x, color='gray', linestyle='--', linewidth=0.5)
    for y in y_range:
        ax5.axhline(y, color='gray', linestyle='--', linewidth=0.5)

    # 初始化gap和area的类别列表
    gap_categories = []
    area_categories = []
    max_index = 0

    # 遍历所有json文件
    for json_file in json_files:
        file_path = os.path.join(folder_path, json_file)
        with open(file_path, 'r') as file:
            data = json.load(file)

        # 获取最大索引值

        gap_max_index = max(max_index, max(gap_item.get('index', -1) for gap_item in data.get('gap', [])))
        # area_max_index = max(max_index, max(gap_item.get('index', -1) for gap_item in data.get('area', [])))
        if gap_max_index == 0 :
            continue

        # 获取中心点和旋转矩阵
        gap_pic_center_lat = data.get('pic_centre_lat', 0)
        gap_pic_center_lng = data.get('pic_centre_lng', 0)
        area_pic_center_lat = data.get('pic_centre_lat', 0)
        area_pic_center_lng = data.get('pic_centre_lng', 0)
        pic_uav_angle = data.get('pic_uav_angle', 0)
        angle_rad = np.deg2rad(pic_uav_angle)
        rotation_matrix = np.array([
            [np.cos(angle_rad), np.sin(angle_rad)],
            [-np.sin(angle_rad), np.cos(angle_rad)]
        ])

        # 转换中心点坐标
        gap_pic_center_x, gap_pic_center_y = transformer.transform(gap_pic_center_lat, gap_pic_center_lng)
        gap_transformed_pic_center_points = (gap_pic_center_x, gap_pic_center_y)
        area_pic_center_x, area_pic_center_y = transformer.transform(area_pic_center_lat, area_pic_center_lng)
        area_transformed_pic_center_points = (area_pic_center_x, area_pic_center_y)

        # 处理gap项目
        for gap_item in data.get('gap', []):
            gap_edge_points_for_pic_center = gap_item['edge_point_for_gap_pic_center']
            gap_edge_points_for_gap_center = gap_item['edge_point_for_gap_center']
            gap_center_lat = gap_item['latitude']
            gap_center_lng = gap_item['longitude']
            gap_transformed_points_for_pic_center = [(gap_pic_center_x + point[0], gap_pic_center_y + point[1]) for point in gap_edge_points_for_pic_center]
            gap_center_x, gap_center_y = transformer.transform(gap_center_lat, gap_center_lng)
            gap_center = [gap_center_x, gap_center_y]
            gap_rotated_points = rotate_points(gap_transformed_points_for_pic_center, np.array([gap_pic_center_x, gap_pic_center_y]), rotation_matrix)
            gap_rotated_points_canter_dif = gap_rotated_points - gap_center
            plot_polygon(ax1, gap_rotated_points, line_color='y', point_color='y', marker_size=2)
            gap_rotated_points_list = gap_rotated_points.tolist()
            gap_area = calculate_polygon_area(gap_rotated_points)
            gap_perimeter = calculate_polygon_perimeter(gap_rotated_points)
            gap_feature_vector = [gap_area, gap_perimeter]
            matched_category = None
            min_distance_threshold = 3
            for i, category in enumerate(gap_categories):
                for existing_vector, existing_center in zip(category.gap_feature_vectors, category.gap_center):
                    similarity = calculate_similarity(gap_feature_vector, existing_vector)
                    distance = np.linalg.norm(np.array([gap_center]) - np.array(existing_center))
                    if similarity < 10 and distance < min_distance_threshold:
                        matched_category = i
                        break
                if matched_category is not None:
                    break

            if matched_category is not None:
                gap_categories[matched_category].gap_feature_vectors.append(gap_feature_vector)
                gap_categories[matched_category].gap_pic_center_points.append(gap_transformed_pic_center_points)
                gap_categories[matched_category].gap_center.append(gap_center)
            else:
                new_category = Gap_Category()
                new_category.gap_feature_vectors.append(gap_feature_vector)
                new_category.gap_pic_center_points.append(gap_transformed_pic_center_points)
                new_category.gap_edge_points_for_gap_center.append(gap_edge_points_for_gap_center)
                new_category.gap_rotated_points.append(gap_rotated_points_list)
                new_category.gap_center.append(gap_center)
                new_category.dif.append(gap_rotated_points_canter_dif)
                gap_categories.append(new_category)

        # 处理area项目
        for area_item in data.get('area', []):
            area_edge_points_for_pic_center = area_item['edge_point_for_area_pic_center']
            area_edge_points_for_gap_center = area_item['edge_point_for_area_center']
            area_center_lat = area_item['latitude']
            area_center_lng = area_item['longitude']
            area_transformed_points_for_pic_center = [(area_pic_center_x + point[0], area_pic_center_y + point[1]) for point in area_edge_points_for_pic_center]
            area_center_x, area_center_y = transformer.transform(area_center_lat, area_center_lng)
            area_center = [area_center_x, area_center_y]
            area_rotated_points = rotate_points(area_transformed_points_for_pic_center, np.array([area_pic_center_x, area_pic_center_y]), rotation_matrix)
            area_rotated_points_canter_dif = area_rotated_points - area_center
            plot_polygon(ax2, area_rotated_points, line_color='g', point_color='g', marker_size=2)
            area_rotated_points_list = area_rotated_points.tolist()
            area_area = calculate_polygon_area(area_rotated_points)
            area_perimeter = calculate_polygon_perimeter(area_rotated_points)
            area_feature_vector = [area_area, area_perimeter]
            matched_category = None
            min_distance_threshold = 3
            for i, category in enumerate(area_categories):
                for existing_vector, existing_center in zip(category.area_feature_vectors, category.area_center):
                    similarity = calculate_similarity(area_feature_vector, existing_vector)
                    distance = np.linalg.norm(np.array([area_center]) - np.array(existing_center))
                    if similarity < 10 and distance < min_distance_threshold:
                        matched_category = i
                        break
                if matched_category is not None:
                    break

            if matched_category is not None:
                area_categories[matched_category].area_feature_vectors.append(area_feature_vector)
                area_categories[matched_category].area_pic_center_points.append(area_transformed_pic_center_points)
                area_categories[matched_category].area_center.append(area_center)
            else:
                new_category = Area_Category()
                new_category.area_feature_vectors.append(area_feature_vector)
                new_category.area_pic_center_points.append(area_transformed_pic_center_points)
                new_category.area_edge_points_for_area_center.append(area_edge_points_for_gap_center)
                new_category.area_rotated_points.append(area_rotated_points_list)
                new_category.area_center.append(area_center)
                new_category.dif.append(area_rotated_points_canter_dif)
                area_categories.append(new_category)

    # 计算gap类别的平均中心并绘制
    for i, category in enumerate(gap_categories):
        gap_center_points = category.gap_center
        if gap_center_points:
            gap_center_points_array = np.array(gap_center_points)
            gap_average_center = np.mean(gap_center_points_array, axis=0)
            ax1.plot(gap_average_center[0], gap_average_center[1], 'ro', markersize=2)
            gap_edge_points_list = category.dif
            for gap_edge_points in gap_edge_points_list:
                gap_edge_points_array = np.array(gap_edge_points)
                gap_x_points = gap_edge_points_array[:, 0] + gap_average_center[0]
                gap_y_points = gap_edge_points_array[:, 1] + gap_average_center[1]
                gap_x_points = np.append(gap_x_points, gap_x_points[0])
                gap_y_points = np.append(gap_y_points, gap_y_points[0])
                ax1.plot(gap_x_points, gap_y_points, 'r-', markersize=1)
                ax1.plot(gap_x_points[:-1], gap_y_points[:-1], 'ro', markersize=1)
                ax3.plot(gap_x_points, gap_y_points, 'y-', markersize=1)
                ax3.plot(gap_x_points[:-1], gap_y_points[:-1], 'yo', markersize=1)

    # 计算area类别的平均中心并绘制
    polygons = []
    for i, category in enumerate(area_categories):
        area_center_points = category.area_center
        if area_center_points:
            area_center_points_array = np.array(area_center_points)
            area_average_center = np.mean(area_center_points_array, axis=0)
            ax2.plot(area_average_center[0], area_average_center[1], 'ro', markersize=2)
            area_edge_points_list = category.dif
            for area_edge_points in area_edge_points_list:
                area_edge_points_array = np.array(area_edge_points)
                area_x_points = area_edge_points_array[:, 0] + area_average_center[0]
                area_y_points = area_edge_points_array[:, 1] + area_average_center[1]
                area_x_points = np.append(area_x_points, area_x_points[0])
                area_y_points = np.append(area_y_points, area_y_points[0])
                ax2.plot(area_x_points, area_y_points, 'r-', markersize=1)
                ax2.plot(area_x_points[:-1], area_y_points[:-1], 'ro', markersize=1)
                ax4.plot(area_x_points, area_y_points, 'g-', markersize=1)
                ax4.plot(area_x_points[:-1], area_y_points[:-1], 'go', markersize=1)

  
    for category in area_categories:
        for points in category.area_rotated_points:
            polygon = Polygon(points)
            polygons.append(polygon)

    # 计算多边形重叠计数
    overlap_count = 0
    for i in range(len(polygons)):
        for j in range(i + 1, len(polygons)):
            if polygons[i].intersects(polygons[j]):
                overlap_count += 1

    # 合并重叠的多边形
    merged_polygons = []
    independent_polygons = []
    grouped_merged_polygon_points = []

    while polygons:
        overlap = False
        for i in range(len(polygons)):
            for j in range(i + 1, len(polygons)):
                if polygons[i].intersects(polygons[j]):
                    overlap = True
                    merged_polygon = polygons[i].union(polygons[j])
                    polygons.pop(j)
                    polygons.pop(i)
                    polygons.append(merged_polygon)
                    break
            if overlap:
                break
        if not overlap and polygons:
            independent_polygons.append(polygons[-1])
            polygons.pop()


    # 提取独立多边形的点坐标
    for polygon in independent_polygons:
        exterior = polygon.exterior
        polygon_points = list(exterior.coords)
        grouped_merged_polygon_points.append(polygon_points)

    # 保存最终区域端点坐标到json文件
    json_file_path = os.path.join(output_folder, f"final_area_endpoints.json")
    with open(json_file_path, "w") as json_file:
        json.dump(grouped_merged_polygon_points, json_file, indent=4)

    # 绘制最终区域并保存图像
    for polygon_points in grouped_merged_polygon_points:
        x, y = zip(*polygon_points)
        ax5.plot(x, y, 'go-', markersize=1)
    polygon_areas = {}
    for i, polygon_points in enumerate(grouped_merged_polygon_points, 1):
        poly = Polygon(polygon_points)
        polygon_areas[i] = poly.area

    # 计算含有点的网格
    grids_with_points = set()
    grid_areas = {}
    polygon_overlap_counts = {}
    for i, polygon_points in enumerate(grouped_merged_polygon_points, 1):
        poly = Polygon(polygon_points)
        overlap_count = 0
        for grid_x in x_range:
            for grid_y in y_range:
                grid_polygon = box(grid_x, grid_y, grid_x + grid_interval, grid_y + grid_interval)
                if grid_polygon.intersects(poly):
                    grids_with_points.add((grid_x, grid_y))
                    intersection = grid_polygon.intersection(poly)
                    if (grid_x, grid_y) not in grid_areas:
                        grid_areas[(grid_x, grid_y)] = intersection.area
                    else:
                        grid_areas[(grid_x, grid_y)] += intersection.area
                    overlap_count += 1
        polygon_overlap_counts[i] = overlap_count
        overlap_percentage = (polygon_areas[i] / (overlap_count * grid_interval * grid_interval)) * 100 if overlap_count > 0 else 0
        print(f"多边形 {i} 占有 {overlap_count} 个网格，面积占比为 {overlap_percentage:.2f}%")

    num_grids_with_points = len(grids_with_points)
    print(f'含有补播区域的的亩数为: {int(num_grids_with_points * grid_interval * grid_interval / 666.67)}亩')

    for grid_x, grid_y in grids_with_points:
        rect = plt.Rectangle((grid_x, grid_y), grid_interval, grid_interval, linewidth=1, edgecolor='r', facecolor='none')
        ax5.add_patch(rect)

    screenshot_path = os.path.join(output_folder, '补播图.png')
    fig5.savefig(screenshot_path, dpi=300, bbox_inches='tight')
    print(f"ax5 的截图已保存为 {screenshot_path}")

    # plt.show()

# 示例调用
# start_time = time.time()
# input_folder = r'F:\草地demo\http server缓存5 可见光卡纸\192.168.8.5\second_json'
# output_folder = r'F:\草地demo\http server缓存5 可见光卡纸\192.168.8.5\second_json'
# epsg_code = "EPSG:32651"
# initial_latitude = 49.445357  
# initial_longitude = 120.156075
# process_and_save(input_folder, output_folder, epsg_code, initial_longitude, initial_latitude)
# end_time = time.time()
# print("本模块耗费时间为", end_time - start_time)
