"""
Sample statistics processor.

Calculates zero crossings and amplitude statistics.
"""

import numpy as np
from typing import Optional
import sys
import os

# Add parent directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from audio_processor import AudioProcessor, AudioData


class StatisticsProcessor(AudioProcessor):
    """
    Calculate audio statistics (zero crossings, amplitude).

    Similar to CalculateSampleStatistics.cs in Windows version.
    """

    def _process(self, data: AudioData) -> Optional[AudioData]:
        """
        Calculate statistics.

        Args:
            data: Audio data to analyze

        Returns:
            Audio data with computed statistics
        """
        samples = data.samples

        # Zero crossings
        zero_crossings = np.sum(
            np.diff(np.sign(samples)) != 0
        )
        data.zero_crossings = zero_crossings

        # Maximum amplitude
        data.max_amplitude = np.max(np.abs(samples))

        return data
