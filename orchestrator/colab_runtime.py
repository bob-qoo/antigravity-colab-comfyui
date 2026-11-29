"""
Colab Runtime Manager
Manages Colab VM lifecycle using official Colab CLI
"""

import subprocess
import time
from typing import Optional, Dict, Any
from enum import Enum


class RuntimeState(Enum):
    """Colab Runtime states"""
    UNKNOWN = "unknown"
    STARTING = "starting"
    RUNNING = "running"
    STOPPED = "stopped"
    ERROR = "error"


class ColabRuntime:
    """Manages a single Colab Runtime instance"""
    
    def __init__(self, session_name: str = "gpu-agent", gpu: str = "L4"):
        """
        Initialize Colab Runtime manager
        
        Args:
            session_name: Unique session name
            gpu: GPU type (T4, L4, A100)
        """
        self.session_name = session_name
        self.gpu = gpu
        self.state = RuntimeState.UNKNOWN
    
    def start(self) -> Dict[str, Any]:
        """
        Start Colab Runtime
        
        Returns:
            Runtime info including connection details
        """
        print(f"🚀 Starting Colab Runtime: {self.session_name} (GPU: {self.gpu})")
        self.state = RuntimeState.STARTING
        
        try:
            # Start runtime using Colab CLI
            cmd = ["colab", "new", "-s", self.session_name, "--gpu", self.gpu]
            result = subprocess.run(cmd, capture_output=True, text=True, check=True)
            
            print(f"✅ Runtime started: {result.stdout}")
            self.state = RuntimeState.RUNNING
            
            return {
                "status": "running",
                "session_name": self.session_name,
                "gpu": self.gpu,
                "output": result.stdout,
            }
        except subprocess.CalledProcessError as e:
            self.state = RuntimeState.ERROR
            error_msg = f"Failed to start runtime: {e.stderr}"
            print(f"❌ {error_msg}")
            raise RuntimeError(error_msg) from e
    
    def exec(self, script: str, timeout: int = 300) -> str:
        """
        Execute Python script on Colab Runtime
        
        Args:
            script: Python code to execute
            timeout: Execution timeout in seconds
        
        Returns:
            Script output
        """
        if self.state != RuntimeState.RUNNING:
            raise RuntimeError(f"Runtime not running (state: {self.state})")
        
        print(f"📝 Executing script on {self.session_name}...")
        
        try:
            result = subprocess.run(
                ["colab", "exec", "-s", self.session_name],
                input=script,
                text=True,
                capture_output=True,
                timeout=timeout,
                check=True,
            )
            return result.stdout
        except subprocess.TimeoutExpired as e:
            raise TimeoutError(f"Script execution timed out after {timeout}s") from e
        except subprocess.CalledProcessError as e:
            raise RuntimeError(f"Script execution failed: {e.stderr}") from e
    
    def upload(self, local_path: str, remote_path: str) -> None:
        """
        Upload file to Colab Runtime
        
        Args:
            local_path: Local file path
            remote_path: Remote file path on Colab
        """
        if self.state != RuntimeState.RUNNING:
            raise RuntimeError(f"Runtime not running (state: {self.state})")
        
        print(f"📤 Uploading {local_path} → {remote_path}")
        
        cmd = ["colab", "upload", "-s", self.session_name, local_path, remote_path]
        subprocess.run(cmd, check=True)
    
    def download(self, remote_path: str, local_path: str) -> None:
        """
        Download file from Colab Runtime
        
        Args:
            remote_path: Remote file path on Colab
            local_path: Local file path
        """
        if self.state != RuntimeState.RUNNING:
            raise RuntimeError(f"Runtime not running (state: {self.state})")
        
        print(f"📥 Downloading {remote_path} → {local_path}")
        
        cmd = ["colab", "download", "-s", self.session_name, remote_path, local_path]
        subprocess.run(cmd, check=True)
    
    def mount_drive(self) -> None:
        """Mount Google Drive to /content/drive"""
        if self.state != RuntimeState.RUNNING:
            raise RuntimeError(f"Runtime not running (state: {self.state})")
        
        print("📁 Mounting Google Drive...")
        cmd = ["colab", "drivemount", "-s", self.session_name]
        subprocess.run(cmd, check=True)
    
    def stop(self) -> None:
        """Stop and destroy Colab Runtime"""
        print(f"🛑 Stopping Colab Runtime: {self.session_name}")
        
        try:
            cmd = ["colab", "stop", "-s", self.session_name]
            subprocess.run(cmd, check=True)
            self.state = RuntimeState.STOPPED
            print("✅ Runtime stopped")
        except subprocess.CalledProcessError as e:
            print(f"⚠️ Failed to stop runtime: {e.stderr}")
            raise
    
    def __enter__(self):
        """Context manager: start runtime"""
        self.start()
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager: stop runtime (auto cleanup)"""
        self.stop()


def start_comfyui_on_colab(runtime: ColabRuntime) -> str:
    """
    Start ComfyUI on Colab Runtime with Cloudflare Tunnel
    
    Args:
        runtime: ColabRuntime instance
    
    Returns:
        Public ComfyUI URL
    """
    script = """
import os
import subprocess
import time
import re

# Install ComfyUI if not exists
if not os.path.exists("/content/ComfyUI"):
    subprocess.run(["git", "clone", "https://github.com/comfyanonymous/ComfyUI.git", "/content/ComfyUI"], check=True)
    subprocess.run(["pip", "install", "-r", "/content/ComfyUI/requirements.txt"], check=True)

# Download cloudflared
if not os.path.exists("/usr/local/bin/cloudflared"):
    subprocess.run([
        "curl", "-fsSL",
        "https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-linux-amd64",
        "-o", "/usr/local/bin/cloudflared"
    ], check=True)
    os.chmod("/usr/local/bin/cloudflared", 0o755)

# Start ComfyUI in background
comfy_proc = subprocess.Popen(
    ["python3", "/content/ComfyUI/main.py", "--listen", "127.0.0.1", "--port", "8188"],
    stdout=subprocess.PIPE,
    stderr=subprocess.STDOUT,
)

# Wait for ComfyUI to be ready
time.sleep(10)

# Start Cloudflare Tunnel
tunnel_proc = subprocess.Popen(
    ["/usr/local/bin/cloudflared", "tunnel", "--url", "http://127.0.0.1:8188"],
    stdout=subprocess.PIPE,
    stderr=subprocess.STDOUT,
    text=True,
)

# Extract public URL
public_url = None
for line in tunnel_proc.stdout:
    match = re.search(r"https://[a-z0-9-]+\\.trycloudflare\\.com", line)
    if match:
        public_url = match.group(0)
        break
    time.sleep(0.1)

if public_url:
    print(f"COMFYUI_URL={public_url}")
else:
    print("ERROR: Failed to get public URL")
"""
    
    output = runtime.exec(script, timeout=180)
    
    # Extract URL from output
    for line in output.splitlines():
        if line.startswith("COMFYUI_URL="):
            return line.split("=", 1)[1]
    
    raise RuntimeError("Failed to start ComfyUI on Colab")
