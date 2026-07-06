"""
模块功能：读取无人机距地高度、和正北的偏角、相机焦距、相片长度和宽度、照相机型号、照片类型及像元尺寸
"""
import os
import pyexiv2
import openpyxl
import exifread
from PIL import Image



###################################################################################################################################################################################
# 函数声明部分
###################################################################################################################################################################################

#*********************************************************************************************************************************************************************************#
# 函数功能: 预先加载Excel文件的数据到内存中，避免频繁的I/O读取
# 函数输入：像元尺寸数据excel
# 函数输出：
#*********************************************************************************************************************************************************************************#
def load_camera_pixel_sizes(filename):
    workbook = openpyxl.load_workbook(filename)
    sheet = workbook.active
    pixel_sizes = {}

    for row in sheet.iter_rows(min_row=2, values_only=True):
        camera_model = row[0]
        visible_pixel_size = row[1]
        ndvi_pixel_size = row[2]
        pixel_sizes[camera_model] = (visible_pixel_size, ndvi_pixel_size)

    workbook.close()
    return pixel_sizes


# 模块初始化时直接执行，预先加载像元尺寸数据
# 优先查找脚本同级目录下的 config/ 文件夹，再查找本地同级目录
_script_dir = os.path.dirname(os.path.abspath(__file__))
_config_paths = [
    os.path.join(_script_dir, '..', 'config', 'c_model2pix_size.xlsx'),  # ../config/
    os.path.join(_script_dir, 'c_model2pix_size.xlsx'),                  # same dir
]
_xlsx_path = None
for p in _config_paths:
    if os.path.exists(p):
        _xlsx_path = p
        break
if _xlsx_path is None:
    raise FileNotFoundError(
        f"找不到 c_model2pix_size.xlsx，请将其放在 src/ 目录下或 src/../config/ 目录下。\n"
        f"搜索路径: {_config_paths}"
    )
pixel_sizes = load_camera_pixel_sizes(_xlsx_path)


#*********************************************************************************************************************************************************************************#
# 函数功能：（模块主函数）读取无人机距地高度、航向角、相机焦距、相片长度和宽度、照相机型号、照片类型及像元尺寸
# 函数输入:文件名
# 函数输出：无人机距地高度、航向角、相机焦距、相片长度和宽度、照相机型号、照片类型及像元尺寸
#*********************************************************************************************************************************************************************************#
def get_attribute(filename):
    # 读取照片类型(可见光：D，NDVI：F)
    base_name, extension = os.path.splitext(filename)
    img_type = base_name[-1]

    # 读取照片的宽度和高度
    img = Image.open(filename)
    img_width, img_height = img.size

    # 读取相机焦距(单位:mm)
    with open(filename, 'rb') as f:
        tags = exifread.process_file(f)
        focal_length = tags.get('EXIF FocalLength')
        focal_length = str(focal_length)
        focal_length = eval(focal_length)

        # 读取照相机型号
        camera_model = tags.get('Image Model')
        camera_model = str(camera_model)

    # 从POS数据中读取无人机距地高度(单位m)和航向角（单位°）
    img = pyexiv2.Image(filename, encoding='gbk')
    uav_height = 50.002  # 默认值
    uav_angle = 183.9 # 默认值

    # 读取 XMP 元数据
    xmp_data = img.read_xmp()
    if xmp_data:
        # 提取 'RelativeAltitude' 值
        relative_altitude_key = 'Xmp.drone-dji.RelativeAltitude'
        gimbal_yaw_key = 'Xmp.drone-dji.GimbalYawDegree'
        flight_yaw_key = 'Xmp.drone-dji.FlightYawDegree'

        if relative_altitude_key in xmp_data:
            relative_altitude_value = xmp_data[relative_altitude_key]
            try:
                uav_height = float(relative_altitude_value.strip('+'))
            except ValueError:
                print(f"错误：无法将值 '{relative_altitude_value}' 转换为浮点数。")

        if gimbal_yaw_key in xmp_data:
            gimbal_yaw_value = xmp_data[gimbal_yaw_key]
            try:
                gimbal_yaw = float(gimbal_yaw_value)
                # 如果云台航向角<0，那么就需要修正回通用方位角格式
                if gimbal_yaw < 0:
                    gimbal_yaw = gimbal_yaw + 360
                # print("云台角度:",gimbal_yaw)
            except ValueError:
                print(f"错误：无法将值 '{gimbal_yaw_value}' 转换为浮点数。")

        if flight_yaw_key in xmp_data:
            flight_yaw_value = xmp_data[flight_yaw_key]
            try:
                flight_yaw = float(flight_yaw_value)
                # 如果无人机航向角<0，那么就需要修正回通用方位角格式
                if flight_yaw < 0:
                    flight_yaw = flight_yaw + 360
                # print("无人机角度:",flight_yaw)
            except ValueError:
                print(f"错误：无法将值 '{flight_yaw_value}' 转换为浮点数。")
        else:
            print("未找到 XMP 元数据。")

        # 如果云台航向角与无人机航向角相差过大，那么云台航向角需要取反向
        if gimbal_yaw - flight_yaw < -30 :
            gimbal_yaw = abs(gimbal_yaw + 180)
        elif gimbal_yaw - flight_yaw < 210 and gimbal_yaw - flight_yaw > 30:
            gimbal_yaw = abs(gimbal_yaw - 180)
        
        uav_angle  =  gimbal_yaw

    # 通过照相机型号查找像元尺寸(单位：mm)
    if camera_model in pixel_sizes:
        if img_type == 'D':
            a = pixel_sizes[camera_model][0]
        elif img_type == 'F':
            a = pixel_sizes[camera_model][1]
        else:
            print("未录入该镜头的像元尺寸")
            a = None
    else:
        print("未找到或未录入该相机型号")
        a = None

    return uav_height, uav_angle, img_width, img_height, focal_length, img_type, camera_model, a



###################################################################################################################################################################################
# 模块调试接口
###################################################################################################################################################################################

# filename = r'F:\草地demo\http server缓存\192.168.199.186\DJI_20240606160200_0005_F.JPG'
# uav_height, uav_angle, img_width, img_height, focal_length, img_type, camera_model, a = get_attribute(filename)


