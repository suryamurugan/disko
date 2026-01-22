"""
FFT transform processor.

Performs Fast Fourier Transform on audio samples.
"""

import numpy as np
from scipy import signal
from typing import Optional
import sys
import os

# Add parent directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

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
        Initialize FFT transformer.

        Args:
            window_type: Window function ('flattop', 'hann', 'hamming', 'blackman')
            zero_pad: Pad to next power of 2 for optimal FFT performance
        """
        super().__init__()
        self.window_type = window_type
        self.zero_pad = zero_pad

    def _next_power_of_2(self, n: int) -> int:
        """
        Find next power of 2 greater than or equal to n.

        Args:
            n: Input number

        Returns:
            Next power of 2
        """
        return 2 ** int(np.ceil(np.log2(n)))

    def _process(self, data: AudioData) -> Optional[AudioData]:
        """
        Perform FFT.

        Args:
            data: Audio data to transform

        Returns:
            Audio data with FFT results
        """
        samples = data.samples

        # Apply window function
        if self.window_type == 'flattop':
            window = signal.windows.flattop(len(samples))
        elif self.window_type == 'hann':
            window = signal.windows.hann(len(samples))
        elif self.window_type == 'hamming':
            window = signal.windows.hamming(len(samples))
        elif self.window_type == 'blackman':
            window = signal.windows.blackman(len(samples))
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
