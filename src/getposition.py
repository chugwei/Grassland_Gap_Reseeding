"""
功能:计算目标的经纬度
"""
from pyproj import CRS
from pyproj import Proj, Transformer
import math
import json
import os



###################################################################################################################################################################################
# 参数声明部分
###################################################################################################################################################################################

# 获取配置文件路径
_script_dir = os.path.dirname(os.path.abspath(__file__))
CONFIG_PATH = os.path.join(_script_dir, '..', 'config', 'ENU_O_epsg_id.json')
if not os.path.exists(CONFIG_PATH):
    CONFIG_PATH = os.path.join(_script_dir, 'ENU_O_epsg_id.json')

# 创建两个Proj对象，表示输入与输出都是经纬度（CGCS2000)
# in_Proj = Proj(init='epsg:4326')
in_Proj = crs = CRS("EPSG:4326")
# out_Proj = Proj(init='epsg:4326')
out_Proj = crs = CRS("EPSG:4326")
# 初始化高斯平面坐标系
# transition_Proj = Proj(init='epsg:32649')
transition_Proj = CRS("EPSG:32649")
# 初始化高斯平面和经纬度互相转化的Transforemer对象
# 创建一个从经纬度转为高斯平面的Transformer对象
transformer_in2transition = Transformer.from_proj(in_Proj, transition_Proj)
# 创建一个从高斯平面转为经纬度的Transformer对象
transformer_transition2out = Transformer.from_proj(transition_Proj,out_Proj)


###################################################################################################################################################################################
# 函数声明部分
###################################################################################################################################################################################

#*********************************************************************************************************************************************************************************#
# 函数说明：通过读取json文件，根据原点的经度位置更新高斯坐标系位置和transformer对象
# 函数输入：
# 函数输出：高斯平面Proj对象
#*********************************************************************************************************************************************************************************#
def update_gussian_epsgid():
    #更新高斯平面Proj对象
    with open(CONFIG_PATH, 'r') as file:
        data = json.load(file)
    if "ENU_O_epsg_id" in data:
        ENU_O_epsg_id = data["ENU_O_epsg_id"]
        print("第2进程：epsg带号已更新，ENU_O_epsg_id:",ENU_O_epsg_id)
    else:
        print("The key 'ENU_O_epsg_id' does not exist in the JSON file.")
    global transition_Proj
    transition_Proj = Proj(init=f'{ENU_O_epsg_id}')
    # 更新Transformer对象
    global transformer_in2transition
    global transformer_transition2out
    transformer_in2transition = Transformer.from_proj(in_Proj, transition_Proj)
    transformer_transition2out = Transformer.from_proj(transition_Proj,out_Proj)
    return transition_Proj,transformer_in2transition,transformer_transition2out


#*********************************************************************************************************************************************************************************#
# 函数功能：通过空斑中心到图片原点的实际距离和方位角，得出空斑中心点到图片原点的正东分量和中北分量
# 函数输入：图片原点和空斑中心点的距离，方位角
# 函数输出：图片原点到空斑中心点的正东分量和正北分量（m）
#*********************************************************************************************************************************************************************************#
def get_ExNy(realdis,angle):
    angle = angle*3.14159/180
    Ny = realdis*math.cos(angle)
    Ex = realdis*math.sin(angle)
    return Ex,Ny


#*********************************************************************************************************************************************************************************#
# 函数功能：经纬度——>高斯平面坐标——>加偏移量的高斯平面坐标->经纬度
# 函数输入：（模块主函数）无人机经纬度，目标到无人机大地投影点的距离和方位角
# 函数输出：目标经纬度位置
#*********************************************************************************************************************************************************************************#
def get_Position(lat,lon,realdis,angle):
    x,y = transformer_in2transition.transform(lon,lat)
    Ex,Ny = get_ExNy(realdis,angle)
    x_gap = x + Ex
    y_gap = y + Ny
    gap_lat,gap_lon = transformer_transition2out.transform(x_gap,y_gap)
    return gap_lat,gap_lon




