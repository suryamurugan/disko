#!/usr/bin/env python3
"""
Debug version of WLED Audio Server with verbose output.
Shows exactly what's being captured, processed, and sent.
"""

import time
import signal
import sys
import numpy as np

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


class DebugWLEDServer:
    """Debug version with verbose logging."""
    
    def __init__(self):
        self.running = False
        self.packet_count = 0
        self.silent_count = 0
        self.audio_count = 0
        
        # Setup processor chain
        self.chain = ProcessorChain()
        self.chain.add_processor(SilenceDetector(threshold=0.001))
        self.chain.add_processor(StatisticsProcessor())
        self.chain.add_processor(FFTTransform(window_type='flattop', zero_pad=True))
        self.chain.add_processor(BeatDetector())
        self.chain.add_processor(Bucketizer(
            num_buckets=16,
            min_freq=40.0,
            max_freq=10000.0,
            distribution='logarithmic',
            scaling='sqrt'
        ))
        self.chain.add_processor(AutoGainControl(auto_mode=True))
        
        # Setup network
        self.network = NetworkManager(
            send_mode=SendMode.BROADCAST_LAN,
            sr_port=11988
        )
        
        # Setup audio capture
        self.audio = None
    
    def on_audio(self, samples):
        """Process each audio block."""
        self.audio_count += 1
        
        # Show raw audio stats
        rms = np.sqrt(np.mean(samples**2))
        max_amp = np.max(np.abs(samples))
        
        if self.audio_count % 20 == 0:  # Every ~0.4 seconds
            print(f"\n{'='*60}")
            print(f"Audio Block #{self.audio_count}")
            print(f"  Raw RMS: {rms:.6f}, Max: {max_amp:.6f}")
        
        # Create audio data
        audio_data = AudioData(samples=samples, sample_rate=44100)
        
        # Process through chain
        result = self.chain.process(audio_data)
        
        if result is None:
            self.silent_count += 1
            if self.audio_count % 20 == 0:
                print(f"  Status: SILENT (below threshold)")
                print(f"  Silent blocks: {self.silent_count}/{self.audio_count}")
        else:
            # Got audio!
            if self.audio_count % 20 == 0:
                print(f"  Status: AUDIO DETECTED ✓")
                print(f"  FFT Bins (0-255):")
                bins_str = ", ".join([f"{int(b):3d}" for b in result.buckets[:8]])
                print(f"    First 8: [{bins_str}]")
                bins_str = ", ".join([f"{int(b):3d}" for b in result.buckets[8:]])
                print(f"    Last  8: [{bins_str}]")
                print(f"  Peak Frequency: {result.peak_frequency:.1f} Hz")
                print(f"  Beat Detected: {result.is_beat}")
            
            # Create and send packet
            packet = WLEDPacket.from_audio_data(result, self.packet_count)
            self.network.send_packet(packet)
            self.packet_count += 1
            
            if self.audio_count % 20 == 0:
                print(f"  Packet #{self.packet_count} sent to WLED")
    
    def start(self):
        """Start the debug server."""
        print("="*60)
        print("WLED Audio Server - DEBUG MODE")
        print("="*60)
        
        # Start network
        self.network.start()
        print()
        
        # List audio devices
        print("Available audio devices:")
        AudioCapture.list_devices()
        print()
        
        device_name = input("Enter device name (or press Enter for 'BlackHole 2ch'): ").strip()
        if not device_name:
            device_name = "BlackHole 2ch"
        
        print(f"\nStarting capture from: {device_name}")
        print("Play some audio now...\n")
        
        # Start audio
        self.audio = AudioCapture(
            device_name=device_name,
            sample_rate=44100,
            blocksize=2048,
            channels=2,
            callback=self.on_audio
        )
        self.audio.start()
        self.running = True
        
        print("="*60)
        print("Server running - watch for packet output above")
        print("Press Ctrl+C to stop")
        print("="*60)
    
    def stop(self):
        """Stop the server."""
        print("\n\nStopping...")
        self.running = False
        if self.audio:
            self.audio.stop()
        self.network.stop()
        
        print(f"\nStatistics:")
        print(f"  Audio blocks processed: {self.audio_count}")
        print(f"  Silent blocks: {self.silent_count}")
        print(f"  Packets sent: {self.packet_count}")
        print(f"  Silence rate: {self.silent_count/max(1,self.audio_count)*100:.1f}%")


def main():
    """Run debug server."""
    server = DebugWLEDServer()
    
    def signal_handler(sig, frame):
        server.stop()
        sys.exit(0)
    
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)
    
    server.start()
    
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        server.stop()


if __name__ == "__main__":
    main()
