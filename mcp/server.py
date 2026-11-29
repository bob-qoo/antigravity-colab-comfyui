#!/usr/bin/env python3
"""
MCP Server for Antigravity GPU Agent
Provides high-level tools for I2V and T2V video generation via ComfyUI on Colab
"""

import json
import os
import sys
from typing import Any, Dict, Optional

# MCP SDK (will be installed via pip)
try:
    from mcp.server import Server
    from mcp.server.stdio import stdio_server
    from mcp.types import Tool, TextContent
except ImportError:
    print("Error: MCP SDK not installed. Run: pip install mcp", file=sys.stderr)
    sys.exit(1)

app = Server("antigravity-gpu-agent")

# ComfyUI API endpoint (from Cloudflare Tunnel)
COMFYUI_URL = os.getenv("COMFYUI_URL", "http://localhost:8188")


def load_workflow(workflow_path: str) -> Dict[str, Any]:
    """Load ComfyUI API workflow JSON"""
    with open(workflow_path, "r", encoding="utf-8") as f:
        return json.load(f)


def submit_to_comfyui(workflow: Dict[str, Any]) -> Dict[str, Any]:
    """Submit workflow to ComfyUI API"""
    import urllib.request
    
    payload = {"prompt": workflow}
    data = json.dumps(payload).encode("utf-8")
    
    req = urllib.request.Request(
        f"{COMFYUI_URL}/prompt",
        data=data,
        headers={"Content-Type": "application/json"},
    )
    
    with urllib.request.urlopen(req) as resp:
        return json.loads(resp.read().decode("utf-8"))


@app.tool()
async def video_generate_i2v(
    image_path: str,
    prompt: str,
    duration: int = 8,
    resolution: str = "1920x1080",
    fps: int = 24,
    seed: int = 42,
    steps: int = 25,
    cfg: float = 4.5,
) -> list[TextContent]:
    """
    Generate video from image using MiniMax H3 I2V
    
    Args:
        image_path: Path to input image (local or ComfyUI input/)
        prompt: Text description of the video
        duration: Video duration in seconds (default 8)
        resolution: Video resolution (default 1920x1080)
        fps: Frames per second (default 24)
        seed: Random seed (default 42)
        steps: Sampling steps (default 25)
        cfg: CFG scale (default 4.5)
    
    Returns:
        Job submission result with prompt_id
    """
    # Load I2V workflow template
    workflow_path = os.path.join(
        os.path.dirname(__file__), "..", "workflows", "minimax_h3_i2v_api.json"
    )
    workflow = load_workflow(workflow_path)
    
    # Update workflow parameters
    workflow["1"]["inputs"]["image"] = image_path
    workflow["3"]["inputs"]["prompt"] = prompt
    workflow["3"]["inputs"]["duration"] = duration
    workflow["3"]["inputs"]["resolution"] = resolution
    workflow["3"]["inputs"]["fps"] = fps
    workflow["3"]["inputs"]["seed"] = seed
    workflow["3"]["inputs"]["steps"] = steps
    workflow["3"]["inputs"]["cfg"] = cfg
    
    # Submit to ComfyUI
    result = submit_to_comfyui(workflow)
    
    return [
        TextContent(
            type="text",
            text=json.dumps(
                {
                    "status": "submitted",
                    "prompt_id": result.get("prompt_id"),
                    "message": f"I2V job submitted successfully. Prompt ID: {result.get('prompt_id')}",
                },
                indent=2,
            ),
        )
    ]


@app.tool()
async def video_generate_t2v(
    prompt: str,
    duration: int = 8,
    resolution: str = "1920x1080",
    fps: int = 24,
    seed: int = 42,
    steps: int = 25,
    cfg: float = 4.5,
) -> list[TextContent]:
    """
    Generate video from text using MiniMax H3 T2V
    
    Args:
        prompt: Text description of the video
        duration: Video duration in seconds (default 8)
        resolution: Video resolution (default 1920x1080)
        fps: Frames per second (default 24)
        seed: Random seed (default 42)
        steps: Sampling steps (default 25)
        cfg: CFG scale (default 4.5)
    
    Returns:
        Job submission result with prompt_id
    """
    # Load T2V workflow template
    workflow_path = os.path.join(
        os.path.dirname(__file__), "..", "workflows", "minimax_h3_t2v_api.json"
    )
    workflow = load_workflow(workflow_path)
    
    # Update workflow parameters
    workflow["2"]["inputs"]["text"] = prompt
    workflow["3"]["inputs"]["duration"] = duration
    workflow["3"]["inputs"]["resolution"] = resolution
    workflow["3"]["inputs"]["fps"] = fps
    workflow["3"]["inputs"]["seed"] = seed
    workflow["3"]["inputs"]["steps"] = steps
    workflow["3"]["inputs"]["cfg"] = cfg
    
    # Submit to ComfyUI
    result = submit_to_comfyui(workflow)
    
    return [
        TextContent(
            type="text",
            text=json.dumps(
                {
                    "status": "submitted",
                    "prompt_id": result.get("prompt_id"),
                    "message": f"T2V job submitted successfully. Prompt ID: {result.get('prompt_id')}",
                },
                indent=2,
            ),
        )
    ]


@app.tool()
async def job_status(prompt_id: str) -> list[TextContent]:
    """
    Check status of a ComfyUI job
    
    Args:
        prompt_id: ComfyUI prompt ID from video_generate_i2v or video_generate_t2v
    
    Returns:
        Job status and progress
    """
    import urllib.request
    
    req = urllib.request.Request(f"{COMFYUI_URL}/history/{prompt_id}")
    
    with urllib.request.urlopen(req) as resp:
        history = json.loads(resp.read().decode("utf-8"))
    
    if prompt_id not in history:
        return [
            TextContent(
                type="text",
                text=json.dumps(
                    {"status": "not_found", "message": f"Job {prompt_id} not found"},
                    indent=2,
                ),
            )
        ]
    
    job = history[prompt_id]
    status = job.get("status", {})
    
    return [
        TextContent(
            type="text",
            text=json.dumps(
                {
                    "status": "completed" if status.get("completed") else "running",
                    "prompt_id": prompt_id,
                    "progress": status.get("progress", 0),
                    "outputs": job.get("outputs", {}),
                },
                indent=2,
            ),
        )
    ]


@app.tool()
async def artifact_download(prompt_id: str, output_dir: str = "./outputs") -> list[TextContent]:
    """
    Download generated video from ComfyUI
    
    Args:
        prompt_id: ComfyUI prompt ID
        output_dir: Local output directory (default ./outputs)
    
    Returns:
        Downloaded file paths
    """
    import urllib.request
    
    os.makedirs(output_dir, exist_ok=True)
    
    # Get job history
    req = urllib.request.Request(f"{COMFYUI_URL}/history/{prompt_id}")
    with urllib.request.urlopen(req) as resp:
        history = json.loads(resp.read().decode("utf-8"))
    
    if prompt_id not in history:
        return [
            TextContent(
                type="text",
                text=json.dumps(
                    {"status": "error", "message": f"Job {prompt_id} not found"},
                    indent=2,
                ),
            )
        ]
    
    job = history[prompt_id]
    outputs = job.get("outputs", {})
    
    downloaded_files = []
    
    # Download video files
    for node_id, node_output in outputs.items():
        if "videos" in node_output:
            for video in node_output["videos"]:
                filename = video["filename"]
                subfolder = video.get("subfolder", "")
                
                # Download file
                video_url = f"{COMFYUI_URL}/view?filename={filename}&subfolder={subfolder}"
                local_path = os.path.join(output_dir, filename)
                
                urllib.request.urlretrieve(video_url, local_path)
                downloaded_files.append(local_path)
    
    return [
        TextContent(
            type="text",
            text=json.dumps(
                {
                    "status": "success",
                    "files": downloaded_files,
                    "message": f"Downloaded {len(downloaded_files)} file(s)",
                },
                indent=2,
            ),
        )
    ]


async def main():
    """Run MCP server"""
    async with stdio_server() as (read_stream, write_stream):
        await app.run(read_stream, write_stream, app.create_initialization_options())


if __name__ == "__main__":
    import asyncio
    
    asyncio.run(main())
