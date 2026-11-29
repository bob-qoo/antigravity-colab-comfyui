# Antigravity GPU Agent MCP Server

MCP Server for Antigravity to control ComfyUI on Google Colab for I2V and T2V video generation.

## Installation

```bash
pip install -e .
```

## Configuration

Set ComfyUI URL (from Cloudflare Tunnel):

```bash
export COMFYUI_URL="https://xxxx.trycloudflare.com"
```

## Available Tools

### `video_generate_i2v`

Generate video from image using MiniMax H3 I2V.

**Parameters:**
- `image_path` (str): Path to input image
- `prompt` (str): Text description
- `duration` (int): Video duration in seconds (default 8)
- `resolution` (str): Video resolution (default "1920x1080")
- `fps` (int): Frames per second (default 24)
- `seed` (int): Random seed (default 42)
- `steps` (int): Sampling steps (default 25)
- `cfg` (float): CFG scale (default 4.5)

**Returns:** Job submission result with `prompt_id`

### `video_generate_t2v`

Generate video from text using MiniMax H3 T2V.

**Parameters:**
- `prompt` (str): Text description
- `duration` (int): Video duration in seconds (default 8)
- `resolution` (str): Video resolution (default "1920x1080")
- `fps` (int): Frames per second (default 24)
- `seed` (int): Random seed (default 42)
- `steps` (int): Sampling steps (default 25)
- `cfg` (float): CFG scale (default 4.5)

**Returns:** Job submission result with `prompt_id`

### `job_status`

Check status of a ComfyUI job.

**Parameters:**
- `prompt_id` (str): ComfyUI prompt ID

**Returns:** Job status and progress

### `artifact_download`

Download generated video from ComfyUI.

**Parameters:**
- `prompt_id` (str): ComfyUI prompt ID
- `output_dir` (str): Local output directory (default "./outputs")

**Returns:** Downloaded file paths

## Usage in Antigravity

1. Start MCP server:
   ```bash
   python mcp/server.py
   ```

2. In Antigravity, use natural language:
   ```
   使用图片 product01.png 生成一个 8 秒 1080p 的产品宣传视频，镜头缓慢推进
   ```

   Antigravity will automatically call `video_generate_i2v` with appropriate parameters.
