"""
Frequency bucketizer processor.

Divides FFT spectrum into frequency buckets.
"""

import numpy as np
from typing import Optional, Literal
import sys
import os

# Add parent directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from audio_processor import AudioProcessor, AudioData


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
        Initialize bucketizer.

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
        """
        Compute frequency boundaries for each bucket.

        Returns:
            Array of bucket edge frequencies
        """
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
        """
        Apply scaling to bucket value.

        Args:
            value: Raw bucket value

        Returns:
            Scaled value
        """
        if self.scaling == 'linear':
            return value * 0.001769
        elif self.scaling == 'sqrt':
            return np.sqrt(value) * 0.04193
        else:  # log
            return np.log10(value * 1000000 + 1) / 7.4804

    def _process(self, data: AudioData) -> Optional[AudioData]:
        """
        Divide FFT into buckets.

        Args:
            data: Audio data with FFT results

        Returns:
            Audio data with frequency buckets
        """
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
