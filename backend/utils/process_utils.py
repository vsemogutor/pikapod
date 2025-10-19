import psutil
from loguru import logger

class ProcessUtils:
    @staticmethod
    def terminate_all_ffmpeg_processes() -> None:
        """Terminate all persistent FFmpeg processes (graceful → force)."""
        for proc in psutil.process_iter(['pid', 'name', 'cmdline']):
            try:
                name = (proc.info.get('name') or '').lower()
                if 'ffmpeg' not in name:
                    continue

                cmdline = proc.info.get('cmdline') or []
                if not any('persistent_ffmpeg_' in arg for arg in cmdline):
                    continue

                logger.debug(f"Attempting to terminate FFmpeg PID {proc.pid}")
                proc.terminate()
                try:
                    proc.wait(timeout=1)
                    logger.info(f"Gracefully terminated FFmpeg (PID {proc.pid})")
                except psutil.TimeoutExpired:
                    proc.kill()
                    logger.warning(f"Force-killed FFmpeg (PID {proc.pid})")
            except (psutil.NoSuchProcess, psutil.AccessDenied) as e:
                logger.warning(f"Cannot inspect/terminate PID {proc.pid}: {e}")
            except Exception as e:
                logger.error(f"Unexpected error with PID {proc.pid}: {e}")
