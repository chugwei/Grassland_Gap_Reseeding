"""
模块功能：计算多边形的宽度，并得出补播区域内最佳航向角度
"""
import numpy as np
import matplotlib.pyplot as plt
from scipy.spatial import ConvexHull


###################################################################################################################################################################################
# 函数声明部分
###################################################################################################################################################################################

#*********************************************************************************************************************************************************************************#
# 函数功能：（模块主要函数）通过多边形宽度，确定补播区域内最优航向角度
# 函数输入：区域的点集
# 函数输出：区域的宽度方向
#*********************************************************************************************************************************************************************************#
def rotating_calipers_width(points):
    # 计算凸包
    hull = ConvexHull(points)
    hull_points = points[hull.vertices]
    
    num_points = len(hull_points)
    min_width = float('inf')
    min_direction = None
    
    for i in range(num_points):
        p1 = hull_points[i]
        p2 = hull_points[(i + 1) % num_points]
        edge_vector = p2 - p1
        edge_length = np.linalg.norm(edge_vector)
        edge_unit_vector = edge_vector / edge_length
        orthogonal_vector = np.array([-edge_unit_vector[1], edge_unit_vector[0]])
        
        max_distance = -float('inf')
        min_distance = float('inf')
        
        for point in hull_points:
            distance = np.dot(point - p1, orthogonal_vector)
            max_distance = max(max_distance, distance)
            min_distance = min(min_distance, distance)
        
        width = max_distance - min_distance
        if width < min_width:
            min_width = width
            min_direction = orthogonal_vector
            
    return min_width, min_direction, hull_points

