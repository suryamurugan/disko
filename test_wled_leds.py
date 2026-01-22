#!/usr/bin/env python3
"""
Test WLED LED response with fake audio data.

Sends various test patterns to verify WLED is receiving and responding.
"""

import socket
import struct
import time
import numpy as np

ESP_IP = "10.219.8.138"
BROADCAST_IP = "10.219.8.255"
PORT = 11988


def create_wled_packet(
    sample_raw: float,
    fft_bins: list,
    frame_counter: int
) -> bytes:
    """Create a properly formatted WLED v2 packet."""
    # Header: "00002\0" (6 bytes)
    header = b'00002\x00'
    
    # Pressure (2 bytes, uint16) - calculate from sample
    pressure_value = int(np.sqrt(sample_raw * 16.0) * 256)
    pressure_bytes = struct.pack('<H', pressure_value & 0xFFFF)
    
    # Sample raw (4 bytes, float)
    sample_raw_bytes = struct.pack('<f', sample_raw)
    
    # Sample smoothed (4 bytes, float)
    sample_smth_bytes = struct.pack('<f', sample_raw)
    
    # Sample peak (1 byte, uint8) - 0 or 1 for beat
    sample_peak_bytes = struct.pack('<B', 0)
    
    # Frame counter (1 byte, uint8)
    frame_counter_bytes = struct.pack('<B', frame_counter % 256)
    
    # FFT bins (16 bytes, uint8 each)
    fft_bins_array = np.array(fft_bins, dtype=np.uint8)
    fft_bins_bytes = fft_bins_array.tobytes()
    
    # Zero crossings (2 bytes, uint16)
    zero_crossings_bytes = struct.pack('<H', 100)
    
    # FFT magnitude (4 bytes, float)
    fft_magnitude = float(max(fft_bins) * 16.0)
    fft_magnitude_bytes = struct.pack('<f', fft_magnitude)
    
    # FFT major peak (4 bytes, float) - dominant frequency in Hz
    fft_major_peak_bytes = struct.pack('<f', 1000.0)
    
    packet = (
        header +
        pressure_bytes +
        sample_raw_bytes +
        sample_smth_bytes +
        sample_peak_bytes +
        frame_counter_bytes +
        fft_bins_bytes +
        zero_crossings_bytes +
        fft_magnitude_bytes +
        fft_major_peak_bytes
    )
    
    assert len(packet) == 44, f"Packet size is {len(packet)}, expected 44"
    return packet


def send_test_packets(test_name: str, packets_data: list, duration: float = 3.0):
    """Send a series of test packets."""
    print(f"\n{'='*60}")
    print(f"Test: {test_name}")
    print(f"{'='*60}")
    
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEPORT, 1)
        except AttributeError:
            pass
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        sock.bind(('0.0.0.0', 0))
        
        start_time = time.time()
        frame = 0
        packets_sent = 0
        
        print(f"Sending packets for {duration} seconds...")
        print("Watch your WLED device - LEDs should respond!")
        
        while time.time() - start_time < duration:
            # Get packet data for current frame
            packet_data = packets_data[frame % len(packets_data)]
            sample_raw, fft_bins = packet_data
            
            # Create and send packet
            packet = create_wled_packet(sample_raw, fft_bins, frame)
            sock.sendto(packet, (BROADCAST_IP, PORT))
            
            packets_sent += 1
            frame += 1
            
            # WLED expects ~50 packets per second for smooth operation
            time.sleep(0.020)  # 20ms = 50Hz
        
        print(f"✓ Sent {packets_sent} packets successfully")
        sock.close()
        return True
        
    except Exception as e:
        print(f"✗ Error: {e}")
        return False


def test_1_silence():
    """Test 1: Send silence (all zeros) - LEDs should be off/minimal."""
    packets_data = [
        (0.0, [0] * 16)  # Silent
    ]
    return send_test_packets("Silence (LEDs should be dark)", packets_data, 2.0)


def test_2_constant_tone():
    """Test 2: Constant medium level - LEDs should glow steadily."""
    packets_data = [
        (128.0, [128] * 16)  # Medium level across all frequencies
    ]
    return send_test_packets("Constant Medium Tone (LEDs should glow)", packets_data, 3.0)


def test_3_bass_heavy():
    """Test 3: Bass-heavy signal - Low frequency bins high."""
    fft_bins = [200, 180, 160, 140, 100, 80, 60, 40, 30, 20, 15, 10, 5, 5, 5, 5]
    packets_data = [
        (150.0, fft_bins)
    ]
    return send_test_packets("Bass Heavy (Low frequencies)", packets_data, 3.0)


def test_4_treble_heavy():
    """Test 4: Treble-heavy signal - High frequency bins high."""
    fft_bins = [5, 5, 5, 5, 10, 15, 20, 30, 40, 60, 80, 100, 140, 160, 180, 200]
    packets_data = [
        (150.0, fft_bins)
    ]
    return send_test_packets("Treble Heavy (High frequencies)", packets_data, 3.0)


def test_5_pulsing():
    """Test 5: Pulsing pattern - LEDs should pulse on/off."""
    packets_data = [
        (200.0, [200] * 16),  # Loud
        (200.0, [200] * 16),
        (200.0, [200] * 16),
        (200.0, [200] * 16),
        (200.0, [200] * 16),
        (10.0, [10] * 16),    # Quiet
        (10.0, [10] * 16),
        (10.0, [10] * 16),
        (10.0, [10] * 16),
        (10.0, [10] * 16),
    ]
    return send_test_packets("Pulsing Pattern (Should pulse)", packets_data, 5.0)


def test_6_full_blast():
    """Test 6: Maximum values - LEDs should be at full brightness."""
    packets_data = [
        (255.0, [255] * 16)  # Maximum everything
    ]
    return send_test_packets("Full Blast (Maximum brightness)", packets_data, 3.0)


def test_7_frequency_sweep():
    """Test 7: Sweep across frequencies."""
    packets_data = []
    for i in range(16):
        fft_bins = [0] * 16
        fft_bins[i] = 200
        packets_data.append((150.0, fft_bins))
    
    return send_test_packets("Frequency Sweep (Moving peak)", packets_data, 5.0)


def main():
    """Run all WLED LED tests."""
    print("\n" + "="*60)
    print("WLED LED Response Test")
    print("="*60)
    print(f"\nTarget: {ESP_IP}")
    print(f"Broadcast: {BROADCAST_IP}:{PORT}")
    print("\nMake sure:")
    print("  1. WLED is on and connected")
    print("  2. UDP Sound Sync is enabled (Receive mode v2)")
    print("  3. A sound reactive effect is selected")
    print("  4. LEDs are visible")
    print("\n" + "="*60)
    
    input("\nPress ENTER to start tests...")
    
    # Run tests
    tests = [
        ("Silence", test_1_silence),
        ("Constant Tone", test_2_constant_tone),
        ("Bass Heavy", test_3_bass_heavy),
        ("Treble Heavy", test_4_treble_heavy),
        ("Pulsing Pattern", test_5_pulsing),
        ("Full Blast", test_6_full_blast),
        ("Frequency Sweep", test_7_frequency_sweep),
    ]
    
    results = []
    for name, test_func in tests:
        result = test_func()
        results.append((name, result))
        time.sleep(1)  # Pause between tests
    
    # Summary
    print(f"\n{'='*60}")
    print("Test Summary:")
    print(f"{'='*60}")
    for name, result in results:
        status = "✓ PASS" if result else "✗ FAIL"
        print(f"{name:30s} {status}")
    
    print("\n" + "="*60)
    if all(r[1] for r in results):
        print("✓ All packets sent successfully!")
        print("\nIf LEDs didn't respond, check:")
        print("  1. WLED effect is sound-reactive (try 'GEQ' or 'Gravimeter')")
        print("  2. Volume/Gain settings in WLED audio settings")
        print("  3. WLED logs for any error messages")
    else:
        print("✗ Some tests failed to send packets")
        print("Check network connectivity")


if __name__ == "__main__":
    main()
