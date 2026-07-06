"""
功能：读取原点经纬度，，选择对应中央经度线的高斯平面（三度带）,并写入ENU_O_epsg_id.json
"""
import json
import os

# 获取配置文件路径（优先找 src/ 同级目录下的 config/，再找本地目录）
_script_dir = os.path.dirname(os.path.abspath(__file__))
CONFIG_PATH = os.path.join(_script_dir, '..', 'config', 'ENU_O_epsg_id.json')
if not os.path.exists(CONFIG_PATH):
    CONFIG_PATH = os.path.join(_script_dir, 'ENU_O_epsg_id.json')



###################################################################################################################################################################################
# 函数声明部分
###################################################################################################################################################################################

#*********************************************************************************************************************************************************************************#
# 函数功能：（模块主函数）读取原点经度，选择对应中央经度线的高斯平面（六度带）
# 函数输入：原点经度
# 函数输出：epsg的编号
#*********************************************************************************************************************************************************************************#
def get_transition_Proj(original_longitude):
# 73 132

    if  0 <= original_longitude < 78:
        ENU_O_epsg_id = 'epsg:32643'
    elif  78 <= original_longitude < 84 :
        ENU_O_epsg_id = 'epsg:32644'
    elif 84 <= original_longitude < 90:
        ENU_O_epsg_id = 'epsg:32645'
    elif 90 <= original_longitude < 96:
        ENU_O_epsg_id = 'epsg:32646'
    elif 96 <= original_longitude < 102:
        ENU_O_epsg_id = 'epsg:32647'
    elif 102 <= original_longitude < 108:
        ENU_O_epsg_id = 'epsg:32648'
    elif 108 <= original_longitude < 114:
        ENU_O_epsg_id = 'epsg:32649'
    elif 114 <= original_longitude < 120:
        ENU_O_epsg_id = 'epsg:32650'
    elif 120 <= original_longitude < 126:
        ENU_O_epsg_id = 'epsg:32651'
    elif 126 <= original_longitude < 180:
        ENU_O_epsg_id = 'epsg:32652'
    else:
        raise ValueError("Longitude out of range for the specified projection")

    data = {
    "ENU_O_epsg_id": ENU_O_epsg_id
    }
    # 打开JSON并写入数据
    with open(CONFIG_PATH, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=4)
    return ENU_O_epsg_id
