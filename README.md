# 代码缺陷检测项目
web/backend 后端
web/frontend 前端
sys.tar 工具端的docker镜像

## 后端

进入到backend目录

```bash
cd web/backend
```

### 安装依赖

```bash
pip install -r requirements.txt
```

### 修改 config.py

修改`config.py`文件的`docker_api_url`

docker_api_url: str = "http://xxx.xxx.xxx.xxx:5000"


### 启动后端

```bash
python run.py
```

## 前端

进入到frontend目录

```bash
cd web/frontend
```

### 安装依赖

```bash
npm install
```

### 启动前端

```bash
npm run dev
```

## 工具端

```bash
# 加载镜像
sudo docker load -i sys.tar
sudo docker run -it -p 5000:5000 sys bash
cd ../sys2
./start_api.sh
```

