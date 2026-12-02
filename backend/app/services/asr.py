"""讯飞语音听写（IAT）服务：小程序录音 mp3 -> 16kHz PCM -> 讯飞 WebSocket 转写。

个人开发者即可在讯飞开放平台（xfyun.cn）注册并开通"语音听写"服务，
在管理后台「系统配置」填入 AppID / APIKey / APISecret 后生效。
未配置时由上层接口返回明确提示，小程序语音输入降级为不可用。
"""
import asyncio
import base64
import hashlib
import hmac
import io
import json
import time
from urllib.parse import urlencode

import av
import websockets

IAT_HOST = "iat-api.xfyun.cn"
IAT_URL = f"wss://{IAT_HOST}/v2/iat"
FRAME_SIZE = 1280  # 16kHz/16bit 单声道下每帧 40ms 音频


class ASRError(RuntimeError):
    """语音识别失败（配置错误 / 网络错误 / 讯飞返回错误）。"""


def mp3_to_pcm16k(data: bytes) -> bytes:
    """用 PyAV 把 mp3/aac 等压缩音频解码重采样为 16kHz/16bit/单声道 PCM。"""
    container = av.open(io.BytesIO(data))
    resampler = av.AudioResampler(format="s16", layout="mono", rate=16000)
    out = bytearray()
    for frame in container.decode(audio=0):
        for rf in resampler.resample(frame):
            out.extend(rf.to_ndarray().reshape(-1).tobytes())
    return bytes(out)


def _build_url(api_key: str, api_secret: str) -> str:
    date_str = time.strftime("%a, %d %b %Y %H:%M:%S GMT", time.gmtime())
    sign_origin = f"host: {IAT_HOST}\ndate: {date_str}\nGET /v2/iat HTTP/1.1"
    signature = base64.b64encode(
        hmac.new(api_secret.encode(), sign_origin.encode(), hashlib.sha256).digest()
    ).decode()
    auth_origin = (
        f'api_key="{api_key}", algorithm="hmac-sha256", '
        f'headers="host date request-line", signature="{signature}"'
    )
    authorization = base64.b64encode(auth_origin.encode()).decode()
    return f"{IAT_URL}?{urlencode({'authorization': authorization, 'date': date_str, 'host': IAT_HOST})}"


async def _transcribe(pcm: bytes, appid: str, api_key: str, api_secret: str) -> str:
    if not pcm:
        raise ASRError("音频为空")

    def frame(chunk: bytes, status: int) -> str:
        return json.dumps({
            "common": {"app_id": appid},
            "business": {"language": "zh_cn", "domain": "iat", "accent": "mandarin", "dwa": "wpgs"},
            "data": {
                "status": status,
                "format": "audio/L16;rate=16000",
                "encoding": "raw",
                "audio": base64.b64encode(chunk).decode(),
            },
        })

    async with websockets.connect(_build_url(api_key, api_secret), ping_interval=30, ping_timeout=10) as ws:
        # 第一帧 status=0，中间帧 status=1，最后补一帧 status=2 结束标记
        await ws.send(frame(pcm[:FRAME_SIZE], 0))
        for i in range(FRAME_SIZE, len(pcm), FRAME_SIZE):
            await ws.send(frame(pcm[i:i + FRAME_SIZE], 1))
        await ws.send(frame(b"", 2))

        # wpgs 模式下识别文本逐帧修正递增：每个 status<=1 的帧都包含截至当前的
        # 完整修正结果，直接覆盖；status=2 结束帧通常只带标点，仅在无内容时兜底。
        result_text = ""
        async for msg in ws:
            resp = json.loads(msg)
            if resp.get("code") != 0:
                raise ASRError(resp.get("message") or f"讯飞返回错误 code={resp.get('code')}")
            data = resp.get("data") or {}
            parts = []
            for seg in (data.get("result") or {}).get("ws", []):
                for cw in seg.get("cw", []):
                    parts.append(cw.get("w", ""))
            if data.get("status") == 2:
                if parts and not result_text:
                    result_text = "".join(parts)
                break
            if parts:
                result_text = "".join(parts)
        return result_text


async def transcribe(pcm: bytes, appid: str, api_key: str, api_secret: str, timeout: float = 15) -> str:
    """转写 PCM 音频为文字。失败抛出 ASRError。"""
    try:
        return await asyncio.wait_for(_transcribe(pcm, appid, api_key, api_secret), timeout=timeout)
    except asyncio.TimeoutError:
        raise ASRError("识别超时")
    except ASRError:
        raise
    except Exception as e:
        raise ASRError(f"无法连接讯飞服务: {e}")
