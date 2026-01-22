"""
WLED packet structure.

Implements WLED Audio Sync Protocol v2 packet serialization.
"""

import struct
from dataclasses import dataclass, field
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
    fft_bins: np.ndarray = field(default_factory=lambda: np.zeros(16, dtype=np.uint8))  # 16 × uint8, frequency buckets
    zero_crossings: int = 0        # uint16, zero crossing count
    fft_magnitude: float = 0.0     # float, peak FFT magnitude
    fft_major_peak: float = 0.0    # float, peak frequency (Hz)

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
