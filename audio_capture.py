"""
Audio capture for macOS using sounddevice.

Captures audio from BlackHole virtual audio device or other input sources.
"""

import sounddevice as sd
import numpy as np
from typing import Callable, Optional


class AudioCapture:
    """
    Captures audio from macOS audio devices using sounddevice.

    For system audio capture, requires BlackHole virtual audio device.
    """

    def __init__(
        self,
        device_name: Optional[str] = None,
        sample_rate: int = 44100,
        channels: int = 2,
        blocksize: int = 2048,
        callback: Optional[Callable[[np.ndarray], None]] = None
    ):
        """
        Initialize audio capture.

        Args:
            device_name: Name of audio device (e.g., "BlackHole 2ch")
                        None = default input device
            sample_rate: Sample rate in Hz (44100 or 48000 typical)
            channels: Number of audio channels (1=mono, 2=stereo)
            blocksize: Number of frames per callback (power of 2)
            callback: Function to call with audio data
        """
        self.sample_rate = sample_rate
        self.channels = channels
        self.blocksize = blocksize
        self.callback = callback
        self.stream = None
        self.device_index = self._find_device(device_name)

    def _find_device(self, device_name: Optional[str]) -> Optional[int]:
        """
        Find device index by name.

        Args:
            device_name: Device name to search for

        Returns:
            Device index or None for default

        Raises:
            ValueError: If device not found
        """
        if device_name is None:
            return None

        devices = sd.query_devices()
        for idx, device in enumerate(devices):
            if device_name.lower() in device['name'].lower():
                if device['max_input_channels'] > 0:
                    return idx

        raise ValueError(f"Audio device '{device_name}' not found")

    @staticmethod
    def list_devices():
        """List all available audio devices."""
        devices = sd.query_devices()
        print("\nAvailable Audio Devices:")
        print("-" * 60)
        for idx, device in enumerate(devices):
            if device['max_input_channels'] > 0:
                print(f"[{idx}] {device['name']}")
                print(f"    Channels: {device['max_input_channels']}")
                print(f"    Sample Rate: {device['default_samplerate']}")
        print("-" * 60)

    def _audio_callback(self, indata: np.ndarray, frames: int,
                       time_info, status):
        """
        Internal callback for sounddevice stream.

        Args:
            indata: Audio data as numpy array, shape (frames, channels)
            frames: Number of frames
            time_info: Timing information
            status: Stream status
        """
        if status:
            print(f"Audio stream status: {status}")

        # Convert stereo to mono by averaging channels
        if self.channels > 1:
            audio_data = np.mean(indata, axis=1)
        else:
            audio_data = indata[:, 0]

        # Call user callback if provided
        if self.callback:
            self.callback(audio_data)

    def start(self):
        """Start audio capture stream."""
        try:
            self.stream = sd.InputStream(
                device=self.device_index,
                channels=self.channels,
                samplerate=self.sample_rate,
                blocksize=self.blocksize,
                callback=self._audio_callback
            )
            self.stream.start()
            print(f"Audio capture started (device: {self.device_index}, "
                  f"rate: {self.sample_rate}Hz, block: {self.blocksize})")
        except Exception as e:
            raise RuntimeError(f"Failed to start audio capture: {e}")

    def stop(self):
        """Stop audio capture stream."""
        if self.stream:
            self.stream.stop()
            self.stream.close()
            self.stream = None
            print("Audio capture stopped")

    def __enter__(self):
        """Context manager entry."""
        self.start()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit."""
        self.stop()


if __name__ == "__main__":
    # List available devices
    AudioCapture.list_devices()

    # Capture from BlackHole
    def on_audio(data):
        print(f"Received {len(data)} samples, "
              f"RMS: {np.sqrt(np.mean(data**2)):.4f}")

    with AudioCapture(
        device_name="BlackHole 2ch",
        sample_rate=44100,
        blocksize=2048,
        callback=on_audio
    ) as capture:
        input("Press Enter to stop...\n")
