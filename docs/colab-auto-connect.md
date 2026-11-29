# Colab VM 自动连接方案

## 核心发现

Google 提供 **官方 Colab API** 和 **Colab CLI**，可以程序化启动/管理 Runtime。

## 两种实现方式

### 方式 A：使用官方 Colab CLI（推荐 MVP）

**优点：**
- 官方支持，稳定可靠
- 封装了 OAuth2 认证
- 支持 GPU 选择、文件传输、Drive 挂载

**缺点：**
- 需要本地安装 CLI
- 首次需要浏览器 OAuth2 认证

**实现：**

```python
import subprocess

def start_colab_runtime(session_name: str, gpu: str = "L4"):
    """启动 Colab Runtime"""
    cmd = ["colab", "new", "-s", session_name, "--gpu", gpu]
    subprocess.run(cmd, check=True)

def exec_on_colab(session_name: str, script: str):
    """在 Colab 上执行脚本"""
    result = subprocess.run(
        ["colab", "exec", "-s", session_name],
        input=script,
        text=True,
        capture_output=True,
    )
    return result.stdout

def stop_colab_runtime(session_name: str):
    """停止 Colab Runtime"""
    cmd = ["colab", "stop", "-s", session_name]
    subprocess.run(cmd, check=True)
```

### 方式 B：直接调用 REST API

**优点：**
- 无外部依赖
- 完全程序化

**缺点：**
- 需要自己管理 OAuth2 token
- API 是 v1beta，可能变化

**实现：**

```python
import requests
from google.auth import default
from google.auth.transport.requests import Request

def create_runtime(gpu: str = "L4"):
    """使用 REST API 创建 Runtime"""
    credentials, project = default()
    credentials.refresh(Request())
    
    url = "https://colaboratory.googleapis.com/v1beta/runtimes"
    headers = {
        "Authorization": f"Bearer {credentials.token}",
        "Content-Type": "application/json",
    }
    payload = {
        "runtimeSpec": {
            "variant": "VARIANT_GPU",
            "accelerator": gpu,
        }
    }
    
    response = requests.post(url, headers=headers, json=payload)
    return response.json()
```

## 推荐架构（MVP）

```
Antigravity Agent
       ↓
MCP Server (本地)
       ↓
Orchestrator (本地 Python)
       ↓
   Colab CLI (官方)
       ↓
Colab Runtime (GPU)
       ↓
   ComfyUI + MiniMax H3
```

### 关键流程

1. **用户请求**：Antigravity 接收自然语言任务
2. **MCP 调用**：调用 `video_generate_i2v` 或 `video_generate_t2v`
3. **Orchestrator 决策**：
   - 检查是否有活跃 Runtime
   - 如果没有，使用 Colab CLI 启动新 Runtime
   - 选择 GPU（L4/A100）
4. **执行**：
   - 在 Colab 上启动 ComfyUI
   - 提交 workflow
   - 等待完成
5. **清理**：任务完成后自动停止 Runtime（节省 quota）

## 首次认证

Colab CLI 首次使用需要浏览器 OAuth2 认证：

```bash
# 用户手动执行一次
gcloud auth application-default login
```

之后 CLI 会自动管理 token 刷新。

## 完全无人值守（未来）

如果需要完全无人值守：
1. 使用 Service Account（需要 Google Workspace）
2. 或者使用长期有效的 refresh token

## 成本优化

```python
# 任务完成后立即释放
try:
    result = generate_video(...)
finally:
    stop_colab_runtime(session_name)
```

## 待验证

- [ ] Colab CLI 是否支持 ComfyUI 长时间运行（>1小时）
- [ ] Runtime 断线重连机制
- [ ] GPU 可用性（Pro 账号 L4/A100 排队情况）
- [ ] 大文件上传/下载速度
