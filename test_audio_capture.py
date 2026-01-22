#!/usr/bin/env python3
"""
Test if audio is being captured from the device.
"""

import numpy as np
from audio_capture import AudioCapture
import time

def test_audio():
    """Test audio capture and show levels."""
    print("="*60)
    print("Audio Capture Test")
    print("="*60)
    
    # List devices first
    print("\nAvailable devices:")
    AudioCapture.list_devices()
    
    print("\n" + "="*60)
    device_name = input("\nEnter device name (or press Enter for 'BlackHole 2ch'): ").strip()
    if not device_name:
        device_name = "BlackHole 2ch"
    
    print(f"\nTesting audio from: {device_name}")
    print("Play some audio now...\n")
    
    packet_count = 0
    
    def on_audio(samples):
        nonlocal packet_count
        packet_count += 1
        
        # Calculate audio levels
        rms = np.sqrt(np.mean(samples**2))
        max_amp = np.max(np.abs(samples))
        
        # Show every 10th packet
        if packet_count % 10 == 0:
            # Visual bar
            bar_length = int(rms * 100)
            bar = "█" * min(bar_length, 50)
            
            print(f"[{packet_count:4d}] RMS: {rms:.4f} Max: {max_amp:.4f} {bar}")
            
            if max_amp < 0.001:
                print("       ⚠️  Very quiet or no audio detected!")
    
    try:
        with AudioCapture(
            device_name=device_name,
            sample_rate=44100,
            blocksize=2048,
            callback=on_audio
        ) as capture:
            print("Listening for 10 seconds...")
            time.sleep(10)
            
        print(f"\n✓ Captured {packet_count} audio packets")
        
        if packet_count == 0:
            print("✗ No audio received - check device selection")
        elif packet_count > 0:
            print("✓ Audio capture is working!")
            
    except Exception as e:
        print(f"✗ Error: {e}")

if __name__ == "__main__":
    test_audio()
