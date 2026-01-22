# WLED Audio Server - Python 3 macOS Implementation Guide

## Table of Contents

- [Overview](#overview)
- [macOS-Specific Considerations](#macos-specific-considerations)
- [Architecture Overview](#architecture-overview)
- [Required Libraries](#required-libraries)
- [Audio Capture Implementation](#audio-capture-implementation)
- [Audio Processing Pipeline](#audio-processing-pipeline)
- [FFT Analysis](#fft-analysis)
- [Network Communication](#network-communication)
- [Threading Model](#threading-model)
- [Configuration Management](#configuration-management)
- [GUI Implementation (Optional)](#gui-implementation-optional)
- [Complete Implementation Examples](#complete-implementation-examples)
- [Installation and Setup](#installation-and-setup)
- [Troubleshooting](#troubleshooting)

---

## Overview

This document provides a complete guide for implementing the SR-WLED Audio Server in **Python 3** for **macOS**. The Python implementation mirrors the functionality of the Windows .NET version while leveraging macOS-specific audio APIs and Python's ecosystem.

### Target Python Version

- **Python 3.9+** (for compatibility with modern libraries and async features)

### Key Features

- Real-time audio capture from system audio
- FFT-based frequency analysis
- 16-band frequency bucketing
- UDP packet transmission to WLED devices
- Auto-gain control
- Beat detection
- Multi-threading for concurrent audio processing and network transmission

---

## macOS-Specific Considerations

### Audio Capture on macOS

Unlike Windows (which uses WASAPI loopback), macOS requires different approaches:

#### Option 1: BlackHole (Recommended)

**What it is**: A modern open-source virtual audio driver for macOS

**Installation**:

```bash
brew install blackhole-2ch
# or for 16-channel version
brew install blackhole-16ch
```

**Setup**:

1. Install BlackHole
2. Open "Audio MIDI Setup" (in /Applications/Utilities/)
3. Create a "Multi-Output Device":
   - Include your speakers/headphones
   - Include BlackHole
4. Set Multi-Output Device as system default
5. Python app captures from BlackHole device

**Pros**:

- Free and open source
- Actively maintained
- Low latency
- No system audio patching required

**Cons**:

- Requires user setup (creating Multi-Output Device)
- One-time installation needed

#### Option 2: PyAudio with Soundflower (Legacy)

**What it is**: Older virtual audio routing solution

**Note**: Soundflower is deprecated and not recommended for modern macOS (10.15+).

#### Option 3: Screen Recording Permission (Hackish)

**What it is**: Using screen recording permissions to capture system audio

**Note**: Requires elevated permissions and is not recommended for production use.

### Recommended Approach

**Use BlackHole** with PyAudio or python-sounddevice for audio capture.

### macOS Security Considerations

**Permissions Required**:

- **Microphone Access**: Required for audio device access (even for loopback)
- **Network Access**: Required for UDP transmission

**Prompt Handling**:

- First run will prompt for microphone access
- User must approve in System Preferences → Security & Privacy → Privacy → Microphone

---

## Architecture Overview

### System Design

```
┌──────────────────────────────────────────────────────┐
│                  MAIN THREAD                         │
│         (Event Loop, Configuration)                  │
└──────────────────────────────────────────────────────┘
                          │
        ┌─────────────────┼─────────────────┐
        │                 │                 │
   [Audio Thread]   [Network Thread]   [GUI Thread]
        │                 │               (optional)
        └─────────────────┴─────────────────┘
                          │
                   Shared Queue
                (Thread-Safe FIFO)
```

### Core Components

| Component          | Module               | Purpose                                       |
| ------------------ | -------------------- | --------------------------------------------- |
| **AudioCapture**   | `audio_capture.py`   | macOS audio device interface                  |
| **AudioProcessor** | `audio_processor.py` | Processing pipeline (chain of responsibility) |
| **FFTAnalyzer**    | `fft_analyzer.py`    | Frequency analysis and bucketing              |
| **NetworkManager** | `network_manager.py` | UDP packet transmission                       |
| **Config**         | `config.py`          | Settings management                           |
| **Main**           | `main.py`            | Application entry point                       |

---

## Required Libraries

### Core Dependencies

```python
# requirements.txt
numpy>=1.21.0          # Numerical operations, FFT
scipy>=1.7.0           # Signal processing, window functions
sounddevice>=0.4.5     # Audio device interface (recommended)
# OR
# pyaudio>=0.2.11      # Alternative audio interface

# Optional (for GUI)
tkinter                # Standard library, no install needed
# OR
# PyQt5>=5.15.0        # Alternative GUI framework
```

### Installation

```bash
# Create virtual environment
python3 -m venv venv
source venv/bin/activate

# Install dependencies
pip install numpy scipy sounddevice

# Install BlackHole (system-level)
brew install blackhole-2ch
```

### Library Comparison

| Library              | Pros                          | Cons                      | Recommendation  |
| -------------------- | ----------------------------- | ------------------------- | --------------- |
| **sounddevice**      | Modern, simple API, good docs | Requires PortAudio        | ✓ Recommended   |
| **PyAudio**          | Mature, widely used           | Complex API, build issues | Alternative     |
| **python-soundcard** | Cross-platform                | Less mature               | Not recommended |

---

## Audio Capture Implementation

### Using sounddevice (Recommended)

```python
# audio_capture.py
import sounddevice as sd
import numpy as np
from queue import Queue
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
        """Find device index by name."""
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
        self.start()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.stop()


# Example usage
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
```

### Alternative: Using PyAudio

```python
# audio_capture_pyaudio.py
import pyaudio
import numpy as np
from typing import Callable, Optional

class AudioCapturePyAudio:
    """Audio capture using PyAudio (alternative to sounddevice)."""

    def __init__(
        self,
        device_name: Optional[str] = None,
        sample_rate: int = 44100,
        channels: int = 2,
        chunk_size: int = 2048,
        callback: Optional[Callable[[np.ndarray], None]] = None
    ):
        self.sample_rate = sample_rate
        self.channels = channels
        self.chunk_size = chunk_size
        self.callback = callback
        self.pyaudio = pyaudio.PyAudio()
        self.stream = None
        self.device_index = self._find_device(device_name)

    def _find_device(self, device_name: Optional[str]) -> Optional[int]:
        """Find device index by name."""
        if device_name is None:
            return None

        for i in range(self.pyaudio.get_device_count()):
            info = self.pyaudio.get_device_info_by_index(i)
            if device_name.lower() in info['name'].lower():
                if info['maxInputChannels'] > 0:
                    return i

        raise ValueError(f"Audio device '{device_name}' not found")

    def _audio_callback(self, in_data, frame_count, time_info, status):
        """Internal callback for PyAudio stream."""
        # Convert bytes to numpy array
        audio_data = np.frombuffer(in_data, dtype=np.float32)

        # Reshape to (frames, channels)
        audio_data = audio_data.reshape(-1, self.channels)

        # Convert to mono
        audio_data = np.mean(audio_data, axis=1)

        if self.callback:
            self.callback(audio_data)

        return (None, pyaudio.paContinue)

    def start(self):
        """Start audio capture."""
        self.stream = self.pyaudio.open(
            format=pyaudio.paFloat32,
            channels=self.channels,
            rate=self.sample_rate,
            input=True,
            input_device_index=self.device_index,
            frames_per_buffer=self.chunk_size,
            stream_callback=self._audio_callback
        )
        self.stream.start_stream()

    def stop(self):
        """Stop audio capture."""
        if self.stream:
            self.stream.stop_stream()
            self.stream.close()
        self.pyaudio.terminate()
```

---

## Audio Processing Pipeline

### Processor Base Class

```python
# audio_processor.py
from abc import ABC, abstractmethod
import numpy as np
from typing import Optional, Dict, Any

class AudioData:
    """Container for audio data passed through processing chain."""

    def __init__(self, samples: np.ndarray, sample_rate: int):
        self.samples = samples  # Raw audio samples
        self.sample_rate = sample_rate

        # Computed by processors
        self.fft_magnitudes: Optional[np.ndarray] = None
        self.fft_frequencies: Optional[np.ndarray] = None
        self.buckets: Optional[np.ndarray] = None
        self.zero_crossings: int = 0
        self.max_amplitude: float = 0.0
        self.is_silent: bool = False
        self.is_beat: bool = False
        self.peak_frequency: float = 0.0
        self.peak_magnitude: float = 0.0


class AudioProcessor(ABC):
    """Base class for audio processors in the chain."""

    def __init__(self):
        self.next_processor: Optional[AudioProcessor] = None

    def set_next(self, processor: 'AudioProcessor') -> 'AudioProcessor':
        """Set the next processor in the chain."""
        self.next_processor = processor
        return processor

    def process(self, data: AudioData) -> Optional[AudioData]:
        """
        Process audio data and pass to next processor.

        Returns None to stop processing chain.
        """
        result = self._process(data)

        if result is None:
            return None

        if self.next_processor:
            return self.next_processor.process(result)

        return result

    @abstractmethod
    def _process(self, data: AudioData) -> Optional[AudioData]:
        """Override this method to implement processing logic."""
        pass


class ProcessorChain:
    """Manages the chain of audio processors."""

    def __init__(self):
        self.first_processor: Optional[AudioProcessor] = None

    def add_processor(self, processor: AudioProcessor):
        """Add a processor to the end of the chain."""
        if self.first_processor is None:
            self.first_processor = processor
        else:
            current = self.first_processor
            while current.next_processor is not None:
                current = current.next_processor
            current.set_next(processor)

    def process(self, data: AudioData) -> Optional[AudioData]:
        """Process data through the entire chain."""
        if self.first_processor:
            return self.first_processor.process(data)
        return data
```

### Silence Detection Processor

```python
# processors/silence_detector.py
import numpy as np
from audio_processor import AudioProcessor, AudioData

class SilenceDetector(AudioProcessor):
    """
    Detects silent audio and stops processing chain.

    Similar to CheckSampleSilence.cs in Windows version.
    """

    def __init__(self, threshold: float = 0.001):
        """
        Args:
            threshold: Amplitude threshold for silence detection
                      (0.001 = -60dB, typical noise floor)
        """
        super().__init__()
        self.threshold = threshold

    def _process(self, data: AudioData) -> Optional[AudioData]:
        """Check if audio is silent."""
        max_amplitude = np.max(np.abs(data.samples))
        data.max_amplitude = max_amplitude

        if max_amplitude < self.threshold:
            data.is_silent = True
            return None  # Stop processing chain

        return data
```

### Sample Statistics Processor

```python
# processors/statistics.py
import numpy as np
from audio_processor import AudioProcessor, AudioData

class StatisticsProcessor(AudioProcessor):
    """
    Calculate audio statistics (zero crossings, amplitude).

    Similar to CalculateSampleStatistics.cs in Windows version.
    """

    def _process(self, data: AudioData) -> Optional[AudioData]:
        """Calculate statistics."""
        samples = data.samples

        # Zero crossings
        zero_crossings = np.sum(
            np.diff(np.sign(samples)) != 0
        )
        data.zero_crossings = zero_crossings

        # Maximum amplitude
        data.max_amplitude = np.max(np.abs(samples))

        return data
```

---

## FFT Analysis

### FFT Transform Processor

```python
# processors/fft_transform.py
import numpy as np
from scipy import signal
from audio_processor import AudioProcessor, AudioData

class FFTTransform(AudioProcessor):
    """
    Performs Fast Fourier Transform on audio samples.

    Similar to FFTransform.cs in Windows version.
    """

    def __init__(
        self,
        window_type: str = 'flattop',
        zero_pad: bool = True
    ):
        """
        Args:
            window_type: Window function ('flattop', 'hann', 'hamming', 'blackman')
            zero_pad: Pad to next power of 2 for optimal FFT performance
        """
        super().__init__()
        self.window_type = window_type
        self.zero_pad = zero_pad

    def _next_power_of_2(self, n: int) -> int:
        """Find next power of 2 greater than or equal to n."""
        return 2 ** int(np.ceil(np.log2(n)))

    def _process(self, data: AudioData) -> Optional[AudioData]:
        """Perform FFT."""
        samples = data.samples

        # Apply window function
        if self.window_type == 'flattop':
            window = signal.flattop(len(samples))
        elif self.window_type == 'hann':
            window = signal.hann(len(samples))
        elif self.window_type == 'hamming':
            window = signal.hamming(len(samples))
        elif self.window_type == 'blackman':
            window = signal.blackman(len(samples))
        else:
            window = np.ones(len(samples))

        windowed = samples * window

        # Zero padding (optional)
        if self.zero_pad:
            padded_size = self._next_power_of_2(len(windowed))
            padded = np.zeros(padded_size)
            padded[:len(windowed)] = windowed
        else:
            padded = windowed

        # Perform FFT
        fft_result = np.fft.rfft(padded)

        # Calculate magnitudes
        magnitudes = np.abs(fft_result)

        # Apply noise floor
        magnitudes[magnitudes < 1e-9] = 0

        # Calculate frequencies
        frequencies = np.fft.rfftfreq(len(padded), 1.0 / data.sample_rate)

        data.fft_magnitudes = magnitudes
        data.fft_frequencies = frequencies

        # Find peak
        peak_idx = np.argmax(magnitudes)
        data.peak_magnitude = magnitudes[peak_idx]
        data.peak_frequency = frequencies[peak_idx]

        return data
```

### Frequency Bucketizer

```python
# processors/bucketizer.py
import numpy as np
from audio_processor import AudioProcessor, AudioData
from typing import Literal

class Bucketizer(AudioProcessor):
    """
    Divides FFT spectrum into frequency buckets.

    Similar to Bucketizer.cs in Windows version.
    """

    def __init__(
        self,
        num_buckets: int = 16,
        min_freq: float = 40.0,
        max_freq: float = 10000.0,
        distribution: Literal['linear', 'logarithmic'] = 'logarithmic',
        scaling: Literal['linear', 'sqrt', 'log'] = 'sqrt'
    ):
        """
        Args:
            num_buckets: Number of frequency buckets (default: 16 for WLED)
            min_freq: Minimum frequency in Hz
            max_freq: Maximum frequency in Hz
            distribution: 'linear' or 'logarithmic' bucket spacing
            scaling: Value scaling mode ('linear', 'sqrt', 'log')
        """
        super().__init__()
        self.num_buckets = num_buckets
        self.min_freq = min_freq
        self.max_freq = max_freq
        self.distribution = distribution
        self.scaling = scaling

        # Pre-compute bucket boundaries
        self.bucket_edges = self._compute_bucket_edges()

    def _compute_bucket_edges(self) -> np.ndarray:
        """Compute frequency boundaries for each bucket."""
        if self.distribution == 'linear':
            return np.linspace(
                self.min_freq,
                self.max_freq,
                self.num_buckets + 1
            )
        else:  # logarithmic
            log_min = np.log10(self.min_freq)
            log_max = np.log10(self.max_freq)
            log_edges = np.linspace(log_min, log_max, self.num_buckets + 1)
            return 10 ** log_edges

    def _scale_value(self, value: float) -> float:
        """Apply scaling to bucket value."""
        if self.scaling == 'linear':
            return value * 0.001769
        elif self.scaling == 'sqrt':
            return np.sqrt(value) * 0.04193
        else:  # log
            return np.log10(value * 1000000 + 1) / 7.4804

    def _process(self, data: AudioData) -> Optional[AudioData]:
        """Divide FFT into buckets."""
        magnitudes = data.fft_magnitudes
        frequencies = data.fft_frequencies

        buckets = np.zeros(self.num_buckets)

        # Assign magnitudes to buckets
        for i in range(self.num_buckets):
            freq_min = self.bucket_edges[i]
            freq_max = self.bucket_edges[i + 1]

            # Find indices in this frequency range
            mask = (frequencies >= freq_min) & (frequencies < freq_max)

            if np.any(mask):
                # Use maximum magnitude in range
                buckets[i] = np.max(magnitudes[mask])
            else:
                # Interpolate from neighbors if empty
                if i > 0 and i < self.num_buckets - 1:
                    buckets[i] = (buckets[i-1] + buckets[i+1]) / 2.0

        # Apply scaling
        buckets = np.array([self._scale_value(v) for v in buckets])

        data.buckets = buckets
        return data
```

### Auto Gain Control

```python
# processors/gain_control.py
import numpy as np
from audio_processor import AudioProcessor, AudioData

class AutoGainControl(AudioProcessor):
    """
    Automatically normalize bucket values to 0-255 range.

    Similar to BucketGainControl.cs in Windows version.
    """

    def __init__(
        self,
        auto_mode: bool = True,
        manual_reference: float = 50.0,
        attack_ratio: float = 0.75,
        decay_ratio: float = 0.10
    ):
        """
        Args:
            auto_mode: Use automatic gain control
            manual_reference: Manual gain reference (1-100) if not auto
            attack_ratio: Weight for new value when signal increases (0-1)
            decay_ratio: Weight for new value when signal decreases (0-1)
        """
        super().__init__()
        self.auto_mode = auto_mode
        self.manual_reference = manual_reference
        self.attack_ratio = attack_ratio
        self.decay_ratio = decay_ratio

        # State
        self.gain_span = 1.0
        self.gain_offset = 0.0

    def _process(self, data: AudioData) -> Optional[AudioData]:
        """Apply gain control to buckets."""
        buckets = data.buckets

        if self.auto_mode:
            # Auto gain mode
            current_max = np.max(buckets)
            current_min = np.min(buckets)
            current_span = current_max - current_min

            if current_span > 0:
                # Asymmetric response
                if current_span > self.gain_span:
                    # Fast attack: signal got louder
                    self.gain_span = (
                        self.gain_span * (1 - self.attack_ratio) +
                        current_span * self.attack_ratio
                    )
                else:
                    # Slow decay: signal got quieter
                    self.gain_span = (
                        self.gain_span * (1 - self.decay_ratio) +
                        current_span * self.decay_ratio
                    )

                # Update offset (slower)
                self.gain_offset = (
                    self.gain_offset * 0.95 +
                    current_min * 0.05
                )

                # Normalize to 0-255
                buckets = (buckets - self.gain_offset) / self.gain_span * 255.0
        else:
            # Manual gain mode
            span = 10 ** (self.manual_reference / 50.0)
            buckets = buckets / span * 255.0

        # Clamp to 0-255
        buckets = np.clip(buckets, 0, 255)

        data.buckets = buckets
        return data
```

### Beat Detector

```python
# processors/beat_detector.py
import numpy as np
from collections import deque
from audio_processor import AudioProcessor, AudioData

class BeatDetector(AudioProcessor):
    """
    Simple energy-based beat detection.

    Similar to BeatDetector.cs in Windows version.
    """

    def __init__(
        self,
        bass_min_freq: float = 100.0,
        bass_max_freq: float = 500.0,
        history_size: int = 50,
        threshold_multiplier: float = 1.20
    ):
        """
        Args:
            bass_min_freq: Minimum frequency for bass range (Hz)
            bass_max_freq: Maximum frequency for bass range (Hz)
            history_size: Number of frames to keep in history
            threshold_multiplier: Beat threshold (e.g., 1.20 = 20% above average)
        """
        super().__init__()
        self.bass_min_freq = bass_min_freq
        self.bass_max_freq = bass_max_freq
        self.threshold_multiplier = threshold_multiplier
        self.history = deque(maxlen=history_size)

    def _process(self, data: AudioData) -> Optional[AudioData]:
        """Detect beats in bass frequency range."""
        magnitudes = data.fft_magnitudes
        frequencies = data.fft_frequencies

        # Calculate bass energy
        mask = (
            (frequencies >= self.bass_min_freq) &
            (frequencies <= self.bass_max_freq)
        )
        bass_energy = np.sum(magnitudes[mask])

        # Update history
        self.history.append(bass_energy)

        # Calculate adaptive threshold
        if len(self.history) > 0:
            average = np.mean(self.history)
            threshold = average * self.threshold_multiplier
            data.is_beat = bass_energy > threshold
        else:
            data.is_beat = False

        return data
```

---

## Network Communication

### WLED Packet Structure

```python
# wled_packet.py
import struct
from dataclasses import dataclass
import numpy as np

@dataclass
class WLEDPacket:
    """
    WLED Audio Sync Protocol v2 packet.

    Total size: 44 bytes
    """
    pressure: int = 0              # uint16, sound pressure (8.8 fixed-point)
    sample_raw: float = 0.0        # float, current audio level
    sample_smth: float = 0.0       # float, smoothed audio level
    sample_peak: int = 0           # uint8, beat detection (0 or 1)
    frame_counter: int = 0         # uint8, packet sequence number
    fft_bins: np.ndarray = None    # 16 × uint8, frequency buckets
    zero_crossings: int = 0        # uint16, zero crossing count
    fft_magnitude: float = 0.0     # float, peak FFT magnitude
    fft_major_peak: float = 0.0    # float, peak frequency (Hz)

    def __post_init__(self):
        if self.fft_bins is None:
            self.fft_bins = np.zeros(16, dtype=np.uint8)

    def serialize(self) -> bytes:
        """
        Serialize packet to bytes for UDP transmission.

        Returns:
            44-byte packet
        """
        # Header: "00002\0" (6 bytes)
        header = b'00002\x00'

        # Pressure (2 bytes, uint16, little-endian)
        pressure_bytes = struct.pack('<H', self.pressure & 0xFFFF)

        # Sample raw (4 bytes, float, little-endian)
        sample_raw_bytes = struct.pack('<f', self.sample_raw)

        # Sample smoothed (4 bytes, float, little-endian)
        sample_smth_bytes = struct.pack('<f', self.sample_smth)

        # Sample peak (1 byte, uint8)
        sample_peak_bytes = struct.pack('<B', self.sample_peak & 0xFF)

        # Frame counter (1 byte, uint8)
        frame_counter_bytes = struct.pack('<B', self.frame_counter & 0xFF)

        # FFT bins (16 bytes, 16 × uint8)
        fft_bins_bytes = self.fft_bins.astype(np.uint8).tobytes()

        # Zero crossings (2 bytes, uint16, little-endian)
        zero_crossings_bytes = struct.pack('<H', self.zero_crossings & 0xFFFF)

        # FFT magnitude (4 bytes, float, little-endian)
        fft_magnitude_bytes = struct.pack('<f', self.fft_magnitude)

        # FFT major peak (4 bytes, float, little-endian)
        fft_major_peak_bytes = struct.pack('<f', self.fft_major_peak)

        # Concatenate all fields
        packet = (
            header +
            pressure_bytes +
            sample_raw_bytes +
            sample_smth_bytes +
            sample_peak_bytes +
            frame_counter_bytes +
            fft_bins_bytes +
            zero_crossings_bytes +
            fft_magnitude_bytes +
            fft_major_peak_bytes
        )

        assert len(packet) == 44, f"Packet size is {len(packet)}, expected 44"
        return packet

    @classmethod
    def from_audio_data(cls, data, frame_counter: int = 0) -> 'WLEDPacket':
        """
        Create WLED packet from processed audio data.

        Args:
            data: AudioData object from processing pipeline
            frame_counter: Current frame number (0-255)

        Returns:
            WLEDPacket ready for transmission
        """
        # Calculate pressure (sound pressure level)
        max_bucket = np.max(data.buckets)
        pressure_value = np.sqrt(max_bucket * 16.0)
        pressure_fixed = int(pressure_value * 256)  # Convert to 8.8 fixed-point

        # Sample raw (current level)
        sample_raw = float(np.mean(data.buckets))

        # Sample smoothed (exponential moving average)
        # Note: This should be maintained as state, simplified here
        sample_smth = sample_raw

        # Sample peak (beat detection)
        sample_peak = 1 if data.is_beat else 0

        # FFT bins (16 buckets, 0-255)
        fft_bins = data.buckets.astype(np.uint8)

        # FFT magnitude (scaled for WLED)
        fft_magnitude = float(data.peak_magnitude * 16.0)

        return cls(
            pressure=pressure_fixed,
            sample_raw=sample_raw,
            sample_smth=sample_smth,
            sample_peak=sample_peak,
            frame_counter=frame_counter % 256,
            fft_bins=fft_bins,
            zero_crossings=data.zero_crossings,
            fft_magnitude=fft_magnitude,
            fft_major_peak=float(data.peak_frequency)
        )
```

### Network Manager

```python
# network_manager.py
import socket
import threading
from typing import List, Optional
from enum import Enum
from wled_packet import WLEDPacket

class SendMode(Enum):
    """Network send modes."""
    BROADCAST_LAN = "broadcast_lan"
    BROADCAST_SUBNET = "broadcast_subnet"
    MULTICAST = "multicast"
    TARGET_LIST = "target_list"

class NetworkManager:
    """
    Manages UDP packet transmission to WLED devices.

    Similar to NetworkManager.cs in Windows version.
    """

    def __init__(
        self,
        send_mode: SendMode = SendMode.BROADCAST_LAN,
        sr_port: int = 11988,
        local_ip: Optional[str] = None,
        subnet_addresses: Optional[List[str]] = None,
        target_ips: Optional[List[str]] = None,
        multicast_group: str = "239.0.0.1"
    ):
        """
        Args:
            send_mode: How to send packets (broadcast, multicast, etc.)
            sr_port: UDP destination port (default: 11988)
            local_ip: Local IP to bind to (None = auto-detect)
            subnet_addresses: List of subnet broadcast IPs
            target_ips: List of specific WLED device IPs
            multicast_group: Multicast group address
        """
        self.send_mode = send_mode
        self.sr_port = sr_port
        self.local_ip = local_ip or self._get_local_ip()
        self.subnet_addresses = subnet_addresses or []
        self.target_ips = target_ips or []
        self.multicast_group = multicast_group

        self.socket = None
        self.running = False
        self.frame_counter = 0

        # For smoothing
        self.last_sample_smth = 0.0

    def _get_local_ip(self) -> str:
        """Auto-detect local IP address."""
        try:
            # Create a socket to determine the local IP
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.connect(("8.8.8.8", 80))
            local_ip = s.getsockname()[0]
            s.close()
            return local_ip
        except Exception:
            return "0.0.0.0"

    def start(self):
        """Initialize UDP socket."""
        try:
            self.socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)

            # Enable broadcast
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)

            # Bind to local IP
            self.socket.bind((self.local_ip, 0))

            # Join multicast group if needed
            if self.send_mode == SendMode.MULTICAST:
                mreq = socket.inet_aton(self.multicast_group) + \
                       socket.inet_aton(self.local_ip)
                self.socket.setsockopt(
                    socket.IPPROTO_IP,
                    socket.IP_ADD_MEMBERSHIP,
                    mreq
                )

            self.running = True
            print(f"Network manager started (mode: {self.send_mode.value}, "
                  f"port: {self.sr_port})")

        except Exception as e:
            raise RuntimeError(f"Failed to start network manager: {e}")

    def stop(self):
        """Close UDP socket."""
        self.running = False
        if self.socket:
            self.socket.close()
            self.socket = None
            print("Network manager stopped")

    def send_packet(self, packet: WLEDPacket):
        """
        Send packet to WLED devices.

        Args:
            packet: WLEDPacket to transmit
        """
        if not self.running or not self.socket:
            return

        # Update frame counter
        packet.frame_counter = self.frame_counter
        self.frame_counter = (self.frame_counter + 1) % 256

        # Apply exponential smoothing to sample_smth
        packet.sample_smth = (
            self.last_sample_smth * 0.75 +
            packet.sample_raw * 0.25
        )
        self.last_sample_smth = packet.sample_smth

        # Serialize packet
        data = packet.serialize()

        # Send based on mode
        try:
            if self.send_mode == SendMode.BROADCAST_LAN:
                self.socket.sendto(data, ('<broadcast>', self.sr_port))

            elif self.send_mode == SendMode.BROADCAST_SUBNET:
                for subnet in self.subnet_addresses:
                    self.socket.sendto(data, (subnet, self.sr_port))

            elif self.send_mode == SendMode.MULTICAST:
                self.socket.sendto(data, (self.multicast_group, self.sr_port))

            elif self.send_mode == SendMode.TARGET_LIST:
                for ip in self.target_ips:
                    self.socket.sendto(data, (ip, self.sr_port))

        except Exception as e:
            print(f"Error sending packet: {e}")

    def __enter__(self):
        self.start()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.stop()
```

---

## Threading Model

### Main Application with Threading

```python
# main.py
import threading
import time
import signal
import sys
from queue import Queue
from audio_capture import AudioCapture
from audio_processor import AudioData, ProcessorChain
from processors.silence_detector import SilenceDetector
from processors.statistics import StatisticsProcessor
from processors.fft_transform import FFTTransform
from processors.bucketizer import Bucketizer
from processors.gain_control import AutoGainControl
from processors.beat_detector import BeatDetector
from network_manager import NetworkManager, SendMode
from wled_packet import WLEDPacket

class WLEDAudioServer:
    """
    Main application class for WLED Audio Server.

    Manages audio capture, processing, and network transmission
    using multi-threading.
    """

    def __init__(self, config: dict):
        """
        Args:
            config: Configuration dictionary
        """
        self.config = config
        self.running = False

        # Threading
        self.audio_queue = Queue(maxsize=10)
        self.audio_thread = None
        self.network_thread = None

        # Components
        self.audio_capture = None
        self.processor_chain = None
        self.network_manager = None

    def _setup_processor_chain(self):
        """Create audio processing pipeline."""
        chain = ProcessorChain()

        # Add processors in order
        chain.add_processor(SilenceDetector(
            threshold=self.config.get('silence_threshold', 0.001)
        ))

        chain.add_processor(StatisticsProcessor())

        chain.add_processor(FFTTransform(
            window_type=self.config.get('window_type', 'flattop'),
            zero_pad=True
        ))

        chain.add_processor(BeatDetector(
            bass_min_freq=100.0,
            bass_max_freq=500.0,
            threshold_multiplier=1.20
        ))

        chain.add_processor(Bucketizer(
            num_buckets=16,
            min_freq=self.config.get('min_freq', 40.0),
            max_freq=self.config.get('max_freq', 10000.0),
            distribution=self.config.get('distribution', 'logarithmic'),
            scaling=self.config.get('scaling', 'sqrt')
        ))

        chain.add_processor(AutoGainControl(
            auto_mode=self.config.get('auto_gain', True),
            manual_reference=self.config.get('manual_gain', 50.0)
        ))

        return chain

    def _audio_callback(self, samples):
        """
        Callback from audio capture thread.

        Puts raw samples into queue for processing.
        """
        if not self.audio_queue.full():
            self.audio_queue.put(samples)

    def _audio_processing_loop(self):
        """
        Audio processing thread.

        Consumes samples from queue, processes through chain,
        and sends to network thread.
        """
        print("Audio processing thread started")

        while self.running:
            try:
                # Get samples from queue (timeout to allow checking self.running)
                samples = self.audio_queue.get(timeout=0.1)

                # Create audio data container
                audio_data = AudioData(
                    samples=samples,
                    sample_rate=self.config.get('sample_rate', 44100)
                )

                # Process through chain
                result = self.processor_chain.process(audio_data)

                # If processing succeeded (not silent), create packet
                if result is not None:
                    packet = WLEDPacket.from_audio_data(result)
                    self.network_manager.send_packet(packet)

            except Exception as e:
                # Queue timeout or processing error
                pass

        print("Audio processing thread stopped")

    def _network_fallback_loop(self):
        """
        Network fallback thread.

        Sends periodic packets during silence to keep connection alive.
        """
        print("Network fallback thread started")

        last_packet_time = time.time()

        while self.running:
            time.sleep(0.5)  # Check every 500ms

            current_time = time.time()
            if current_time - last_packet_time > 0.5:
                # Send empty packet
                packet = WLEDPacket()
                self.network_manager.send_packet(packet)
                last_packet_time = current_time

        print("Network fallback thread stopped")

    def start(self):
        """Start the WLED Audio Server."""
        print("Starting WLED Audio Server...")

        # Create components
        self.processor_chain = self._setup_processor_chain()

        self.network_manager = NetworkManager(
            send_mode=SendMode[self.config.get('send_mode', 'BROADCAST_LAN')],
            sr_port=self.config.get('sr_port', 11988),
            local_ip=self.config.get('local_ip'),
            target_ips=self.config.get('target_ips', [])
        )
        self.network_manager.start()

        self.audio_capture = AudioCapture(
            device_name=self.config.get('device_name'),
            sample_rate=self.config.get('sample_rate', 44100),
            channels=self.config.get('channels', 2),
            blocksize=self.config.get('blocksize', 2048),
            callback=self._audio_callback
        )
        self.audio_capture.start()

        # Start threads
        self.running = True

        self.audio_thread = threading.Thread(
            target=self._audio_processing_loop,
            daemon=True
        )
        self.audio_thread.start()

        self.network_thread = threading.Thread(
            target=self._network_fallback_loop,
            daemon=True
        )
        self.network_thread.start()

        print("WLED Audio Server started successfully!")

    def stop(self):
        """Stop the WLED Audio Server."""
        print("Stopping WLED Audio Server...")

        self.running = False

        # Stop audio capture
        if self.audio_capture:
            self.audio_capture.stop()

        # Wait for threads
        if self.audio_thread:
            self.audio_thread.join(timeout=2.0)
        if self.network_thread:
            self.network_thread.join(timeout=2.0)

        # Stop network manager
        if self.network_manager:
            self.network_manager.stop()

        print("WLED Audio Server stopped")

    def __enter__(self):
        self.start()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.stop()


# Example usage
if __name__ == "__main__":
    # Configuration
    config = {
        'device_name': 'BlackHole 2ch',  # macOS audio device
        'sample_rate': 44100,
        'blocksize': 2048,
        'channels': 2,
        'silence_threshold': 0.001,
        'min_freq': 40.0,
        'max_freq': 10000.0,
        'distribution': 'logarithmic',
        'scaling': 'sqrt',
        'auto_gain': True,
        'send_mode': 'BROADCAST_LAN',
        'sr_port': 11988,
        'target_ips': []
    }

    # Signal handler for graceful shutdown
    server = None

    def signal_handler(sig, frame):
        print("\nShutdown signal received...")
        if server:
            server.stop()
        sys.exit(0)

    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)

    # Start server
    server = WLEDAudioServer(config)
    server.start()

    try:
        # Keep main thread alive
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        server.stop()
```

---

## Configuration Management

```python
# config.py
import json
import os
from pathlib import Path
from typing import Any, Dict

class Config:
    """
    Configuration manager with JSON persistence.

    Similar to Settings in Windows version but using JSON.
    """

    DEFAULT_CONFIG = {
        # Audio settings
        'device_name': 'BlackHole 2ch',
        'sample_rate': 44100,
        'blocksize': 2048,
        'channels': 2,
        'silence_threshold': 0.001,

        # FFT settings
        'min_freq': 40.0,
        'max_freq': 10000.0,
        'distribution': 'logarithmic',  # or 'linear'
        'scaling': 'sqrt',  # 'linear', 'sqrt', 'log'
        'window_type': 'flattop',

        # Gain settings
        'auto_gain': True,
        'manual_gain': 50.0,

        # Network settings
        'send_mode': 'BROADCAST_LAN',  # BROADCAST_LAN, MULTICAST, TARGET_LIST
        'sr_port': 11988,
        'local_ip': None,
        'subnet_addresses': [],
        'target_ips': [],
        'multicast_group': '239.0.0.1',

        # Application settings
        'start_minimized': False,
        'log_level': 'INFO'
    }

    def __init__(self, config_path: str = None):
        """
        Args:
            config_path: Path to config file (default: ~/.wled_audio_server/config.json)
        """
        if config_path is None:
            config_dir = Path.home() / '.wled_audio_server'
            config_dir.mkdir(exist_ok=True)
            config_path = config_dir / 'config.json'

        self.config_path = Path(config_path)
        self.config: Dict[str, Any] = self.DEFAULT_CONFIG.copy()

        # Load existing config
        self.load()

    def load(self):
        """Load configuration from file."""
        if self.config_path.exists():
            try:
                with open(self.config_path, 'r') as f:
                    loaded = json.load(f)
                    self.config.update(loaded)
                print(f"Configuration loaded from {self.config_path}")
            except Exception as e:
                print(f"Error loading config: {e}, using defaults")

    def save(self):
        """Save configuration to file."""
        try:
            with open(self.config_path, 'w') as f:
                json.dump(self.config, f, indent=2)
            print(f"Configuration saved to {self.config_path}")
        except Exception as e:
            print(f"Error saving config: {e}")

    def get(self, key: str, default: Any = None) -> Any:
        """Get configuration value."""
        return self.config.get(key, default)

    def set(self, key: str, value: Any):
        """Set configuration value."""
        self.config[key] = value

    def __getitem__(self, key: str) -> Any:
        return self.config[key]

    def __setitem__(self, key: str, value: Any):
        self.config[key] = value


# Example usage
if __name__ == "__main__":
    config = Config()

    # Get values
    print(f"Device: {config.get('device_name')}")
    print(f"Sample rate: {config['sample_rate']}")

    # Set values
    config.set('target_ips', ['192.168.1.50', '192.168.1.51'])
    config.save()
```

---

## GUI Implementation (Optional)

### Simple Tkinter GUI

```python
# gui.py
import tkinter as tk
from tkinter import ttk, messagebox
import threading
from main import WLEDAudioServer
from config import Config
from audio_capture import AudioCapture

class WLEDServerGUI:
    """
    Simple GUI for WLED Audio Server using Tkinter.

    Similar to MainForm.cs in Windows version.
    """

    def __init__(self):
        self.window = tk.Tk()
        self.window.title("WLED Audio Server - macOS")
        self.window.geometry("500x600")

        self.config = Config()
        self.server = None
        self.running = False

        self._create_widgets()

    def _create_widgets(self):
        """Create GUI widgets."""
        # Title
        title = tk.Label(
            self.window,
            text="WLED Audio Server",
            font=("Arial", 16, "bold")
        )
        title.pack(pady=10)

        # Status frame
        status_frame = tk.LabelFrame(self.window, text="Status", padx=10, pady=10)
        status_frame.pack(fill="x", padx=10, pady=5)

        self.status_label = tk.Label(
            status_frame,
            text="Stopped",
            font=("Arial", 12),
            fg="red"
        )
        self.status_label.pack()

        # Audio settings frame
        audio_frame = tk.LabelFrame(self.window, text="Audio Settings", padx=10, pady=10)
        audio_frame.pack(fill="x", padx=10, pady=5)

        tk.Label(audio_frame, text="Audio Device:").grid(row=0, column=0, sticky="w")
        self.device_var = tk.StringVar(value=self.config.get('device_name'))
        device_combo = ttk.Combobox(audio_frame, textvariable=self.device_var, width=30)
        device_combo['values'] = self._get_audio_devices()
        device_combo.grid(row=0, column=1, padx=5, pady=2)

        tk.Label(audio_frame, text="Sample Rate:").grid(row=1, column=0, sticky="w")
        self.sample_rate_var = tk.StringVar(value=str(self.config.get('sample_rate')))
        sample_rate_combo = ttk.Combobox(audio_frame, textvariable=self.sample_rate_var, width=30)
        sample_rate_combo['values'] = ['44100', '48000']
        sample_rate_combo.grid(row=1, column=1, padx=5, pady=2)

        # Network settings frame
        network_frame = tk.LabelFrame(self.window, text="Network Settings", padx=10, pady=10)
        network_frame.pack(fill="x", padx=10, pady=5)

        tk.Label(network_frame, text="Send Mode:").grid(row=0, column=0, sticky="w")
        self.send_mode_var = tk.StringVar(value=self.config.get('send_mode'))
        send_mode_combo = ttk.Combobox(network_frame, textvariable=self.send_mode_var, width=30)
        send_mode_combo['values'] = ['BROADCAST_LAN', 'MULTICAST', 'TARGET_LIST']
        send_mode_combo.grid(row=0, column=1, padx=5, pady=2)

        tk.Label(network_frame, text="Port:").grid(row=1, column=0, sticky="w")
        self.port_var = tk.StringVar(value=str(self.config.get('sr_port')))
        port_entry = tk.Entry(network_frame, textvariable=self.port_var, width=32)
        port_entry.grid(row=1, column=1, padx=5, pady=2)

        tk.Label(network_frame, text="Target IPs (comma-separated):").grid(row=2, column=0, sticky="w")
        self.target_ips_var = tk.StringVar(value=','.join(self.config.get('target_ips', [])))
        target_ips_entry = tk.Entry(network_frame, textvariable=self.target_ips_var, width=32)
        target_ips_entry.grid(row=2, column=1, padx=5, pady=2)

        # Control buttons
        button_frame = tk.Frame(self.window, padx=10, pady=10)
        button_frame.pack(fill="x")

        self.start_button = tk.Button(
            button_frame,
            text="Start Server",
            command=self._start_server,
            bg="green",
            fg="white",
            font=("Arial", 12, "bold"),
            width=15
        )
        self.start_button.pack(side="left", padx=5)

        self.stop_button = tk.Button(
            button_frame,
            text="Stop Server",
            command=self._stop_server,
            bg="red",
            fg="white",
            font=("Arial", 12, "bold"),
            width=15,
            state="disabled"
        )
        self.stop_button.pack(side="left", padx=5)

        # Info text
        info_text = tk.Text(self.window, height=10, wrap="word")
        info_text.pack(fill="both", expand=True, padx=10, pady=5)
        info_text.insert("1.0",
            "Instructions:\n\n"
            "1. Install BlackHole: brew install blackhole-2ch\n"
            "2. Create Multi-Output Device in Audio MIDI Setup\n"
            "3. Select BlackHole device above\n"
            "4. Configure network settings\n"
            "5. Click 'Start Server'\n\n"
            "Ensure WLED devices are on the same network!"
        )
        info_text.config(state="disabled")

    def _get_audio_devices(self):
        """Get list of available audio devices."""
        try:
            import sounddevice as sd
            devices = sd.query_devices()
            device_names = []
            for idx, device in enumerate(devices):
                if device['max_input_channels'] > 0:
                    device_names.append(device['name'])
            return device_names
        except Exception:
            return ['BlackHole 2ch', 'Default']

    def _start_server(self):
        """Start the WLED Audio Server."""
        try:
            # Update config from GUI
            self.config['device_name'] = self.device_var.get()
            self.config['sample_rate'] = int(self.sample_rate_var.get())
            self.config['send_mode'] = self.send_mode_var.get()
            self.config['sr_port'] = int(self.port_var.get())
            target_ips_str = self.target_ips_var.get().strip()
            self.config['target_ips'] = [
                ip.strip() for ip in target_ips_str.split(',') if ip.strip()
            ]
            self.config.save()

            # Start server in background thread
            self.server = WLEDAudioServer(self.config.config)
            threading.Thread(target=self.server.start, daemon=True).start()

            self.running = True
            self.status_label.config(text="Running", fg="green")
            self.start_button.config(state="disabled")
            self.stop_button.config(state="normal")

        except Exception as e:
            messagebox.showerror("Error", f"Failed to start server:\n{e}")

    def _stop_server(self):
        """Stop the WLED Audio Server."""
        if self.server:
            threading.Thread(target=self.server.stop, daemon=True).start()
            self.running = False
            self.status_label.config(text="Stopped", fg="red")
            self.start_button.config(state="normal")
            self.stop_button.config(state="disabled")

    def run(self):
        """Run the GUI main loop."""
        self.window.mainloop()


# Example usage
if __name__ == "__main__":
    gui = WLEDServerGUI()
    gui.run()
```

---

## Complete Implementation Examples

### Minimal Command-Line Version

```python
# minimal_cli.py
"""
Minimal CLI version of WLED Audio Server for macOS.

Usage:
    python minimal_cli.py
"""

import sys
import signal
import time
from main import WLEDAudioServer
from audio_capture import AudioCapture

def main():
    print("=" * 60)
    print("WLED Audio Server - macOS")
    print("=" * 60)

    # List available devices
    print("\nAvailable audio devices:")
    AudioCapture.list_devices()

    # Simple configuration
    config = {
        'device_name': 'BlackHole 2ch',
        'sample_rate': 44100,
        'blocksize': 2048,
        'send_mode': 'BROADCAST_LAN',
        'sr_port': 11988
    }

    print(f"\nConfiguration:")
    print(f"  Device: {config['device_name']}")
    print(f"  Sample Rate: {config['sample_rate']} Hz")
    print(f"  Send Mode: {config['send_mode']}")
    print(f"  Port: {config['sr_port']}")

    # Create and start server
    server = WLEDAudioServer(config)

    # Signal handler
    def signal_handler(sig, frame):
        print("\n\nShutting down...")
        server.stop()
        sys.exit(0)

    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)

    # Start
    print("\nStarting server...")
    server.start()

    print("\nServer running. Press Ctrl+C to stop.\n")

    # Keep alive
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        server.stop()

if __name__ == "__main__":
    main()
```

---

## Installation and Setup

### Step 1: Install System Dependencies

```bash
# Install Homebrew (if not already installed)
/bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"

# Install BlackHole virtual audio driver
brew install blackhole-2ch
```

### Step 2: Configure Audio Routing

1. Open **Audio MIDI Setup** (in /Applications/Utilities/)
2. Click the **+** button at bottom-left
3. Select **"Create Multi-Output Device"**
4. Check both:
   - Your speakers/headphones
   - BlackHole 2ch
5. Right-click the Multi-Output Device → **"Use This Device For Sound Output"**

### Step 3: Install Python Dependencies

```bash
# Create project directory
mkdir wled-audio-server-macos
cd wled-audio-server-macos

# Create virtual environment
python3 -m venv venv
source venv/bin/activate

# Install dependencies
pip install numpy scipy sounddevice
```

### Step 4: Create Project Structure

```
wled-audio-server-macos/
├── main.py
├── audio_capture.py
├── audio_processor.py
├── network_manager.py
├── wled_packet.py
├── config.py
├── gui.py (optional)
├── processors/
│   ├── __init__.py
│   ├── silence_detector.py
│   ├── statistics.py
│   ├── fft_transform.py
│   ├── bucketizer.py
│   ├── gain_control.py
│   └── beat_detector.py
├── requirements.txt
└── README.md
```

### Step 5: Run the Application

```bash
# Activate virtual environment
source venv/bin/activate

# Run CLI version
python main.py

# Or run GUI version
python gui.py
```

---

## Troubleshooting

### Audio Capture Issues

**Problem**: "Audio device not found"

**Solutions**:

- Verify BlackHole is installed: `brew list | grep blackhole`
- List devices: `python -c "from audio_capture import AudioCapture; AudioCapture.list_devices()"`
- Check device name matches exactly (case-sensitive)

---

**Problem**: "No audio captured" (bars not moving)

**Solutions**:

- Ensure Multi-Output Device is set as system output
- Play audio and verify it's audible
- Check macOS microphone permissions: System Preferences → Security & Privacy → Privacy → Microphone
- Try increasing silence threshold in config

---

### Network Issues

**Problem**: WLED devices not responding

**Solutions**:

- Verify WLED is Sound Reactive version (not standard WLED)
- Enable Audio Reactive in WLED settings
- Set WLED sync mode to "Receive"
- Check WLED and Mac are on same network
- Try `TARGET_LIST` mode with specific WLED IP
- Verify port 11988 is not blocked by firewall

---

**Problem**: "Permission denied" binding to network

**Solutions**:

- Ensure port number is > 1024 (no root required)
- Check firewall settings: System Preferences → Security & Privacy → Firewall
- Try different local IP address

---

### Performance Issues

**Problem**: High CPU usage

**Solutions**:

- Increase `blocksize` (e.g., 4096 instead of 2048)
- Use `linear` distribution instead of `logarithmic`
- Disable beat detection if not needed
- Lower `max_freq` (e.g., 5000 instead of 10000)

---

**Problem**: Latency / delayed response

**Solutions**:

- Decrease `blocksize` (e.g., 1024 instead of 2048)
- Use `sounddevice` instead of `pyaudio`
- Reduce silence threshold
- Check network latency (ping WLED device)

---

## macOS-Specific Notes

### Permissions

When first running the application, macOS will prompt:

**"Python would like to access the microphone"**

- Click **"OK"** to allow
- This is required even for loopback audio capture

If accidentally denied:

- Go to System Preferences → Security & Privacy → Privacy → Microphone
- Check the box next to Terminal or Python

### Codesigning for Distribution

If distributing the application:

```bash
# Sign the application
codesign --deep --force --verify --verbose --sign "Developer ID Application: Your Name" YourApp.app

# Create installer
productbuild --component YourApp.app /Applications YourInstaller.pkg
```

### Creating .app Bundle

```bash
# Install py2app
pip install py2app

# Create setup.py
python setup.py py2app

# Run
open dist/WLEDAudioServer.app
```

---

## Performance Benchmarks

### Expected Performance (M1 MacBook Air)

| Metric            | Value    |
| ----------------- | -------- |
| CPU Usage         | 1-3%     |
| Memory Usage      | 40-60 MB |
| Latency           | 20-50ms  |
| Network Bandwidth | ~20 Kbps |

### Optimization Tips

1. **Use compiled NumPy**: `pip install numpy` (installs optimized BLAS)
2. **Enable NumPy threading**: `export OMP_NUM_THREADS=2`
3. **Use power-of-2 blocksize**: 1024, 2048, 4096
4. **Reduce FFT size** if real-time response is critical

---

## Comparison: Windows vs macOS Implementation

| Aspect             | Windows (.NET)             | macOS (Python)               |
| ------------------ | -------------------------- | ---------------------------- |
| **Audio Capture**  | WASAPI Loopback (built-in) | BlackHole (requires install) |
| **GUI Framework**  | Windows Forms              | Tkinter / PyQt5              |
| **Threading**      | Manual threads             | threading module             |
| **FFT Library**    | FftSharp                   | NumPy / SciPy                |
| **Config Storage** | Windows Registry / XML     | JSON file                    |
| **Distribution**   | .exe installer             | .app bundle / Python script  |
| **Performance**    | Very fast (compiled)       | Fast (NumPy is C)            |

---

## Future Enhancements

### Potential Improvements

1. **CoreAudio Direct Access**: Bypass BlackHole using CoreAudio API (via PyObjC)
2. **Web UI**: Flask/FastAPI-based web interface for remote control
3. **Auto Device Detection**: Automatically find and use system audio device
4. **WLED Discovery**: Scan network for WLED devices using mDNS
5. **Visualizations**: Real-time spectrum analyzer display
6. **Presets**: Save/load different configurations for different scenarios
7. **Machine Learning**: Advanced beat/genre detection

---

## Additional Resources

### Documentation Links

- **sounddevice**: https://python-sounddevice.readthedocs.io/
- **NumPy FFT**: https://numpy.org/doc/stable/reference/routines.fft.html
- **SciPy Signal**: https://docs.scipy.org/doc/scipy/reference/signal.html
- **BlackHole**: https://github.com/ExistentialAudio/BlackHole
- **WLED Audio Sync**: https://mm.kno.wled.ge/WLEDSR/UDP-Sound-Sync

### Example Projects

- **python-sounddevice examples**: https://github.com/spatialaudio/python-sounddevice/tree/master/examples
- **Real-time audio processing**: https://github.com/topics/audio-processing-python

---

## Appendix

### A. Complete requirements.txt

```
numpy>=1.21.0
scipy>=1.7.0
sounddevice>=0.4.5
```

### B. Example config.json

```json
{
  "device_name": "BlackHole 2ch",
  "sample_rate": 44100,
  "blocksize": 2048,
  "channels": 2,
  "silence_threshold": 0.001,
  "min_freq": 40.0,
  "max_freq": 10000.0,
  "distribution": "logarithmic",
  "scaling": "sqrt",
  "window_type": "flattop",
  "auto_gain": true,
  "manual_gain": 50.0,
  "send_mode": "BROADCAST_LAN",
  "sr_port": 11988,
  "local_ip": null,
  "subnet_addresses": [],
  "target_ips": [],
  "multicast_group": "239.0.0.1",
  "start_minimized": false,
  "log_level": "INFO"
}
```

### C. macOS Audio Device Names

Common device names on macOS:

- `"BlackHole 2ch"` - BlackHole virtual device
- `"BlackHole 16ch"` - BlackHole 16-channel version
- `"Multi-Output Device"` - User-created aggregate device
- `"Built-in Microphone"` - Mac's internal mic
- `"External Microphone"` - USB/Bluetooth mic

---

**Document Version**: 1.0
**Last Updated**: 2026-01-23
**Target Platform**: macOS 10.15+ (Catalina and later)
**Python Version**: 3.9+
