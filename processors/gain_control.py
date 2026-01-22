"""
Auto gain control processor.

Automatically normalizes bucket values to 0-255 range.
"""

import numpy as np
from typing import Optional
import sys
import os

# Add parent directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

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
        Initialize auto gain control.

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
        """
        Apply gain control to buckets.

        Args:
            data: Audio data with frequency buckets

        Returns:
            Audio data with normalized buckets
        """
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
