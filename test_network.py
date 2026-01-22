#!/usr/bin/env python3
"""
Quick network test to verify UDP connectivity to WLED device.
"""

import socket
import struct
import time

# Your network configuration
ESP_IP = "10.219.8.138"
LAPTOP_IP = "10.219.8.182"
BROADCAST_IP = "10.219.8.255"
PORT = 11988

def create_test_packet():
    """Create a minimal WLED audio sync packet."""
    # Header: "00002\0" (6 bytes)
    header = b'00002\x00'
    
    # Minimal data (38 bytes) to complete the 44-byte packet
    data = struct.pack('<HffBB', 0, 0.0, 0.0, 0, 0)  # 12 bytes
    data += b'\x00' * 16  # 16 bytes for FFT bins
    data += struct.pack('<Hff', 0, 0.0, 0.0)  # 10 bytes
    
    return header + data

def test_direct_send():
    """Test sending directly to the ESP device IP."""
    print(f"\n{'='*60}")
    print(f"Test 1: Direct send to {ESP_IP}:{PORT}")
    print(f"{'='*60}")
    
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEPORT, 1)
        except AttributeError:
            pass
        
        sock.bind(('0.0.0.0', 0))
        
        packet = create_test_packet()
        print(f"Sending {len(packet)} bytes to {ESP_IP}:{PORT}...")
        sock.sendto(packet, (ESP_IP, PORT))
        print("✓ Packet sent successfully (direct)")
        
        sock.close()
        return True
    except Exception as e:
        print(f"✗ Error: {e}")
        return False

def test_broadcast_send():
    """Test sending to broadcast address."""
    print(f"\n{'='*60}")
    print(f"Test 2: Broadcast send to {BROADCAST_IP}:{PORT}")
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
        
        packet = create_test_packet()
        print(f"Sending {len(packet)} bytes to {BROADCAST_IP}:{PORT}...")
        sock.sendto(packet, (BROADCAST_IP, PORT))
        print("✓ Packet sent successfully (broadcast)")
        
        sock.close()
        return True
    except Exception as e:
        print(f"✗ Error: {e}")
        return False

def main():
    """Run network tests."""
    print("\nWLED Network Connectivity Test")
    print(f"Laptop IP: {LAPTOP_IP}")
    print(f"ESP Device IP: {ESP_IP}")
    print(f"Broadcast IP: {BROADCAST_IP}")
    
    # Test direct send
    direct_ok = test_direct_send()
    time.sleep(0.5)
    
    # Test broadcast send
    broadcast_ok = test_broadcast_send()
    
    # Summary
    print(f"\n{'='*60}")
    print("Summary:")
    print(f"{'='*60}")
    print(f"Direct send:     {'✓ PASS' if direct_ok else '✗ FAIL'}")
    print(f"Broadcast send:  {'✓ PASS' if broadcast_ok else '✗ FAIL'}")
    print()
    
    if direct_ok or broadcast_ok:
        print("✓ At least one method works! Your WLED device should receive packets.")
        print("\nRecommendation: Use TARGET_LIST mode with the specific IP for best reliability:")
        print(f"  config['send_mode'] = 'TARGET_LIST'")
        print(f"  config['target_ips'] = ['{ESP_IP}']")
    else:
        print("✗ Both methods failed. Check:")
        print("  1. WLED device is powered on and connected to WiFi")
        print("  2. Audio Reactive is enabled in WLED settings")
        print("  3. Sync mode is set to 'Receive' in WLED")
        print("  4. Both devices are on the same network")
        print("  5. Firewall is not blocking UDP port 11988")

if __name__ == "__main__":
    main()
