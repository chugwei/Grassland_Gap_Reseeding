"""
功能：通过NIR波段和R波段图片，合成NDVI指数图
"""
import os
import cv2
import time
import math
import pyexiv2
import numpy as np



###################################################################################################################################################################################
# 参数声明部分
###################################################################################################################################################################################

# 全局变量保存上一次成功的仿射矩阵
last_affine_matrix = None



###################################################################################################################################################################################
# 函数声明部分
###################################################################################################################################################################################

#*********************************************************************************************************************************************************************************#
# 函数功能：通过fast角点，以NIR.TIF为基准，对齐NIR和R波段图片
# 函数输入：NIR波段和R波段图片
# 函数输出：对齐后的重叠图片
#*********************************************************************************************************************************************************************************#
def align_images(im1, im2, distance_threshold=50, grid_size=8, max_points_per_grid=5):
    global last_affine_matrix

    # 默认仿射矩阵参数
    default_tx = 41
    default_ty = 5
    default_scale = 1.003
    default_theta = -0.15

    # 转换为灰度图像
    im1_gray = cv2.cvtColor(im1, cv2.COLOR_BGR2GRAY)
    im2_gray = cv2.cvtColor(im2, cv2.COLOR_BGR2GRAY)

    # 直方图均衡化以减少光照影响
    im1_gray = cv2.equalizeHist(im1_gray)
    im2_gray = cv2.equalizeHist(im2_gray)
    
    # ORB特征检测器
    orb = cv2.ORB_create(nfeatures= 8000, scoreType=cv2.ORB_FAST_SCORE)
    keypoints1, descriptors1 = orb.detectAndCompute(im1_gray, None)
    keypoints2, descriptors2 = orb.detectAndCompute(im2_gray, None)

    # print("Number of keypoints in image 1:", len(keypoints1))
    # print("Number of keypoints in image 2:", len(keypoints2))

    if descriptors1 is None or descriptors2 is None:
       print("第2进程: No descriptors found in one or both images.")

    # 特征匹配
    bf = cv2.BFMatcher(cv2.NORM_HAMMING, crossCheck=True)
    matches = bf.match(descriptors1, descriptors2)
    matches = sorted(matches, key=lambda x: x.distance)

    # 应用距离阈值
    good_matches = [m for m in matches if m.distance < distance_threshold]
    try :
        if len(good_matches) < 3:  # 仿射变换至少需要3个点
           print("第2进程: Not enough matches found to compute affine transformation.")

        # 网格划分选择特征点
        height, width = im1_gray.shape
        grid_height, grid_width = height // grid_size, width // grid_size

        grid_points1 = []
        grid_points2 = []
        
        for i in range(grid_size):
            for j in range(grid_size):
                grid_keypoints = [(k, m) for k, m in enumerate(good_matches)
                                if (i * grid_height <= keypoints1[m.queryIdx].pt[1] < (i + 1) * grid_height) and
                                    (j * grid_width <= keypoints1[m.queryIdx].pt[0] < (j + 1) * grid_width)]
                
                # 选择每个网格中最多max_points_per_grid个最佳匹配
                grid_keypoints = sorted(grid_keypoints, key=lambda x: matches[x[0]].distance)[:max_points_per_grid]
                for best_match in grid_keypoints:
                    grid_points1.append(keypoints1[best_match[1].queryIdx].pt)
                    grid_points2.append(keypoints2[best_match[1].trainIdx].pt)

        points1 = np.array(grid_points1, dtype=np.float32)
        points2 = np.array(grid_points2, dtype=np.float32)
        if len(points1) < 3 or len(points2) < 3:  # 仿射变换至少需要3个点
           print("第2进程: Not enough matches found to compute affine transformation after grid selection.")

        
        # 使用RANSAC找到仿射变换矩阵
        affine_matrix, inliers = cv2.estimateAffinePartial2D(points1, points2, method=cv2.RANSAC)

        if affine_matrix is None:
           print("第2进程: Affine transformation could not be computed.")

        # 从仿射变换矩阵中提取平移量、旋转角度和缩放尺寸
        tx = affine_matrix[0, 2]
        ty = affine_matrix[1, 2]
        a = affine_matrix[0, 0]
        b = affine_matrix[0, 1]
        c = affine_matrix[1, 0]
        d = affine_matrix[1, 1]
        scale = math.sqrt(a * a + b * b)
        theta = math.atan2(b, a) * 180 / math.pi  # 旋转角度转换为度数

        # 如果平移量的绝对值大于50，使用上一次成功的仿射矩阵
        if abs(tx) > 50 or abs(ty) > 50 or theta >1:
            # print("Automatic alignment failed. Using last successful affine matrix.")
            if last_affine_matrix is not None:
                affine_matrix = last_affine_matrix
            else:
                # 使用默认仿射矩阵
                alpha = default_scale * math.cos(math.radians(default_theta))
                beta = default_scale * math.sin(math.radians(default_theta))
                affine_matrix = np.array([
                    [alpha, beta, default_tx],
                    [-beta, alpha, default_ty]
                ])
        else:
            # 保存当前成功的仿射矩阵
            last_affine_matrix = affine_matrix
    except:
            if last_affine_matrix is not None:
                affine_matrix = last_affine_matrix
            else:
                # 使用默认仿射矩阵
                alpha = default_scale * math.cos(math.radians(default_theta))
                beta = default_scale * math.sin(math.radians(default_theta))
                affine_matrix = np.array([
                    [alpha, beta, default_tx],
                    [-beta, alpha, default_ty]
                ])

    # 应用仿射变换
    height, width, channels = im2.shape
    im1_aligned = cv2.warpAffine(im1, affine_matrix, (width, height))

    return im1_aligned


#*********************************************************************************************************************************************************************************#
# 函数功能：将对齐后的图片，逐个像素计算NDVI值
# 函数输入：NIR波段和R波段图片
# 函数输出：NDVI值
#*********************************************************************************************************************************************************************************#
def calculate_ndvi(red_image_path, nir_image_path):
    try:
        red_image=cv2.imdecode(np.fromfile(red_image_path,dtype=np.uint8),cv2.IMREAD_COLOR)
        nir_image=cv2.imdecode(np.fromfile(nir_image_path,dtype=np.uint8),cv2.IMREAD_COLOR)

        red_image_aligned = align_images(red_image,nir_image)
 
        red_array = np.array(red_image_aligned[:, :, 0]).astype(float)
        nir_array = np.array(nir_image[:, :, 0]).astype(float)

        nir_array /= 65535.0
        red_array /= 65535.0

        ndvi = (nir_array - red_array) / (nir_array + red_array + 1e-10)

        return ndvi

    except Exception as e:
        print(f"Error: {e}")
        return None


#*********************************************************************************************************************************************************************************#
# 函数功能：将逐个像素计算NDVI值转为伪彩色并保存图片
# 函数输入：NIR波段和R波段图片
# 函数输出：NDVI伪彩色图
#*********************************************************************************************************************************************************************************#
def save_ndvi(ndvi, output_path, exif_data, xmp_data):
    if ndvi is not None:
        # 将NDVI转换为伪彩色
        ndvi_image = cv2.applyColorMap(((ndvi + 1) * 127.5).astype(np.uint8), cv2.COLORMAP_JET)
        cv2.imencode('.jpg',ndvi_image)[1].tofile(output_path)
        
        # 使用pyexiv2写入EXIF和XMP数据
        img = pyexiv2.Image(output_path,encoding='gbk')
        img.modify_exif(exif_data)
        img.modify_xmp(xmp_data)
        img.close()
    else:
        print("第2进程: Unable to save NDVI.")


#*********************************************************************************************************************************************************************************#
# 函数功能：将逐个像素计算NDVI值转为伪彩色并保存图片 （测试接口）
# 函数输入：NIR波段和R波段图片
# 函数输出：NDVI伪彩色图
#*********************************************************************************************************************************************************************************#
def file_NDVI(input_folder,output_folder):
    os.makedirs(output_folder, exist_ok=True)

    # 获取文件列表
    files = os.listdir(input_folder)
    nir_files = [f for f in files if 'NIR' in f]
    red_files = [f for f in files if 'R' in f]

    # 配对文件并计算 NDVI
    i = 0 
    for nir_file in nir_files:
        i = i + 1
        print(f"第{i}张图片：")
        # start_time = time.time()
        base_name = nir_file.replace('_MS_NIR.TIF', '')
        red_file = base_name + '_MS_R.TIF'
        if red_file in red_files:
            nir_image_path = os.path.join(input_folder, nir_file)
            red_image_path = os.path.join(input_folder, red_file)
            
            # 读取原始文件的元数据
            img = pyexiv2.Image(nir_image_path,encoding='gbk')
            exif_data = img.read_exif()
            xmp_data = img.read_xmp()
            img.close()
            
            ndvi = calculate_ndvi(red_image_path, nir_image_path)
            output_path = os.path.join(output_folder, base_name + '_F.JPG')
            save_ndvi(ndvi, output_path, exif_data, xmp_data)
        # end_time = time.time()
        # print("本次合成花费的时间：",end_time - start_time)



#*********************************************************************************************************************************************************************************#
# 函数功能：（模块主函数）接收NIR波段和R波段图片，合成NDVI指数图
# 函数输入：NIR波段和R波段图片
# 函数输出：NDVI伪彩色指数图
#*********************************************************************************************************************************************************************************#
def couple_NDVI(red_image_path,nir_image_path,output_path):
    base_name = os.path.basename(nir_image_path).replace('_MS_NIR.TIF', '')
    
    # 读取原始文件的元数据
    img = pyexiv2.Image(nir_image_path,encoding='gbk')
    exif_data = img.read_exif()
    xmp_data = img.read_xmp()
    img.close()
    
    ndvi = calculate_ndvi(red_image_path, nir_image_path)
    output_file_path = os.path.join(output_path, base_name + '_F.JPG')
    save_ndvi(ndvi, output_file_path, exif_data, xmp_data)
    return output_file_path



###################################################################################################################################################################################
# 模块调试接口
###################################################################################################################################################################################
# 示例使用
# input_folder = r"F    :\草地demo\http server缓存4 可见光读阈值\192.168.10.103"
# output_folder = r"F:\草地demo\http server缓存4 可见光读阈值\192.168.10.103"

# file_NDVI(input_folder, output_folder)
