"""
Audio processing pipeline base classes.

Implements chain of responsibility pattern for audio processing.
"""

from abc import ABC, abstractmethod
import numpy as np
from typing import Optional


class AudioData:
    """Container for audio data passed through processing chain."""

    def __init__(self, samples: np.ndarray, sample_rate: int):
        """
        Initialize audio data container.

        Args:
            samples: Raw audio samples as numpy array
            sample_rate: Sample rate in Hz
        """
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
        """
        Set the next processor in the chain.

        Args:
            processor: Next processor to execute

        Returns:
            The processor that was added (for chaining)
        """
        self.next_processor = processor
        return processor

    def process(self, data: AudioData) -> Optional[AudioData]:
        """
        Process audio data and pass to next processor.

        Args:
            data: Audio data to process

        Returns:
            Processed audio data, or None to stop chain
        """
        result = self._process(data)

        if result is None:
            return None

        if self.next_processor:
            return self.next_processor.process(result)

        return result

    @abstractmethod
    def _process(self, data: AudioData) -> Optional[AudioData]:
        """
        Override this method to implement processing logic.

        Args:
            data: Audio data to process

        Returns:
            Processed audio data, or None to stop chain
        """
        pass


class ProcessorChain:
    """Manages the chain of audio processors."""

    def __init__(self):
        self.first_processor: Optional[AudioProcessor] = None

    def add_processor(self, processor: AudioProcessor):
        """
        Add a processor to the end of the chain.

        Args:
            processor: Processor to add
        """
        if self.first_processor is None:
            self.first_processor = processor
        else:
            current = self.first_processor
            while current.next_processor is not None:
                current = current.next_processor
            current.set_next(processor)

    def process(self, data: AudioData) -> Optional[AudioData]:
        """
        Process data through the entire chain.

        Args:
            data: Audio data to process

        Returns:
            Processed audio data, or None if chain stopped
        """
        if self.first_processor:
            return self.first_processor.process(data)
        return data
