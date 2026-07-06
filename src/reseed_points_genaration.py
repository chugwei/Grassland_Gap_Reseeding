"""
模块功能：从最终确定的空斑中，生成补播区域以及补播路径点
"""
import os
import json
import math
import numpy as np
import reseed_param
from shapely import affinity
from pyproj import Transformer
import matplotlib.pyplot as plt
from scipy.spatial import ConvexHull
from get_width import rotating_calipers_width
from shapely.validation import explain_validity
from shapely.geometry import Point, Polygon, LineString



###################################################################################################################################################################################
# 参数声明部分
###################################################################################################################################################################################

# 航带宽度
air_band_width = reseed_param.Seed_Airband_Width

# 草种密度
seeding_density = reseed_param.seeding_density

# 单点、连续区域区别阈值
area_threshold = reseed_param.single_reseed_circle_square

# 连续区域中单条平行线长度最小阈值
continuous_wayline_min = reseed_param.continuous_wayline_min



###################################################################################################################################################################################
# 函数声明部分
###################################################################################################################################################################################

#*********************************************************************************************************************************************************************************#
# 函数功能：构建空斑类，并设置与详细计算质心、面积、 主方向等详细属性
# 函数输入：
# 函数输出：
#*********************************************************************************************************************************************************************************#
class FinalArea:
    def __init__(self, endpoints):
        # 移除重复的最后一个点，如果它与第一个点相同
        if endpoints[0] == endpoints[-1]:
            endpoints = endpoints[:-1]
        self.endpoints = endpoints
        self.centroid = self.calculate_centroid()
        self.square = self.calculate_area()
        self.type = None  # 这里可以根据需求设置类型
        self.seed_quantity = None  # 这里可以根据需求计算所需草种数量
        self.reseeding_path_points = []  # 初始化 reseeding_path_points 属性
        self.waylines_main_direction = None  # 初始化 waylines_main_direction 属性
        self.waylines_length = 0  # 初始化 waylines_length 属性

    def calculate_centroid(self):
        # 计算质心
        x_coords = [point[0] for point in self.endpoints]
        y_coords = [point[1] for point in self.endpoints]
        centroid_x = sum(x_coords) / len(self.endpoints)
        centroid_y = sum(y_coords) / len(self.endpoints)
        return centroid_x, centroid_y

    def calculate_area(self):
        # 计算面积
        x = np.array([point[0] for point in self.endpoints])
        y = np.array([point[1] for point in self.endpoints])
        return 0.5 * np.abs(np.dot(x, np.roll(y, 1)) - np.dot(y, np.roll(x, 1)))

    def calculate_main_direction(self):
        # 计算主方向并顺时针增加90°
        _, main_direction, _ = rotating_calipers_width(np.array(self.endpoints))
        angle = np.arctan2(main_direction[0], main_direction[1])
        angle = np.degrees(angle)
        if angle < 0:
            angle += 360
        angle += 90  # 顺时针增加90°
        if angle >= 360:
            angle -= 360
        return angle

    def update_single_attributes(self, area_threshold, seeding_density):
        # 更新单一属性
        if self.square <= area_threshold:
            self.type = 'single'
            self.reseeding_path_points = [self.centroid]  # 单点补播区域的补播路径点为质心
            self.seed_quantity = math.ceil(self.square * seeding_density)  # 计算所需草种数量并向上取整
            self.seed_quantity = math.ceil(self.seed_quantity / 50) * 50  # 将数量调整为50的倍数


    def is_concave(self, p1, p2, p3):
        # 判断p2是否是凹点，p1, p2, p3是依次相邻的三个顶点
        cross_product = (p2[0] - p1[0]) * (p3[1] - p1[1]) - (p2[1] - p1[1]) * (p3[0] - p1[0])
        return cross_product > 0, cross_product  # 返回是否凹点以及叉积值

    def calculate_triangle_area(self, p1, p2, p3):
        # 计算由p1, p2, p3构成的三角形的面积
        return 0.5 * abs(p1[0] * (p2[1] - p3[1]) + p2[0] * (p3[1] - p1[1]) + p3[0] * (p1[1] - p2[1]))

    def remove_concave_points(self, threshold_ratio):
        # 移除凹点，并更新顶点列表
        original_square = self.square
        new_endpoints = self.endpoints[:]
        n = len(new_endpoints)
        i = 0
        while i < len(new_endpoints):
            if len(new_endpoints) < 3:  # 确保至少有3个点来形成多边形
                break
            if i == 0:
                p1 = new_endpoints[-1]
                p2 = new_endpoints[i]
                p3 = new_endpoints[1]
            elif i == len(new_endpoints) - 1:
                p1 = new_endpoints[i - 1]
                p2 = new_endpoints[i]
                p3 = new_endpoints[0]
            else:
                p1 = new_endpoints[i - 1]
                p2 = new_endpoints[i]
                p3 = new_endpoints[i + 1]
            is_concave, cross_product = self.is_concave(p1, p2, p3)
            if is_concave:
                triangle_area = self.calculate_triangle_area(p1, p2, p3)
                if triangle_area <= threshold_ratio * original_square:
                    new_endpoints.pop(i)
                    n -= 1
                    i = max(0, i - 1)  # 移除当前凹点后，重新检查当前点
            i += 1
        self.endpoints = new_endpoints
        self.square = self.calculate_area()
        self.centroid = self.calculate_centroid()

    def update_continuous_attributes(self, area_threshold):
        # 更新连续属性
        if self.square > area_threshold:
            self.type = 'continuous'
            self.remove_concave_points(0.10)  # 第一次移除凹点，阈值为10%
            self.remove_concave_points(0.01)  # 第二次移除凹点，阈值为1%
            self.waylines_main_direction = self.calculate_main_direction()  # 计算主方向
            self.calculate_reseeding_path_points()  # 计算补播路径点

    def calculate_reseeding_path_points(self):
        point_counter = 1  # 在每个区域内重新开始计数
        start_color = 'orange'
        
        polygon = Polygon(self.endpoints)
        # 检查多边形的有效性
        if not polygon.is_valid:
            print(f"Invalid polygon: {explain_validity(polygon)}")
            polygon = polygon.buffer(0)  # 尝试修复多边形
            if not polygon.is_valid:
                raise ValueError(f"Polygon is still invalid after buffering: {explain_validity(polygon)}")

        bounds = polygon.bounds
        min_x, min_y, max_x, max_y = bounds
        num_lines = int((max_y - min_y) / air_band_width) + 1

        for i in range(-num_lines//2, num_lines//2 + 1):
            offset = i * air_band_width
            line_start = Point(self.centroid[0] - 1000, self.centroid[1] + offset)
            line_end = Point(self.centroid[0] + 1000, self.centroid[1] + offset)
            line = LineString([line_start, line_end])

            # 旋转线段，使其与主方向一致
            rotated_line = affinity.rotate(line, -self.waylines_main_direction + 90, origin=self.centroid, use_radians=False)

            # 将线段延伸到远超区域的点，以确保覆盖整个区域
            extended_line = LineString([
                rotated_line.interpolate(-1000, normalized=True),
                rotated_line.interpolate(1000, normalized=True)
            ])
            
            intersected_line = extended_line.intersection(polygon)

            if not intersected_line.is_empty:
                points = []
                if intersected_line.geom_type == 'MultiLineString':
                    for geom in intersected_line.geoms:
                        if geom.length >= continuous_wayline_min:  # 规定平行线长度必须大于某一阈值
                            points.extend(list(geom.coords))
                            self.waylines_length += geom.length
                elif intersected_line.length >= continuous_wayline_min:
                    points.extend(list(intersected_line.coords))
                    self.waylines_length += intersected_line.length
                
                if points:
                    if i % 2 == 0:
                        points.reverse()  # 偶数线条反向

                    xs, ys = zip(*points)
                    line_color = 'green'  # 所有平行线都用绿色
                    plt.plot(xs, ys, line_color)

                    # 重新绘制交点的颜色和标号，并将交点坐标加入 reseeding_path_points
                    for j, point in enumerate(points):
                        color = 'orange' if j % 2 == 0 else 'black'
                        plt.scatter(point[0], point[1], color=color)
                        plt.text(point[0], point[1], f'{point_counter}', fontsize=8, ha='right')
                        self.reseeding_path_points.append(point)
                        point_counter += 1

    def to_dict(self):
        return {
            "endpoints": self.endpoints,
            "centroid": self.centroid,
            "square": self.square,
            "type": self.type,
            "seed_quantity": self.seed_quantity,
            "reseeding_path_points": self.reseeding_path_points,
            "waylines_main_direction": self.waylines_main_direction,
            "waylines_length": self.waylines_length
        }

    def __repr__(self):
        return (f"FinalArea(centroid={self.centroid}, square={self.square}, "
                f"type={self.type}, seed_quantity={self.seed_quantity}, "
                f"reseeding_path_points={self.reseeding_path_points}, "
                f"waylines_main_direction={self.waylines_main_direction}, "
                f"waylines_length={self.waylines_length})")


#*********************************************************************************************************************************************************************************#
# 函数功能：（模块主函数）读取补播区域生成模块的区域端点json文件，通过面积判断连续补播区域和单点补播区域，并生成路径点
# 函数输入：final_area_endpoints.json
# 函数输出：initial_sequence_single_area.json,initial_sequence_continuous_area.json
#*********************************************************************************************************************************************************************************#
def get_reseeding_path_points(folder_paths):
    filename = f'{folder_paths}/final_area_endpoints.json'
    # 读取 JSON 文件
    with open(filename, 'r', encoding='utf-8') as f:
        data = json.load(f)

    # 创建 FinalArea 对象列表
    final_areas = [FinalArea(endpoints) for endpoints in data]

    # 更新每个 FinalArea 对象的属性
    for area in final_areas:
        area.update_single_attributes(area_threshold, seeding_density)
        area.update_continuous_attributes(area_threshold)
        print(area)

    # 分类并保存为两类 JSON 文件
    single_areas = [area.to_dict() for area in final_areas if area.type == 'single']
    continuous_areas = [area.to_dict() for area in final_areas if area.type == 'continuous']

    with open(f'{folder_paths}\initial_sequence_single_area.json', 'w', encoding='utf-8') as f:
        json.dump(single_areas, f, ensure_ascii=False, indent=4)

    with open(f'{folder_paths}\initial_sequence_continuous_area.json', 'w', encoding='utf-8') as f:
        json.dump(continuous_areas, f, ensure_ascii=False, indent=4)

    # 关闭所有图形窗口，确保只有一个图形窗口
    plt.close('all')
    # 可视化补播区域及其质心
    plt.figure(figsize=(10, 10))

    for area in final_areas:
        polygon = Polygon(area.endpoints)
        x, y = polygon.exterior.xy
        color = 'red' if area.type == 'single' else 'blue'
        plt.plot(x, y, color=color)
        plt.scatter(*area.centroid, color='red')  # 画出质心
        plt.text(area.centroid[0], area.centroid[1], f'{area.square:.2f}', fontsize=8, ha='right')
        
        # 画出方向
        if area.waylines_main_direction is not None:
            direction_rad = np.radians(area.waylines_main_direction)
            arrow_length = 10  # 方向箭头的长度
            dx = arrow_length * np.sin(direction_rad)
            dy = arrow_length * np.cos(direction_rad)
            #plt.arrow(area.centroid[0], area.centroid[1], dx, dy, head_width=5, head_length=5, fc='green', ec='green')
        
        if area.type == 'continuous':
            area.calculate_reseeding_path_points()

    plt.xlabel('X (meters)')
    plt.ylabel('Y (meters)')
    plt.title('The Waylines and Reseeding Path Points of Areas')
    # plt.show()



###################################################################################################################################################################################
# 模块测试接口
###################################################################################################################################################################################

# get_reseeding_path_points(folder_paths)
