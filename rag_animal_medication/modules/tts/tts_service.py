"""
多語系語音合成服務 (Text-to-Speech)
支援兩種引擎：
  1. Edge-TTS（預設）：免費雲端 TTS，零 GPU 成本，多語言支援
  2. Coqui XTTS-v2（進階）：本地語音克隆，需 GPU + 農場主語音樣本
"""

import os
import uuid
import asyncio
from typing import Optional

# ============================================================================
# Edge-TTS 語言 → 語音對應表
# ============================================================================
EDGE_VOICE_MAP = {
    "id": "id-ID-ArdiNeural",          # 印尼語（男聲）
    "id-f": "id-ID-GadisNeural",       # 印尼語（女聲）
    "vi": "vi-VN-NamMinhNeural",       # 越南語（男聲）
    "vi-f": "vi-VN-HoaiMyNeural",      # 越南語（女聲）
    "tl": "fil-PH-AngeloNeural",       # 菲律賓語（男聲）
    "tl-f": "fil-PH-BlessicaNeural",   # 菲律賓語（女聲）
    "zh": "zh-TW-YunJheNeural",        # 中文-台灣（男聲）
    "zh-f": "zh-TW-HsiaoChenNeural",   # 中文-台灣（女聲）
    "en": "en-US-GuyNeural",           # 英語（男聲）
    "en-f": "en-US-JennyNeural",       # 英語（女聲）
    "th": "th-TH-NiwatNeural",         # 泰語（男聲）
    "my": "ms-MY-OsmanNeural",         # 馬來語（男聲）
}

# XTTS-v2 支援的語言代碼
XTTS_LANG_MAP = {
    "id": "id",
    "vi": "vi",
    "zh": "zh-cn",
    "en": "en",
    "tl": "en",   # 菲律賓語 fallback 到英語
}

_xtts_model = None


# ============================================================================
# Edge-TTS（預設引擎）
# ============================================================================

async def synthesize_edge(
    text: str,
    lang: str = "zh",
    output_path: Optional[str] = None,
    rate: str = "+0%",
    volume: str = "+0%",
) -> str:
    """
    使用 Edge-TTS 合成語音。

    Args:
        text: 要合成的文字
        lang: 語言代碼（id/vi/tl/zh/en/th/my）
        output_path: 輸出檔案路徑，None 時自動產生
        rate: 語速調整，如 "+10%", "-20%"
        volume: 音量調整

    Returns:
        輸出音訊的檔案路徑（mp3）
    """
    import edge_tts

    voice = EDGE_VOICE_MAP.get(lang, EDGE_VOICE_MAP["zh"])

    if output_path is None:
        os.makedirs("generated_media", exist_ok=True)
        output_path = os.path.join("generated_media", f"tts_{uuid.uuid4().hex[:12]}.mp3")

    communicate = edge_tts.Communicate(text, voice, rate=rate, volume=volume)
    await communicate.save(output_path)
    return output_path


def synthesize_edge_sync(
    text: str,
    lang: str = "zh",
    output_path: Optional[str] = None,
) -> str:
    """Edge-TTS 的同步包裝函式。"""
    loop = asyncio.new_event_loop()
    try:
        return loop.run_until_complete(
            synthesize_edge(text, lang, output_path)
        )
    finally:
        loop.close()


# ============================================================================
# Coqui XTTS-v2（進階語音克隆引擎）
# ============================================================================

def _get_xtts_model():
    """延遲載入 XTTS-v2 模型（Singleton）。"""
    global _xtts_model
    if _xtts_model is None:
        import torch
        from TTS.api import TTS

        device = "cuda" if torch.cuda.is_available() else "cpu"
        print(f"🎙️ 載入 XTTS-v2 模型 on {device}...")
        _xtts_model = TTS("tts_models/multilingual/multi-dataset/xtts_v2").to(device)
        print("✅ XTTS-v2 模型載入完成")
    return _xtts_model


def clone_and_speak(
    text: str,
    lang: str = "zh",
    reference_audio: str = "voice_samples/default.wav",
    output_path: Optional[str] = None,
) -> str:
    """
    使用 XTTS-v2 進行語音克隆合成。

    Args:
        text: 要合成的文字
        lang: 目標語言代碼
        reference_audio: 農場主語音樣本路徑（5-10 秒 WAV）
        output_path: 輸出檔案路徑

    Returns:
        輸出音訊的檔案路徑（wav）
    """
    if not os.path.exists(reference_audio):
        raise FileNotFoundError(f"語音樣本不存在: {reference_audio}")

    model = _get_xtts_model()
    xtts_lang = XTTS_LANG_MAP.get(lang, "en")

    if output_path is None:
        os.makedirs("generated_media", exist_ok=True)
        output_path = os.path.join("generated_media", f"clone_{uuid.uuid4().hex[:12]}.wav")

    model.tts_to_file(
        text=text,
        speaker_wav=reference_audio,
        language=xtts_lang,
        file_path=output_path,
    )
    return output_path


# ============================================================================
# 統一介面
# ============================================================================

async def synthesize(
    text: str,
    lang: str = "zh",
    engine: str = "edge-tts",
    reference_audio: Optional[str] = None,
    output_path: Optional[str] = None,
) -> str:
    """
    統一的 TTS 介面。

    Args:
        text: 要合成的文字
        lang: 目標語言代碼
        engine: "edge-tts" 或 "xtts-v2"
        reference_audio: 語音克隆用的參考音訊（僅 xtts-v2）
        output_path: 輸出檔案路徑

    Returns:
        輸出音訊的檔案路徑
    """
    if engine == "xtts-v2":
        if reference_audio is None:
            raise ValueError("XTTS-v2 語音克隆需要提供 reference_audio")
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(
            None, clone_and_speak, text, lang, reference_audio, output_path
        )
    else:
        return await synthesize_edge(text, lang, output_path)


def get_available_voices() -> dict:
    """回傳所有可用的 Edge-TTS 語音列表。"""
    return {
        code: voice
        for code, voice in EDGE_VOICE_MAP.items()
    }


def get_supported_languages() -> dict:
    """回傳支援的語言清單。"""
    return {
        "id": {"name": "印尼語 (Bahasa Indonesia)", "edge": True, "xtts": True},
        "vi": {"name": "越南語 (Tiếng Việt)", "edge": True, "xtts": True},
        "tl": {"name": "菲律賓語 (Filipino)", "edge": True, "xtts": False},
        "zh": {"name": "中文 (繁體)", "edge": True, "xtts": True},
        "en": {"name": "English", "edge": True, "xtts": True},
        "th": {"name": "泰語 (ภาษาไทย)", "edge": True, "xtts": False},
        "my": {"name": "馬來語 (Bahasa Melayu)", "edge": True, "xtts": False},
    }
