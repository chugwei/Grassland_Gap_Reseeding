1.声明：
   本代码适用于退化草地空斑智能识别与无人机补播项目，仅供LuLab内部学习和使用，严禁外泄！

2. 代码逻辑实现：
     算法服务器端：
       根据空斑在NDVI指数图上的颜色与草地差异较大，使用颜色阈值准确识别并获取空斑的像素坐标，利用无人机90°俯视定位模型将像素坐标转为相对于无人机的机体坐标,
       结合无人机RTK定位（无人机机体坐标系原点也是世界坐标中的一点）得到空斑的世界坐标。由于单张图片得出的空斑坐标定位误差较大（>=60cm），因此需用通过多张图片平均定位误差，
       且由定位实验得知当目标点仅被两段航线拍摄时的定位精度最高（<25cm）。
   
3. 代码语言：
     算法服务器端的实现统一使用python语言。

4. 代码设计思路：
     算法服务器端的实现采用模块化设计，分为图片识别与定位模块、主控模块和补播计算模块。

6. 代码整体结构说明：
     (原点、定位共用部分)ENU_O_epsg_id.json 存储了由经度变换得出的EPSG投影坐标系名；
     c_model2pix_size.xlsx 存储了DJI M3M相机的可将光波段和多光谱波段的相机尺寸（可拓展）；
     file_NDVI.py将同一时刻拍摄的红波段和近红外波段的图片（_R.TIF&_NIR.TIF)合成为NDVI指数图（8位伪彩色）；
     get_attribute.py，get_distance.py，get_GPS.py，getposition.py 为无人机90°俯仰角的定位模型的流程处理文件，其中get_attribute.py从NDVI指数图的EXIF中得到无人机的POS信息，
     get_distance.py将空斑从像素坐标转换到机体坐标,get_GPS.py获取拍摄时无人机的世界坐标（经纬度）,getposition.py将空斑的机身坐标转为世界坐标（经纬度->EPSG投影坐标->经纬度）；
     fast_output_json1.py可从NDVI指数图中生成空斑的识别图和含空斑定位信息的_1.json文件；
     main_http_server_1+2.py 为算法服务器端主要入口函数，内含4个进程，并通过全局队列实现不同进程间的通信与数据传递。主进程:从遥控器中接收无人机的NIR波段和R波段图片。
     第2进程：合成NIR波段和R波段图片为NDVI指数图，并从指示图中识别空斑得到识别图和_1.json文件。
     第3进程：通过http 客户端上传识别图和JSON1文件。
     第4进程：通过管道接收合成后的NDVI指数图，并分析得出_2.json；
     fast_output_json2.py 从NDVI指数图中生成空斑边缘的EPSG投影坐标；
     plot_json_image.py 的作用是根据/second_json文件夹下的_2.json将不同视角观测到的同一个空斑进行坐标融合，得到整个巡检区域全部空斑的中心点坐标和边缘角点坐标；
     reseed_param.py 用于声明无人机投放点坐标计算所需的各个变量；
     reseed_points_genaration.py 的功能是从最终确定的空斑中，生成补播区域和补播路径点；
     second_analysis_main.py 是补播模块的主要入口函数，生成空斑补播路径点，并上传至云平台第三页；
     test_f_json_http_client.py/test_f_pic_http_client.py 为模拟无人机按顺序向算法服务器发送图片的发送测试程序；
     update_epsg_id.py 通过原点所处的经度判断，更新 (原点、定位共用部分)ENU_O_epsg_id.json 中EPSG投影坐标系的投影坐标系名；
     upload.py 的功能是实现空斑识别图和_1.json文件上传至云平台第二页。

7. 代码内部结构说明：
   全部文件的从上到下的顺序为：头文件->参数变量->文件构造函数->.py文件测试接口，95%的代码完成标准化注释。
   注意，test_f_json_http_client.py/test_f_pic_http_client.py 是算法服务器端完整功能的测试接口。

8. 算法服务器执行任务的文件结构目录：
     |________| 任务基目录
       |________| UAV1-FLIGHT1-timestamp    ------以无人机名-架次名-时间戳的格式命名，具有唯一性，用于接收无人机发送的图片
         |________|first_json     --------用于存放_1.json
         |________|second_json    --------用于存放_2.json
       |________| UAV1-FLIGHT2-timestamp
         |________|first_json
         |________|second_json
       |________| UAV2-FLIGHT1-timestamp
         |________|first_json
         |________|second_json
       |________| UAV2-FLIGHT2-timestamp
         |________|first_json
         |________|second_json
        
10. 代码运行环境：
   以下环境仅供参考：
     系统：windows 11家庭中文版 ver.23H2
     python解释器：python 3.11.4 64-bit

11. 代码运行说明：
    修改任务路径、修改Http URL地址，运行main_http_server_1+2.py即可实现算法服务器端的各项功能。

10.目前存在的问题：
   算法服务器是基于DJI M3M无人机进行程序设计，如果是其他机型拍摄的草地图片格式与默认不符，则程序无法正常运行。

11.下一步更新计划：
   （1）原点的处理与云平台的传递流程。
   （2）扩大泛用性适配更多机型。
