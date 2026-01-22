"""
Silence detection processor.

Stops processing chain if audio is below threshold.
"""

import numpy as np
from typing import Optional
import sys
import os

# Add parent directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from audio_processor import AudioProcessor, AudioData


class SilenceDetector(AudioProcessor):
    """
    Detects silent audio and stops processing chain.

    Similar to CheckSampleSilence.cs in Windows version.
    """

    def __init__(self, threshold: float = 0.001):
        """
        Initialize silence detector.

        Args:
            threshold: Amplitude threshold for silence detection
                      (0.001 = -60dB, typical noise floor)
        """
        super().__init__()
        self.threshold = threshold

    def _process(self, data: AudioData) -> Optional[AudioData]:
        """
        Check if audio is silent.

        Args:
            data: Audio data to check

        Returns:
            Audio data if not silent, None if silent
        """
        max_amplitude = np.max(np.abs(data.samples))
        data.max_amplitude = max_amplitude

        if max_amplitude < self.threshold:
            data.is_silent = True
            return None  # Stop processing chain

        return data
