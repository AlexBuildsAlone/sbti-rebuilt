import subprocess, os, time, urllib.request

# RunJobs App Container Init Script
# 一键部署 SBTI · 人格评判大师版

REPO_URL = "https://github.com/AlexBuildsAlone/sbti-rebuilt.git"

app_dir = "/home/user/app"
port = args.get("port", 8080)

# 1. 克隆 / 更新代码
progress("正在拉取 SBTI 重构版代码...")
if not os.path.exists(app_dir):
    subprocess.run(["git", "clone", REPO_URL, app_dir], check=True)
else:
    subprocess.run(["git", "pull"], cwd=app_dir, check=True)

# 2. 安装 Python 依赖
progress("正在安装 Python 依赖（flask + openai）...")
subprocess.run(
    ["pip", "install", "-q", "-r", "requirements.txt"],
    cwd=app_dir,
    check=True,
)

# 3. 启动 Flask 应用
# OPENAI_API_KEY / OPENAI_BASE_URL 由 RunJobs App Container 自动注入
progress("正在启动人格评判大师...")
print(call_tool(
    "exec",
    command="python app.py",
    cwd=app_dir,
    env={"PORT": str(port)},
    detach=True,
))

# 4. 暴露端口
progress("正在暴露端口...")
print(server_tool("create_port_preview", port=port, label="SBTI · 人格评判大师版"))

# 5. 等待服务就绪
progress("等待服务就绪...")
for i in range(20):
    try:
        urllib.request.urlopen(f"http://localhost:{port}/")
        break
    except Exception:
        progress(f"等待服务启动... ({(i+1)*2}s)")
        time.sleep(2)

progress("SBTI · 人格评判大师版已就绪!")
print("打开链接即可体验。原版是曼哈顿距离贴标签，这一版把评判换成了注入了心理学 skills 的 AI Agent。")
