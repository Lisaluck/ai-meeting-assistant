import os
import time
import threading
import subprocess
import platform
from datetime import datetime
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, NoSuchElementException
import logging

logger = logging.getLogger(__name__)

RECORDINGS_DIR = os.getenv("RECORDINGS_DIR", "recordings")
os.makedirs(RECORDINGS_DIR, exist_ok=True)


def get_platform(meeting_link: str) -> str:
    if "meet.google.com" in meeting_link:
        return "google_meet"
    elif "zoom.us" in meeting_link:
        return "zoom"
    elif "teams.microsoft.com" in meeting_link:
        return "teams"
    else:
        return "unknown"


def create_driver(headless: bool = True) -> webdriver.Chrome:
    """Create a Chrome WebDriver with meeting-optimized settings."""
    options = Options()

    if headless:
        options.add_argument("--headless=new")

    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument("--disable-gpu")
    options.add_argument("--window-size=1280,720")
    options.add_argument("--use-fake-ui-for-media-stream")   # Auto-allow mic/cam
    options.add_argument("--use-fake-device-for-media-stream")
    options.add_argument("--disable-features=VizDisplayCompositor")

    # Permissions: mute mic and camera
    prefs = {
        "profile.default_content_setting_values.media_stream_mic": 1,
        "profile.default_content_setting_values.media_stream_camera": 2,  # Block camera
        "profile.default_content_setting_values.notifications": 2,
    }
    options.add_experimental_option("prefs", prefs)
    options.add_experimental_option("excludeSwitches", ["enable-automation"])

    driver = webdriver.Chrome(options=options)
    return driver


class MeetingBot:
    def __init__(self, meeting_id: str, meeting_link: str, bot_name: str = "Meeting Assistant"):
        self.meeting_id = meeting_id
        self.meeting_link = meeting_link
        self.bot_name = bot_name
        self.platform = get_platform(meeting_link)
        self.driver = None
        self.recording_process = None
        self.recording_path = None
        self.is_active = False

    def join(self) -> dict:
        """Join the meeting."""
        try:
            logger.info(f"[{self.meeting_id}] Joining {self.platform} meeting...")
            self.driver = create_driver(headless=True)

            if self.platform == "google_meet":
                return self._join_google_meet()
            elif self.platform == "zoom":
                return self._join_zoom()
            else:
                # Generic: just open the link
                self.driver.get(self.meeting_link)
                self.is_active = True
                return {"success": True, "message": "Opened meeting link (generic)"}

        except Exception as e:
            logger.error(f"[{self.meeting_id}] Failed to join: {e}")
            return {"success": False, "error": str(e)}

    def _join_google_meet(self) -> dict:
        """Join a Google Meet session."""
        self.driver.get(self.meeting_link)
        wait = WebDriverWait(self.driver, 20)

        try:
            # Dismiss initial popups if any
            time.sleep(3)

            # Try clicking "Continue without signing in" or name field
            try:
                name_input = wait.until(
                    EC.presence_of_element_located((By.CSS_SELECTOR, 'input[placeholder*="name" i], input[aria-label*="name" i]'))
                )
                name_input.clear()
                name_input.send_keys(self.bot_name)
                logger.info(f"[{self.meeting_id}] Set bot name: {self.bot_name}")
            except TimeoutException:
                logger.info(f"[{self.meeting_id}] No name input found, continuing...")

            # Mute mic button
            try:
                mic_btn = self.driver.find_element(By.CSS_SELECTOR, '[data-is-muted="false"][aria-label*="microphone" i]')
                mic_btn.click()
                logger.info(f"[{self.meeting_id}] Microphone muted")
            except NoSuchElementException:
                pass

            # Disable camera
            try:
                cam_btn = self.driver.find_element(By.CSS_SELECTOR, '[data-is-muted="false"][aria-label*="camera" i]')
                cam_btn.click()
                logger.info(f"[{self.meeting_id}] Camera disabled")
            except NoSuchElementException:
                pass

            # Click "Ask to join" or "Join now"
            try:
                join_btn = wait.until(EC.element_to_be_clickable(
                    (By.XPATH, '//button[contains(., "Ask to join") or contains(., "Join now") or contains(., "Join")]')
                ))
                join_btn.click()
                logger.info(f"[{self.meeting_id}] Clicked Join button")
            except TimeoutException:
                logger.warning(f"[{self.meeting_id}] Join button not found")

            self.is_active = True
            return {"success": True, "message": "Bot joined Google Meet successfully"}

        except Exception as e:
            return {"success": False, "error": f"Google Meet join failed: {str(e)}"}

    def _join_zoom(self) -> dict:
        """Join a Zoom meeting via web client."""
        # Convert zoom link to web client
        web_link = self.meeting_link.replace("zoom.us/j/", "zoom.us/wc/join/")
        self.driver.get(web_link)
        wait = WebDriverWait(self.driver, 20)

        try:
            time.sleep(3)

            # Enter name
            try:
                name_input = wait.until(
                    EC.presence_of_element_located((By.CSS_SELECTOR, '#inputname, input[placeholder*="name" i]'))
                )
                name_input.clear()
                name_input.send_keys(self.bot_name)
            except TimeoutException:
                pass

            # Click Join
            try:
                join_btn = wait.until(EC.element_to_be_clickable(
                    (By.CSS_SELECTOR, '#joinBtn, button.join-btn, button[type="submit"]')
                ))
                join_btn.click()
            except TimeoutException:
                pass

            self.is_active = True
            return {"success": True, "message": "Bot joined Zoom meeting successfully"}

        except Exception as e:
            return {"success": False, "error": f"Zoom join failed: {str(e)}"}

    def start_recording(self) -> str:
        """Record system audio using ffmpeg."""
        self.recording_path = os.path.join(
            RECORDINGS_DIR, f"meeting_{self.meeting_id}_{int(time.time())}.wav"
        )

        try:
            system = platform.system()
            if system == "Linux":
                # Use PulseAudio virtual sink on Linux
                cmd = [
                    "ffmpeg", "-y",
                    "-f", "pulse",
                    "-i", "default",
                    "-acodec", "pcm_s16le",
                    "-ar", "16000",
                    "-ac", "1",
                    self.recording_path
                ]
            elif system == "Darwin":  # macOS
                cmd = [
                    "ffmpeg", "-y",
                    "-f", "avfoundation",
                    "-i", ":0",
                    "-acodec", "pcm_s16le",
                    "-ar", "16000",
                    "-ac", "1",
                    self.recording_path
                ]
            else:  # Windows
                cmd = [
                    "ffmpeg", "-y",
                    "-f", "dshow",
                    "-i", "audio=virtual-audio-capturer",
                    "-acodec", "pcm_s16le",
                    "-ar", "16000",
                    "-ac", "1",
                    self.recording_path
                ]

            self.recording_process = subprocess.Popen(
                cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
            )
            logger.info(f"[{self.meeting_id}] Recording started: {self.recording_path}")
            return self.recording_path

        except Exception as e:
            logger.error(f"[{self.meeting_id}] Recording failed: {e}")
            return None

    def stop_recording(self):
        """Stop ffmpeg recording."""
        if self.recording_process:
            self.recording_process.terminate()
            self.recording_process.wait()
            logger.info(f"[{self.meeting_id}] Recording stopped.")

    def leave(self):
        """Leave the meeting and clean up."""
        self.is_active = False
        self.stop_recording()

        if self.driver:
            try:
                # Try clicking leave button
                leave_btn = self.driver.find_element(
                    By.XPATH, '//button[contains(., "Leave") or contains(@aria-label, "Leave")]'
                )
                leave_btn.click()
                time.sleep(1)
            except Exception:
                pass
            finally:
                self.driver.quit()
                logger.info(f"[{self.meeting_id}] Bot left meeting and browser closed.")

    def get_status(self) -> dict:
        return {
            "meeting_id": self.meeting_id,
            "is_active": self.is_active,
            "platform": self.platform,
            "recording_path": self.recording_path
        }


# Global registry of active bots
active_bots: dict[str, MeetingBot] = {}
