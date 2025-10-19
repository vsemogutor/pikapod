import json
import random
import re
import time
import sys
import io
import uuid
import asyncio
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple, Union

import aiohttp
from loguru import logger

from .base_video_provider import BaseVideoProvider
from ...config import settings
from ...characters import CharacterManager
from ...audio_engine.tts_engine import TTSEngine
from ...audio_engine.voice_manager import VoiceManager
from ...audio_engine.providers.tts_utils import TTSUtils
from ..avatar_manager import AvatarManager
from ..avatar import Avatar


TEMP_FOLDER_ID = "cdd18b7a05a74c069f1c0086c5e2ef80"


# ─────────────────────────────────── provider ───────────────────────────────────
class HeyGenVideoProvider(BaseVideoProvider):
    """
    Wrapper around HeyGen REST API (2025). Generates talking-avatar videos.

    Main rules implemented here:
    • any single generated video must not exceed 5 min (Pro plan limit);
    • several speakers can be packed into one request (consecutive scenes);
    • credits are charged per 30-s block: keep clips ≥ 25 s wherever possible.
    """

    BASE_URL = "https://api.heygen.com"

    # ────────────────────────────── construction ───────────────────────────────
    def __init__(self, tts_engine: Optional[TTSEngine] = None) -> None:
        super().__init__("heygen")
        self.api_key = settings.HEYGEN_API_KEY

        self.tts_engine = tts_engine
        
        # Track uploaded assets for cleanup
        self._uploaded_assets: Set[str] = set()
        
        self.headers = {
            "X-Api-Key": self.api_key,
            "Content-Type": "application/json",
            "Accept": "application/json",
        }
        
        logger.info("HeyGenVideoProvider initialized.")

    # ────────────────────────────── HTTP helpers ────────────────────────────────
    async def _check_remaining_quota(self) -> float:
        """Check remaining HeyGen quota and return available credits."""
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(f"{self.BASE_URL}/v2/user/remaining_quota", headers=self.headers) as resp:
                    resp.raise_for_status()
                    payload = await resp.json()
                    
                    data = payload.get("data")
                    remaining_quota = data.get("remaining_quota", 0)
                    credits = remaining_quota / 60.0
                    logger.info("HeyGen remaining quota: {} ({} credits)", remaining_quota, credits)
                    return credits
        except Exception as e:
            logger.error("Failed to check HeyGen quota: {}", e)
            return 0.0

    def _delete_audio_asset(self, asset_id: str) -> None:
        async def delete_worker():
            try:
                async with aiohttp.ClientSession() as session:
                    async with session.delete(f"{self.BASE_URL}/v1/asset/{asset_id}", headers=self.headers) as resp:
                        resp.raise_for_status()
                        logger.debug("Deleted audio asset: {}", asset_id)
            except Exception as e:
                logger.warning("Failed to delete audio asset {}: {}", asset_id, e)
        
        # Fire and forget - don't await
        asyncio.create_task(delete_worker())

    def _cleanup_uploaded_assets(self) -> None:
        if not self._uploaded_assets:
            return
            
        asset_count = len(self._uploaded_assets)
        logger.info("Starting async cleanup of {} uploaded audio assets", asset_count)
        
        # Fire off delete requests asynchronously for all assets
        for asset_id in list(self._uploaded_assets):
            self._delete_audio_asset(asset_id)
        
        # Clear tracking immediately since we've initiated all deletions
        self._uploaded_assets.clear()
        logger.info("Initiated async deletion of {} audio assets", asset_count)

    async def _upload_audio_asset_async(self, audio_data: Union[Path, bytes], filename: str = "audio.mp3", folder_id: str = "") -> str:
        """Async version of audio asset upload."""
        url = f"https://upload.heygen.com/v1/asset"
        
        logger.debug("Uploading audio asset to HeyGen (async): url={}, filename={}, folder_id={}", url, filename, folder_id)
        
        if isinstance(audio_data, Path):
            with open(audio_data, "rb") as audio_file:
                audio_bytes = audio_file.read()
        else:
            audio_bytes = audio_data
            
        headers = {
            "X-Api-Key": self.api_key,
            "Content-Type": "audio/mpeg",
            "Accept": "application/json",
        }
            
        try:
            async with aiohttp.ClientSession() as session:
                async with session.post(
                    url, 
                    headers=headers,
                    data=audio_bytes, 
                    timeout=aiohttp.ClientTimeout(total=120)
                ) as resp:
                    resp.raise_for_status()
                    payload = await resp.json()
        except Exception as e:
            if "404" in str(e):
                logger.info("HeyGen audio upload failed with 404, getting folders")
                async with aiohttp.ClientSession() as session:
                    async with session.get(f"{self.BASE_URL}/v1/folders", headers=self.headers) as resp:
                        resp.raise_for_status()
                        folders_payload = await resp.json()
                        logger.info("HeyGen folders: {}", folders_payload)
            raise
            
        if payload.get("code") != 100:
            logger.error("HeyGen audio upload failed - response payload: {}", payload)
            raise RuntimeError(f"HeyGen audio upload failed with status {payload.get('code')}: {payload.get('message')}")

        data = payload.get("data", {}) 
        asset_id = data.get("id")
        if not asset_id:
            logger.error("HeyGen audio upload failed - no asset_id returned: {data}")
            raise RuntimeError(f"No asset_id returned from HeyGen upload: {data}")
            
        # Track the uploaded asset for later cleanup
        self._uploaded_assets.add(asset_id)
        logger.info("Audio asset uploaded successfully (async): {} (tracked for cleanup)", asset_id)
        return asset_id

    # ─────────────────────────────── utilities ─────────────────────────────────
    @staticmethod
    def _split_text_by_duration(text: str, max_minutes: float = 6.0) -> List[str]:
        """
        Split `text` into <= max_minutes chunks using 160 words-per-minute heuristic.
        """
        words = text.split()
        result, buf = [], []

        for w in words:
            # flush when buffer would exceed limit
            if (len(buf) + 1) / 160 > max_minutes and buf:
                result.append(" ".join(buf))
                buf = [w]
            else:
                buf.append(w)

        if buf:
            result.append(" ".join(buf))
        return result

    async def _stream_download(self, url: str, path: Path) -> None:
        """Download `url` into `path` streaming, to avoid loading whole file in RAM."""
        path.parent.mkdir(parents=True, exist_ok=True)
            
        videos_log_path = path.parent / "videos.txt"
        with open(videos_log_path, "a", encoding="utf-8") as f:
            f.write(f"{url},{path}\n")
            
        async with aiohttp.ClientSession() as session:
            timeout = aiohttp.ClientTimeout(connect=30, total=300)
            async with session.get(url, timeout=timeout) as r: 
                r.raise_for_status()
                with path.open("wb") as fp:
                    async for chunk in r.content.iter_chunked(8192):
                        if chunk:
                            fp.write(chunk)

    def _write_stub_file(self, path: Path, reason: str) -> None:
        """Save a short placeholder txt file instead of video when generation fails."""
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("w", encoding="utf-8") as fp:
            fp.write(f"HeyGen video placeholder: {reason}\n")

    # ─────────────────────────── avatar / voice helpers ────────────────────────
    async def _resolve_voice(self, text, character_info, avatar: Avatar) -> Dict:

        async def generate_voice_with_tts(text, voice_name):
            voice_audio = self.tts_engine.generate_voice(text, voice_name)

            # Generate audio in memory
            audio_buffer = io.BytesIO()
            voice_audio.export(audio_buffer, format="mp3")
            audio_bytes = audio_buffer.getvalue()
            audio_buffer.close()
            
            # Upload the generated audio to HeyGen using async method
            unique_filename = f"{voice_name}_{uuid.uuid4()}.mp3"
            asset_id = await self._upload_audio_asset_async(audio_bytes, unique_filename, TEMP_FOLDER_ID)
            
            voice = {
                "type": "audio",
                "audio_asset_id": asset_id,
            }
            return voice

        # cleanup the voice name (AI sometimes adds stuff in parentheticals or square brackets)
        voice_name = character_info.voice_name
        voice_name = re.sub(r"\s*\([^)]*\)", "", voice_name)
        voice_name = re.sub(r"\s*\[[^\]]*\]", "", voice_name)
        voice_name = voice_name.strip()
        
        vm = VoiceManager()
        voice_config = vm.get_voice_by_name(voice_name)
        
        # if tts is enabled, generate with tts instead of heygen voice
        if settings.USE_TTS_FOR_VIDEO:
            return await generate_voice_with_tts(text, voice_name)

        # Use HeyGen voice generation
        voice_id = None
        model_id = None
        if voice_config:
            voice_id = voice_config.get_provider_id(self.name)
            model_id = voice_config.model

        text = self._preprocess_text(text, model_id)

        if voice_id:
            voice = {
                "type": "text",
                "voice_id": voice_id,
                "input_text": text,
                "elevenlabs_settings": {
                    "model_id": model_id,      
                }
            }
            return voice
        else:
            # no heygen voice found, generate with tts
            return await generate_voice_with_tts(text, voice_name)          

    def _preprocess_text(self, text: str, model: str = None) -> str:
        if settings.USE_TTS_FOR_VIDEO:
            return text
        
        if self.is_emotions_supported(model):
            text = TTSUtils.emotions_unify_square_brackets(text)
        else:
            text = TTSUtils.emotions_replace_with_basic(text)
            
        return text

    def is_emotions_supported(self, model: str = None) -> bool:
        # Extract version from model name (e.g., "eleven_v3" -> "3", "eleven_v3.4" -> "3.4")
        version_match = re.search(r'eleven_v(\d+(?:\.\d+)?)', model)
        if not version_match:
            return False
            
        version = float(version_match.group(1))
        return version >= 3.0

    # ────────────────────────────── main routine ───────────────────────────────
    def generate_video_for_segment(
        self,
        segment_dialogues: List[Dict],
        speaker_avatar_map: Dict[str, str],
        output_path: Path,
        number: int,
    ) -> List[Path]:
        """
        Generate video(s) for a segment.
        
        Sync wrapper around the async implementation.
        """
        return asyncio.run(self._generate_video_for_segment_async(
            segment_dialogues, speaker_avatar_map, output_path, number
        ))
    
    async def _generate_video_for_segment_async(
        self,
        segment_dialogues: List[Dict],
        speaker_avatar_map: Dict[str, str],
        output_path: Path,
        number: int,
    ) -> List[Path]:
        """
        Generate video(s) for a segment (async implementation).

        * Consecutive replicas of the same speaker are merged.
        * Resulting monologues & dialogues are packed into requests so that each
          request is ≤ 5 min (HeyGen Pro subscription limit).
        * If a *specific* pack file already exists it is reused; missing packs
          are generated. This guarantees idempotency without falsely assuming
          that all batches are present.
        * Returns the first available video path (generated or pre‑existing) for
          backward compatibility.
        """

        # Check remaining quota before starting
        remaining_credits = await self._check_remaining_quota()
        if remaining_credits < 5.0:
            logger.warning("Insufficient HeyGen credits ({} < 5.0), skipping video generation", remaining_credits)
            return []

        logger.info("Generating HeyGen video → {}", output_path)

        try:
            # ── 1. Merge consecutive replicas of same speaker ────────────────────
            merged: List[Tuple[str, str]] = []  # (speaker, text)
            buf_speaker: Optional[str] = None
            buf_words: List[str] = []

            for dlg in segment_dialogues:
                spk = dlg.get("speaker")
                txt = dlg.get("text", "").strip()
                if not txt:
                    continue

                if spk == buf_speaker:
                    buf_words.extend(txt.split())
                else:
                    if buf_words:
                        merged.append((buf_speaker, " ".join(buf_words)))
                    buf_speaker = spk
                    buf_words = txt.split()

            if buf_words:
                merged.append((buf_speaker, " ".join(buf_words)))

            # ── 2. Split anything > 5 min into smaller pieces ────────────────────
            scenes: List[Dict[str, str]] = []
            for spk, txt in merged:
                for chunk in self._split_text_by_duration(txt):
                    scenes.append({"speaker": spk, "text": chunk})

            # ── 3. Helper to send one request (or skip if file exists) ───────────
            async def flush(scene_pack: List[Dict[str, str]], pack_idx: int) -> Optional[Path]:
                """Generate a single pack via /v2/video/generate or reuse cache."""
                if not scene_pack:
                    return None

                out_path = output_path.parent / f"{number:02d}_{output_path.stem}_{pack_idx:02d}.mp4"
                # Re‑use previously generated pack if it exists on disk.
                if out_path.exists():
                    logger.info("Pack {:02d} already exists – using cached file: {}", pack_idx, out_path)
                    return out_path

                video_inputs = []
                scenes_skipped = 0
                for sc in scene_pack:
                    spk = sc["speaker"]

                    # Normalize speaker names that may include parenthetical suffixes
                    normalized_spk = re.sub(r'\s*\([^)]*\)', '', (spk or "")).strip()

                    avatar_name = speaker_avatar_map.get(spk, None)
                    char_manager = CharacterManager()
                    character_info = char_manager.get_character_by_name(spk) or char_manager.get_character_by_name(normalized_spk)
                    if not avatar_name:
                        # Try lookup with normalized speaker name
                        avatar_name = speaker_avatar_map.get(normalized_spk, "")

                    avatar = self.avatar_manager.get_avatar_by_name(avatar_name, provider="heygen")

                    if not avatar:
                        logger.warning("No HeyGen avatar configured for speaker '{}'; scene skipped", spk)
                        scenes_skipped += 1
                        if (scenes_skipped > 2):
                            raise Exception("Skipping too many scenes, stopping generation")
                        continue

                    # Get a random provider ID from the avatar
                    avatar_provider_id = avatar.get_random_id()

                    voice = await self._resolve_voice(sc["text"], character_info, avatar)

                    video_inputs.append(
                        {
                            "character": {"type": "talking_photo", "talking_photo_id": avatar_provider_id},
                            "voice": voice,
                        }
                    )

                if not video_inputs:
                    return None

                payload = {
                    "title": f"Generated segment {number} pack {pack_idx}",
                    "video_inputs": video_inputs,
                    "dimension": {"width": 1280, "height": 720},
                }

                async with aiohttp.ClientSession() as session:
                    async with session.post(
                        f"{self.BASE_URL}/v2/video/generate",
                        headers=self.headers,
                        json=payload
                    ) as resp:
                        resp.raise_for_status()
                        creation = await resp.json()
                        
                video_id = creation.get("data", {}).get("video_id")
                if not video_id:
                    self._write_stub_file(out_path, f"HeyGen error: {creation}")
                    logger.error("HeyGen error: {}, video_id: {}, path: {}", creation, video_id, out_path)
                    return None
                logger.info("HeyGen task created: {}", video_id)

                # Poll status – exponential back‑off, max 60 attempts (≈ 10 min)
                status, video_url, duration = "pending", None, None
                sleep_sec = 5.0
                for _ in range(200):
                    time.sleep(sleep_sec)
                    sleep_sec = min(sleep_sec * 1.5, 30)

                    async with aiohttp.ClientSession() as session:
                        async with session.get(
                            f"{self.BASE_URL}/v1/video_status.get",
                            headers=self.headers,
                            params={"video_id": video_id}
                        ) as resp:
                            resp.raise_for_status()
                            status_response = await resp.json()
                            status_payload = status_response.get("data", {})

                    status = status_payload.get("status")
                    video_url = status_payload.get("video_url")
                    duration = status_payload.get("duration")
                    logger.debug("Polling {} → {}", video_id, status)
                    if status in {"completed", "failed"}:
                        break

                if status == "completed" and video_url:
                    await self._stream_download(video_url, out_path)
                    logger.info("Video saved: {}", out_path)
                    return out_path
                else:
                    logger.error(f"HeyGen video {video_id} generation failed or timeout (status={status}). Path: {out_path}")
                    self._write_stub_file(out_path, f"Generation failed or timeout (status={status}).")
                    return None

            # ── 4. Pack scenes up to 5 min each and generate as needed ───────────
            all_video_paths: List[Path] = []
            pack: List[Dict[str, str]] = []
            pack_words = 0
            pack_idx = 1

            for sc in scenes:
                words = len(sc["text"].split())
                # Flush if new scene would exceed 5 min
                if (pack_words + words) / 160 > 5.0 and pack:
                    path = await flush(pack, pack_idx)
                    if path:
                        all_video_paths.append(path)
                    pack_idx += 1
                    pack, pack_words = [], 0

                pack.append(sc)
                pack_words += words

            # Flush remaining scenes
            path = await flush(pack, pack_idx)
            if path:
                all_video_paths.append(path)

            return all_video_paths

        finally:
            # Clean up uploaded audio assets asynchronously
            self._cleanup_uploaded_assets()

    def clear_tracked_assets(self) -> None:
        self._uploaded_assets.clear()
        logger.debug("Cleared tracked audio assets")

