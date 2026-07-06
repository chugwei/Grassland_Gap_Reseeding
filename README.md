# 退化草地空斑智能识别与无人机补播系统

> **Grassland Gap Reseeding System** — 基于 DJI M3M 多光谱影像的退化草地空斑（bare-soil patch）自动识别与无人机补播路径规划系统



## 🎯 项目概述

本系统处理 **DJI M3M 无人机** 拍摄的多光谱影像，实现以下功能的**全自动流水线**：

1. 🔬 **NDVI 分析** — 将近红外（NIR）和红（R）波段影像合成为 NDVI 指数图
2. 📍 **空斑识别与定位** — 通过 HSV 颜色阈值识别退化草地的裸土空斑，并利用 90° 俯视定位模型计算 GPS 坐标
3. 📤 **云平台上传** — 将识别结果（标注图 + JSON 数据）上传至云端可视化
4. 🧭 **补播路径规划** — 根据空斑分布生成连续区域和单点投放的补播航线

**核心创新：** 通过多张重叠影像平均定位，将单张图片的定位误差从 ≥60 cm 降低至 <25 cm（2条重叠航线）。

---

## 🏗 系统架构

```
┌─────────────────────────────────────────────────────────────────┐
│                      算法服务器 (FastAPI)                         │
│                                                                   │
│  ┌──────────┐   ┌──────────────┐   ┌──────────┐   ┌──────────┐  │
│  │  进程1    │──▶│    进程2     │──▶│  进程3   │   │  进程4   │  │
│  │ (接收图片)│   │ (NDVI+空斑   │   │ (上传    │   │ (Json2+  │  │
│  │          │   │  识别)       │   │  云平台) │   │ 补播规划)│  │
│  └──────────┘   └──────────────┘   └──────────┘   └──────────┘  │
│        │               │                  ▲               │       │
│        ▼               ▼                  │               ▼       │
│  ┌──────────┐   ┌──────────────┐   ┌──────────┐   ┌──────────┐  │
│  │ NIR+R    │   │ NDVI指数图+  │   │ 云平台   │   │ 补播航线 │  │
│  │ 原始图片 │   │ 标注识别图   │   │         │   │  ZIP文件  │  │
│  └──────────┘   └──────────────┘   └──────────┘   └──────────┘  │
└─────────────────────────────────────────────────────────────────┘
```

### 四进程架构

服务器通过 `multiprocessing.Queue` 实现**4个并行进程**通信：

| 进程 | 职责 | 关键函数 |
|------|------|---------|
| **P1** (主进程) | 通过 HTTP POST 接收无人机控制器发来的 NIR 和 R 波段图片 | `upload_file()` |
| **P2** | 合成 NDVI 指数图，识别空斑，生成标注图和 JSON1 文件 | `file_NDVI.couple_NDVI()`, `fast_output_json1.single_output_json1()` |
| **P3** | 通过 HTTP 客户端将识别结果上传至云平台第二页 | `upload.get_token()`, `upload.first_json_upload()` |
| **P4** | 生成空斑边缘坐标（JSON2），融合多视角数据，规划补播路径并上传 | `fast_output_json2.single_process_image()`, `second_analysis_main()` |

---

## 🔄 处理流程

```
NIR 波段 .TIF ─┐
                ├──▶ ORB 特征对齐 ──▶ NDVI 计算 ──▶ 伪彩色 NDVI 指数图
R  波段 .TIF ─┘                                                    │
                                                                   ▼
                                                        HSV 颜色阈值分割
                                                                   │
                                                                   ▼
                                                  轮廓检测与筛选（面积≥0.6㎡）
                                                                   │
                                          ┌────────────┬────────────┼────────────┐
                                          ▼            ▼            ▼            ▼
                                      空斑中心     空斑边缘     补播区域      补播航线
                                      坐标提取     坐标提取     融合与合并    路径点生成
                                      (JSON1)      (JSON2)     (最终区域)    (ZIP上传)
```

### 关键技术

| 技术 | 说明 |
|------|------|
| **NDVI 计算** | `(NIR - Red) / (NIR + Red)` 逐像素计算归一化植被指数 |
| **图像对齐** | ORB 特征检测 + RANSAC 仿射变换，将 R 波段对齐至 NIR 波段 |
| **空斑检测** | HSV 颜色阈值分割（针对 NDVI 伪彩色图中的蓝色裸土区域） |
| **几何定位** | 高斯-克吕格投影（UTM）↔ WGS84 经纬度互转，通过地面采样距离（GSD）实现像素坐标到世界坐标的映射 |
| **多视角融合** | 基于特征向量相似度匹配，将不同视角观测到的同一空斑进行平均融合 |

---

## 📁 项目结构

```
Grassland_Gap_Reseeding/
├── README.md                           # 本文件 — 项目说明文档
├── requirements.txt                    # Python 依赖清单
├── .gitignore                          # Git 忽略规则
├── LICENSE                             # 许可证
│
├── src/                                # 核心源代码（扁平结构保证模块间 import 兼容）
│   ├── main_http_server_1+2.py         # 🏁 主入口：四进程 FastAPI 服务器
│   ├── main_http_server_1+2_improved.py# 改进版（CORS、日志、UDP支持）
│   ├── second_analysis_main.py         # 补播分析模块入口
│   ├── file_NDVI.py                    # NDVI 指数图合成
│   ├── fast_output_json1.py            # 一次分析：空斑中心识别 → JSON1
│   ├── fast_output_json2.py            # 二次分析：空斑边缘检测 → JSON2
│   ├── get_attribute.py                # 读取 EXIF/XMP 元数据（高度、航向、焦距等）
│   ├── getdistance.py                  # 像素距离及方位角计算
│   ├── getGPS.py                       # 从 EXIF 提取 GPS 坐标
│   ├── getposition.py                  # 坐标系转换（GPS ↔ UTM 高斯平面）
│   ├── update_epsg_id.py               # 根据经度自动选择 EPSG 投影带号
│   ├── plot_json_image.py              # 多视角空斑融合与补播区域合并
│   ├── reseed_param.py                 # 补播参数宏定义
│   ├── reseed_points_genaration.py     # 补播路径点生成
│   ├── get_width.py                    # 多边形宽度计算与最佳航向
│   ├── get_list.py                     # 路径点列表组织输出
│   ├── upload.py                       # 云平台 HTTP 上传客户端
│   ├── json2tfw.py                     # JSON → .tfw 世界文件转换工具
│   ├── generate_pseudo_multispectral.py# 测试图像生成器
│   └── test_local_images.py            # 本地批量测试脚本
│
├── config/                             # 配置文件目录
│   ├── ENU_O_epsg_id.json              # EPSG 投影带号（自动更新）
│   ├── c_model2pix_size.xlsx           # 相机型号 → 像元尺寸对照表
│   ├── name_flights.json               # 默认无人机/架次信息
│   └── second_analysis_request.json    # 二次分析请求示例
│
├── tests/                              # 测试与仿真脚本
│   ├── test_f_pic_http_client.py       # 模拟无人机顺序发送图片
│   ├── test_f_json_http_client.py      # 模拟 JSON 上传客户端
│   ├── test_s_json_http_client.py      # 二次 JSON 上传测试
│   ├── test_http_server_1.py           # 进程1单测（接收）
│   ├── test_http_server_2.py           # 进程2单测（处理）
│   ├── test_http_server_1+2.py         # 联合进程测试
│   ├── test_upload.py                  # 上传模块测试
│   ├── test_cloudplatform.py           # 云平台集成测试
│   ├── test_8082.py                    # API 端口连通性测试
│   └── test_upload.py                  # 上传模块测试
│
├── examples/
│   └── images/                         # 测试图片目录（占位）
│       └── README.md
│
├── legacy/                             # 原始备份文件（原样保留，未做任何修改）
│   ├── main_server.py
│   ├── single_upload.py
│   ├── main_http_server_1+2_0.py
│   ├── main_http_server_1+2 copy.py
│   ├── readme.md                       # 原始中文说明
│   └── test_*.py                       # 原始版本测试脚本
│
└── docs/
    └── readme_original_zh.md           # 原始项目说明文档（中文）
```

### 运行时的文件目录结构

服务器接收图片后，在磁盘上按以下结构组织数据：

```
{任务基目录}/
├── UAV1-FLIGHT1-{时间戳}/       # 以"无人机名-架次名-时间戳"命名，保证唯一性
│   ├── DJI_20240601_0001_MS_NIR.TIF   # 原始近红外波段
│   ├── DJI_20240601_0001_MS_R.TIF     # 原始红波段
│   ├── DJI_20240601_0001_F.JPG        # 合成的 NDVI 伪彩色图
│   ├── first_json/
│   │   ├── DJI_20240601_0001_F.JPG    # 空斑标注识别图
│   │   └── DJI_20240601_0001_F.json   # 空斑信息（JSON1）
│   └── second_json/
│       ├── DJI_20240601_0001_F_2.json # 空斑边缘坐标（JSON2）
│       ├── final_area_endpoints.json  # 融合后的补播区域端点
│       ├── 补播图.png                  # 补播区域可视化图
│       └── gap_points_{时间戳}.zip     # 可上传的补播路径点
├── UAV1-FLIGHT2-{时间戳}/
└── ...
```

---

## 🚀 安装指南

```bash
# 1. 克隆仓库
git clone https://github.com/PolarisGC/Grassland_Gap_Reseeding.git
cd Grassland_Gap_Reseeding

# 2. （推荐）创建虚拟环境
python -m venv venv
# Linux/Mac:
source venv/bin/activate
# Windows:
# .\venv\Scripts\activate

# 3. 安装依赖
pip install -r requirements.txt
```

---

## 💻 使用说明

### 启动算法服务器

```bash
cd src
python main_http_server_1+2.py
```

默认启动在 `http://192.168.199.228:5000`，如需修改请编辑 `src/main_http_server_1+2.py` 中的 `host` 和 `port` 变量。

### 无人机发送图片

无人机遥控器将 NIR 和 R 波段 `.TIF` 图片通过 HTTP POST 发送至服务器：

```bash
# 请求地址
POST http://<服务器IP>:5000/upload

# 示例（curl）
curl -X POST http://192.168.199.228:5000/upload \
  -F "file=@DJI_20240601_0001_MS_NIR.TIF"
curl -X POST http://192.168.199.228:5000/upload \
  -F "file=@DJI_20240601_0001_MS_R.TIF"
```

服务器会自动配对 NIR 和 R 波段图片，配对成功即触发后续处理流程。

### 本地测试

```bash
cd src

# 第一步：生成测试用伪多光谱图
python generate_pseudo_multispectral.py

# 第二步：运行本地测试流水线
python test_local_images.py
```

### 模拟图片发送

```bash
cd src
python test_f_pic_http_client.py   # 模拟无人机按顺序向服务器发送图片
```

---

## ⚙️ 配置说明

### 服务器参数

在 `src/main_http_server_1+2.py` 中配置：

| 参数 | 默认值 | 说明 |
|------|--------|------|
| `host` | `192.168.199.228` | 服务器绑定 IP |
| `port` | `5000` | 服务器端口 |
| `base_path` | `./images` | 任务数据存储根目录 |
| `login_url` | `http://8.148.10.90:8082/...` | 云平台登录 API |
| `first_upload_url` | `http://8.148.10.90:8082/...` | 一次分析上传地址 |
| `second_upload_url` | `http://8.148.10.90:8082/...` | 二次分析上传地址 |
| `usr_id` / `password` | `tester` / `***` | 云平台登录凭证 |
| `initial_latitude/longitude` | `23.1657 / 113.3494` | RTK 原点坐标 |

### HSV 颜色阈值

在 `fast_output_json1.py` 和 `fast_output_json2.py` 中调整 HSV 阈值以适应不同草地条件：

```python
# 默认：蓝色谱段（NDVI 伪彩色图中裸土的颜色）
lower_color = np.array([90, 50, 50])
upper_color = np.array([130, 255, 255])
```

如果空斑在 NDVI 图中呈现黄色或红色，可切换注释掉的备选阈值。

### 补播参数

在 `src/reseed_param.py` 中定义：

| 参数 | 默认值 | 说明 |
|------|--------|------|
| `UAV_Velocity` | 5 m/s | 无人机飞行速度 |
| `UAV_Height` | 5 m | 无人机相对地面高度 |
| `Seed_Airband_Width` | 2 m | 草种航带宽度 |
| `seeding_density` | 112 粒/㎡ | 播种密度 |
| `single_reseed_circle_square` | 10000 ㎡ | 单点/连续区域阈值 |

---

## 🧪 测试

| 脚本 | 用途 |
|------|------|
| `test_f_pic_http_client.py` | 模拟无人机顺序发送图片 |
| `test_f_json_http_client.py` | 模拟 JSON 上传 |
| `test_http_server_1.py` | 测试图片接收进程 |
| `test_http_server_2.py` | 测试图片处理进程 |
| `test_upload.py` | 测试云平台上传 |
| `test_local_images.py` | 本地全流程测试 |
| `test_cloudplatform.py` | 云平台集成测试 |

### 生成测试图像

```bash
cd src
python generate_pseudo_multispectral.py
```

这会生成带绿色草地背景和蓝色圆形"空斑"的合成 `_F.JPG` 测试图像。

---

## 📦 依赖清单

| 包 | 用途 |
|----|------|
| `fastapi` + `uvicorn` | HTTP 服务器框架 |
| `opencv-python` | 图像处理（特征匹配、轮廓检测） |
| `numpy` | 科学计算 |
| `pyexiv2` / `exifread` | EXIF/XMP 元数据读取 |
| `pyproj` | 坐标系转换（WGS84 ↔ UTM） |
| `Pillow` | 图像读写 |
| `openpyxl` | Excel 文件解析（相机像元尺寸） |
| `matplotlib` | 数据可视化与补播图生成 |
| `scipy` | 曲线拟合与空间计算 |
| `shapely` | 多边形几何操作（合并、求交） |
| `requests` | HTTP 请求（云平台上传） |

完整依赖见 [`requirements.txt`](./requirements.txt)。

