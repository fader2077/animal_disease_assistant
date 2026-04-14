"""
多語系語音辨識服務 (Speech-to-Text)
使用 faster-whisper 進行高效多語系語音轉錄與翻譯。
支援印尼語、越南語、菲律賓語、中文、英文等語言。
"""

import os
import tempfile
from typing import Optional

_whisper_model = None


def _get_model(model_size: str = "large-v3"):
    """延遲載入 Whisper 模型（Singleton）"""
    global _whisper_model
    if _whisper_model is None:
        from faster_whisper import WhisperModel

        device = "cuda"
        compute_type = "float16"
        try:
            import torch
            if not torch.cuda.is_available():
                device = "cpu"
                compute_type = "int8"
        except ImportError:
            device = "cpu"
            compute_type = "int8"

        print(f"🎤 載入 Whisper 模型 ({model_size}) on {device}...")
        _whisper_model = WhisperModel(
            model_size,
            device=device,
            compute_type=compute_type,
        )
        print("✅ Whisper 模型載入完成")
    return _whisper_model


def transcribe(
    audio_path: str,
    source_lang: Optional[str] = None,
    model_size: str = "large-v3",
) -> dict:
    """
    轉錄音訊為文字。

    Args:
        audio_path: 音訊檔案路徑（wav/mp3/m4a/webm）
        source_lang: 指定來源語言代碼（如 "id", "vi", "zh"），None 為自動偵測
        model_size: Whisper 模型大小

    Returns:
        {"text": str, "language": str, "segments": list[dict]}
    """
    model = _get_model(model_size)

    kwargs = {"beam_size": 5, "vad_filter": True}
    if source_lang:
        kwargs["language"] = source_lang

    segments_iter, info = model.transcribe(audio_path, **kwargs)
    segments = []
    full_text_parts = []
    for seg in segments_iter:
        segments.append({
            "start": round(seg.start, 2),
            "end": round(seg.end, 2),
            "text": seg.text.strip(),
        })
        full_text_parts.append(seg.text.strip())

    return {
        "text": " ".join(full_text_parts),
        "language": info.language,
        "language_probability": round(info.language_probability, 3),
        "duration": round(info.duration, 2),
        "segments": segments,
    }


def translate_to_zh(
    audio_path: str,
    model_size: str = "large-v3",
) -> dict:
    """
    辨識任意語言音訊並翻譯為英文（Whisper 原生 task=translate）。
    之後再由 LLM 翻譯為中文以取得更好的品質。

    Returns:
        {"original_text": str, "translated_text": str, "language": str}
    """
    model = _get_model(model_size)

    # 先辨識原文
    original = transcribe(audio_path, model_size=model_size)

    # Whisper translate task（翻成英文）
    segments_iter, info = model.transcribe(
        audio_path, task="translate", beam_size=5, vad_filter=True
    )
    en_parts = [seg.text.strip() for seg in segments_iter]

    return {
        "original_text": original["text"],
        "translated_text": " ".join(en_parts),
        "language": original["language"],
        "language_probability": original["language_probability"],
    }


def save_upload_to_temp(content: bytes, suffix: str = ".wav") -> str:
    """將上傳的音訊位元組寫入暫存檔，回傳路徑。"""
    fd, path = tempfile.mkstemp(suffix=suffix)
    try:
        os.write(fd, content)
    finally:
        os.close(fd)
    return path
