"""
Beat detection processor.

Detects beats using energy-based analysis.
"""

import numpy as np
from collections import deque
from typing import Optional
import sys
import os

# Add parent directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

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
        Initialize beat detector.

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
        """
        Detect beats in bass frequency range.

        Args:
            data: Audio data with FFT results

        Returns:
            Audio data with beat detection result
        """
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
