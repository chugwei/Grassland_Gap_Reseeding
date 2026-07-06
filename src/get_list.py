"""
模块功能：提取单点和连续区域的补播路径点，并组织成_list.json
"""
import json
from datetime import datetime
from pyproj import Transformer


###################################################################################################################################################################################
# 函数声明部分
###################################################################################################################################################################################

#*********************************************************************************************************************************************************************************#
# 函数功能：提取单点区域的补播路径点，并组织成一个list
# 函数输入：任务文件夹路径，单点区域json，输出前缀，epsg带号
# 函数输出：single_list_timestamp.json
#*********************************************************************************************************************************************************************************#
def save_single_list(folder_paths,input_filename, output_prefix, epsg_code):
    # 创建转换器，从指定EPSG转换为WGS84
    transformer = Transformer.from_crs(f"{epsg_code}", "EPSG:4326")

    # 读取 JSON 文件
    with open(input_filename, 'r', encoding='utf-8') as f:
        single_areas = json.load(f)

    # 提取每个 area 的 reseeding_path_points 和 seed_quantity 并组成一个列表
    single_list = []
    for area in single_areas:
        reseeding_path_points = area.get('reseeding_path_points', [])
        seed_quantity = area.get('seed_quantity', 0)

        # 将 reseeding_path_points 转换为 WGS84 坐标系，并调整为经度在前，纬度在后的形式
        reseeding_path_points_wgs84 = [
            transformer.transform(point[0], point[1])[::-1] for point in reseeding_path_points
        ]

#####################################################################################################################################################################################
        selected_list = [
        transformer.transform(point[0], point[1])[::-1] 
        for point in reseeding_path_points 
        if (49.444746340 <= point[1] <= 49.445592198) and (120.155215694 <= point[0] <= 120.156898350)
        ]

######################################################################################################################################################################################
        
        single_list.append({
            "reseeding_path_points": reseeding_path_points_wgs84,
######################################################################################################################################################################################
            # "reseeding_path_points": selected_list,
######################################################################################################################################################################################
            "seed_quantity": seed_quantity
        })

    # 获取当前时间戳
    timestamp = datetime.now().strftime("%Y%m%d%H%M%S")

    # 保存到新的 JSON 文件
    output_filename = f'{folder_paths}\\{output_prefix}_{timestamp}.json'
    with open(output_filename, 'w', encoding='utf-8') as f:
        json.dump(single_list, f, ensure_ascii=False, indent=4)

    print(f"Data saved to {output_filename}")
    return output_filename


#*********************************************************************************************************************************************************************************#
# 函数功能：提取连续区域的补播路径点，并组织成一个list
# 函数输入： folder_paths，连续区域json，输出前缀，epsg带号
# 函数输出： continuous_list_timestamp.json
#*********************************************************************************************************************************************************************************#
def save_continuous_list(folder_paths,input_filename, output_prefix, epsg_code):
    # 创建转换器，从指定EPSG转换为WGS84
    transformer = Transformer.from_crs(f"{epsg_code}", "EPSG:4326")

    # 读取 JSON 文件
    with open(input_filename, 'r', encoding='utf-8') as f:
        continuous_areas = json.load(f)

    # 提取每个 area 的 reseeding_path_points 并组成一个列表
    continuous_list = []
    for area in continuous_areas:
        reseeding_path_points = area.get('reseeding_path_points', [])

        # 将 reseeding_path_points 转换为 WGS84 坐标系，并调整为经度在前，纬度在后的形式
        reseeding_path_points_wgs84 = [
            transformer.transform(point[0], point[1])[::-1] for point in reseeding_path_points
        ]

        # 添加 on 和 off 标识
        reseeding_path_points_wgs84_with_flags = []
        for i, point in enumerate(reseeding_path_points_wgs84):
            flag = "on" if i % 2 == 0 else "off"
            reseeding_path_points_wgs84_with_flags.append([point[0], point[1], flag])

        continuous_list.append({
            "reseeding_path_points": reseeding_path_points_wgs84_with_flags
        })

    # 获取当前时间戳
    timestamp = datetime.now().strftime("%Y%m%d%H%M%S")

    # 保存到新的 JSON 文件
    output_filename = f'{folder_paths}\\{output_prefix}_{timestamp}.json'
    with open(output_filename, 'w', encoding='utf-8') as f:
        json.dump(continuous_list, f, ensure_ascii=False, indent=4)

    print(f"Data saved to {output_filename}")
    return output_filename


#*********************************************************************************************************************************************************************************#
# 函数功能：（模块主函数）提取单点和连续区域的补播路径点，并组织成_list.json
# 函数输入： 输入文件夹下的初始单点区域json和连续补播区域json，epsg带号
# 函数输出： 在输入文件夹下的连续和单点list.json
#*********************************************************************************************************************************************************************************#
def get_list(folder_paths,epsg_code):

    input_filename = f'{folder_paths}\\initial_sequence_single_area.json'
    output_filename =  save_single_list(folder_paths,input_filename, 'single_list',epsg_code)
    single_list_path = output_filename

    input_filename = f'{folder_paths}\\initial_sequence_continuous_area.json'
    output_filename = save_continuous_list(folder_paths,input_filename, 'continuous_list',epsg_code)
    continuous_list_path = output_filename
    return single_list_path,continuous_list_path 



###################################################################################################################################################################################
# 模块调试接口
###################################################################################################################################################################################
# folder_path = 'F:\草地demo\二次分析'
# epsg_code = 'EPSG:32649'
# get_list(folder_path,epsg_code)