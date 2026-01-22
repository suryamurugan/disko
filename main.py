"""
WLED Audio Server - Main application.

Real-time audio reactive sync for macOS.
"""

import threading
import time
import signal
import sys
import numpy as np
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
        Initialize WLED Audio Server.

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

        Args:
            samples: Audio samples from capture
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
                    
                    # Debug output every 50 packets
                    if self.network_manager.frame_counter % 50 == 0:
                        max_bin = int(np.max(result.buckets))
                        avg_bin = int(np.mean(result.buckets))
                        print(f"[Audio] Bins: max={max_bin}, avg={avg_bin}, "
                              f"peak_freq={result.peak_frequency:.0f}Hz, "
                              f"beat={result.is_beat}")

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
        """Context manager entry."""
        self.start()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit."""
        self.stop()


def main():
    """Main entry point."""
    print("=" * 60)
    print("WLED Audio Server - macOS")
    print("=" * 60)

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

    print("\nServer running. Press Ctrl+C to stop.\n")

    try:
        # Keep main thread alive
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        server.stop()


if __name__ == "__main__":
    main()
