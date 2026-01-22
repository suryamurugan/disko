"""
Network manager for UDP transmission.

Manages sending WLED packets to devices.
"""

import socket
import struct
from typing import List, Optional
from enum import Enum
from wled_packet import WLEDPacket


class SendMode(Enum):
    """Network send modes."""
    BROADCAST_LAN = "broadcast_lan"
    BROADCAST_SUBNET = "broadcast_subnet"
    MULTICAST = "multicast"
    TARGET_LIST = "target_list"


class NetworkManager:
    """
    Manages UDP packet transmission to WLED devices.

    Similar to NetworkManager.cs in Windows version.
    """

    def __init__(
        self,
        send_mode: SendMode = SendMode.BROADCAST_LAN,
        sr_port: int = 11988,
        local_ip: Optional[str] = None,
        subnet_addresses: Optional[List[str]] = None,
        target_ips: Optional[List[str]] = None,
        multicast_group: str = "239.0.0.1"
    ):
        """
        Initialize network manager.

        Args:
            send_mode: How to send packets (broadcast, multicast, etc.)
            sr_port: UDP destination port (default: 11988)
            local_ip: Local IP to bind to (None = auto-detect)
            subnet_addresses: List of subnet broadcast IPs
            target_ips: List of specific WLED device IPs
            multicast_group: Multicast group address
        """
        self.send_mode = send_mode
        self.sr_port = sr_port
        self.local_ip = local_ip or self._get_local_ip()
        self.subnet_addresses = subnet_addresses or []
        self.target_ips = target_ips or []
        self.multicast_group = multicast_group

        self.socket = None
        self.running = False
        self.frame_counter = 0

        # For smoothing
        self.last_sample_smth = 0.0

    def _get_local_ip(self) -> str:
        """
        Auto-detect local IP address.

        Returns:
            Local IP address
        """
        try:
            # Create a socket to determine the local IP
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.connect(("8.8.8.8", 80))
            local_ip = s.getsockname()[0]
            s.close()
            return local_ip
        except Exception:
            return "0.0.0.0"
    
    def _get_broadcast_address(self) -> str:
        """
        Calculate broadcast address for the local subnet.
        Assumes /24 subnet (255.255.255.0) which is most common.
        
        Returns:
            Broadcast address (e.g., '10.219.8.255')
        """
        try:
            # Get the local IP address parts
            parts = self.local_ip.split('.')
            if len(parts) == 4:
                # For /24 subnet, broadcast is x.x.x.255
                broadcast = f"{parts[0]}.{parts[1]}.{parts[2]}.255"
                return broadcast
        except Exception:
            pass
        return "255.255.255.255"

    def start(self):
        """Initialize UDP socket."""
        try:
            self.socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)

            # macOS-specific socket options
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            try:
                # SO_REUSEPORT is important for macOS
                self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEPORT, 1)
            except AttributeError:
                pass  # Not available on all platforms
            
            # Enable broadcast
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)

            # Bind to all interfaces (0.0.0.0) instead of specific IP
            # This prevents "No route to host" errors on macOS
            self.socket.bind(('0.0.0.0', 0))

            # Join multicast group if needed
            if self.send_mode == SendMode.MULTICAST:
                mreq = socket.inet_aton(self.multicast_group) + \
                       socket.inet_aton(self.local_ip)
                self.socket.setsockopt(
                    socket.IPPROTO_IP,
                    socket.IP_ADD_MEMBERSHIP,
                    mreq
                )

            self.running = True
            broadcast_addr = self._get_broadcast_address()
            print(f"Network manager started")
            print(f"  Mode: {self.send_mode.value}")
            print(f"  Port: {self.sr_port}")
            print(f"  Local IP: {self.local_ip}")
            print(f"  Broadcast: {broadcast_addr}")

        except Exception as e:
            raise RuntimeError(f"Failed to start network manager: {e}")

    def stop(self):
        """Close UDP socket."""
        self.running = False
        if self.socket:
            self.socket.close()
            self.socket = None
            print("Network manager stopped")

    def send_packet(self, packet: WLEDPacket):
        """
        Send packet to WLED devices.

        Args:
            packet: WLEDPacket to transmit
        """
        if not self.running or not self.socket:
            return

        # Update frame counter
        packet.frame_counter = self.frame_counter
        self.frame_counter = (self.frame_counter + 1) % 256

        # Apply exponential smoothing to sample_smth
        packet.sample_smth = (
            self.last_sample_smth * 0.75 +
            packet.sample_raw * 0.25
        )
        self.last_sample_smth = packet.sample_smth

        # Serialize packet
        data = packet.serialize()

        # Send based on mode
        try:
            if self.send_mode == SendMode.BROADCAST_LAN:
                # Use calculated broadcast address instead of '<broadcast>'
                broadcast_addr = self._get_broadcast_address()
                self.socket.sendto(data, (broadcast_addr, self.sr_port))

            elif self.send_mode == SendMode.BROADCAST_SUBNET:
                for subnet in self.subnet_addresses:
                    self.socket.sendto(data, (subnet, self.sr_port))

            elif self.send_mode == SendMode.MULTICAST:
                self.socket.sendto(data, (self.multicast_group, self.sr_port))

            elif self.send_mode == SendMode.TARGET_LIST:
                for ip in self.target_ips:
                    self.socket.sendto(data, (ip, self.sr_port))

        except Exception as e:
            print(f"Error sending packet: {e}")

    def __enter__(self):
        """Context manager entry."""
        self.start()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit."""
        self.stop()
