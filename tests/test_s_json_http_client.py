import requests  
  
# 配置上传文件的URL  
upload_url = 'http://192.168.199.186:5000/upload_flights_second'  # Flask服务器的URL  
file_path = r'F:\草地demo\主要方案\second_analysis_request.json'  # 要上传的文件的路径  
  
# 发送POST请求并上传文件  
with open(file_path, 'rb') as file:  
    files = {'second_analysis_request': file}  # 注意这里不需要指定文件名、内容类型和文件名  
    response = requests.post(upload_url, files=files)  
  
# 检查响应状态码并打印结果  
if response.status_code == 200:  
    print('文件上传成功！')  
    print(response.text)  # 打印返回的文本内容，如果服务器返回JSON，你可以使用response.json()  
else:  
    print(f'文件上传失败，状态码：{response.status_code}')  
    print(response.text)  # 打印返回的文本内容