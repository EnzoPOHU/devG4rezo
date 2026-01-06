"""
Admin Dashboard for G4Rezo Chat Server
Story #09 - Dashboard admin avec tous les clients connectés
"""

import socket
import threading
import time
from dataclasses import dataclass
from typing import Optional, Dict, List
from datetime import datetime
from protocol import Protocol, MessageType, ErrorCode, BroadcastType


@dataclass
class AdminSession:
    """Admin session information"""
    socket: socket.socket
    authenticated: bool = False
    connected_at: datetime = None
    
    def __post_init__(self):
        if self.connected_at is None:
            self.connected_at = datetime.now()


class AdminClient:
    """Admin client to connect to server and get statistics"""
    
    def __init__(self, host: str = 'localhost', port: int = 5000):
        self.host = host
        self.port = port
        self.socket: Optional[socket.socket] = None
        self.authenticated = False
    
    def connect(self) -> bool:
        """Connect to the server"""
        try:
            self.socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.socket.connect((self.host, self.port))
            return True
        except Exception as e:
            print(f"Connection failed: {e}")
            return False
    
    def authenticate(self, admin_token: str) -> bool:
        """Authenticate as admin"""
        if not self.socket:
            return False
        
        try:
            auth_msg = Protocol.build_admin_auth(admin_token)
            self.socket.sendall(auth_msg)
            
            # Wait for response
            response = self._receive_message()
            if response:
                msg_type, payload = response
                if msg_type == MessageType.ACK_CONNECT:
                    self.authenticated = True
                    return True
                elif msg_type == MessageType.ERROR:
                    error_code, message = Protocol.parse_error(payload)
                    print(f"Authentication failed: {message}")
                    return False
            return False
        except Exception as e:
            print(f"Authentication error: {e}")
            return False
    
    def get_client_list(self) -> List[Dict]:
        """Get list of all connected clients"""
        if not self.socket or not self.authenticated:
            return []
        
        try:
            # Send ADMIN_LIST request
            list_msg = Protocol.build_admin_list()
            self.socket.sendall(list_msg)
            
            # Wait for response
            response = self._receive_message()
            if response:
                msg_type, payload = response
                if msg_type == MessageType.ADMIN_INFO:
                    return Protocol.parse_admin_info(payload)
            return []
        except Exception as e:
            print(f"Error getting client list: {e}")
            return []
    
    def kick_user(self, pseudo: str, reason: str = '') -> bool:
        """Kick a user from the server"""
        if not self.socket or not self.authenticated:
            return False
        
        try:
            kick_msg = Protocol.build_admin_kick(pseudo, reason)
            self.socket.sendall(kick_msg)
            
            # Wait for response
            response = self._receive_message()
            if response:
                msg_type, payload = response
                if msg_type == MessageType.ACK_CONNECT:
                    return True
                elif msg_type == MessageType.ERROR:
                    error_code, message = Protocol.parse_error(payload)
                    print(f"Kick failed: {message}")
                    return False
            return False
        except Exception as e:
            print(f"Error kicking user: {e}")
            return False
    
    def broadcast_all(self, message: str) -> bool:
        """Broadcast message to all connected clients"""
        return self._broadcast(BroadcastType.ALL, message, '')
    
    def broadcast_room(self, room_name: str, message: str) -> bool:
        """Broadcast message to a specific room"""
        return self._broadcast(BroadcastType.ROOM, message, room_name)
    
    def broadcast_private(self, pseudo: str, message: str) -> bool:
        """Send message to a specific user"""
        return self._broadcast(BroadcastType.PRIVATE, message, pseudo)
    
    def _broadcast(self, broadcast_type, message: str, target: str) -> bool:
        """Internal broadcast method"""
        if not self.socket or not self.authenticated:
            return False
        
        try:
            broadcast_msg = Protocol.build_admin_broadcast(broadcast_type, message, target)
            self.socket.sendall(broadcast_msg)
            
            # Wait for response
            response = self._receive_message()
            if response:
                msg_type, payload = response
                if msg_type == MessageType.ACK_CONNECT:
                    return True
                elif msg_type == MessageType.ERROR:
                    error_code, msg = Protocol.parse_error(payload)
                    print(f"Broadcast failed: {msg}")
                    return False
            return False
        except Exception as e:
            print(f"Error broadcasting: {e}")
            return False
    
    def _receive_message(self):
        """Receive and decode a message from server"""
        try:
            header = self._recv_exact(Protocol.HEADER_SIZE)
            if not header:
                return None
            
            payload_size, msg_type = Protocol.decode_header(header)
            
            payload = b''
            if payload_size > 0:
                payload = self._recv_exact(payload_size)
            
            return (MessageType(msg_type), payload)
        except Exception:
            return None
    
    def _recv_exact(self, size: int) -> bytes:
        """Receive exact number of bytes"""
        data = b''
        while len(data) < size:
            chunk = self.socket.recv(size - len(data))
            if not chunk:
                return b''
            data += chunk
        return data
    
    def disconnect(self):
        """Disconnect from server"""
        if self.socket:
            try:
                self.socket.close()
            except:
                pass
            self.socket = None
            self.authenticated = False


class AdminDashboard:
    """Admin Dashboard UI for monitoring server"""
    
    def __init__(self, server_host: str = 'localhost', server_port: int = 5000):
        self.host = server_host
        self.port = server_port
        self.client = AdminClient(server_host, server_port)
        self.running = False
        self._refresh_interval = 5  # seconds
    
    def start(self, admin_token: str):
        """Start the admin dashboard"""
        print("\n" + "=" * 60)
        print("    G4Rezo Admin Dashboard")
        print("=" * 60)
        
        # Connect to server
        print(f"\nConnecting to {self.host}:{self.port}...")
        if not self.client.connect():
            print("Failed to connect to server.")
            return
        
        print("Connected. Authenticating...")
        if not self.client.authenticate(admin_token):
            print("Authentication failed.")
            self.client.disconnect()
            return
        
        print("Authentication successful!")
        self.running = True
        
        # Start main loop
        self._main_loop()
    
    def _main_loop(self):
        """Main dashboard loop"""
        while self.running:
            self._clear_screen()
            self._display_header()
            self._display_clients()
            self._display_menu()
            
            # Wait for input with timeout
            try:
                import select
                import sys
                
                # For Windows compatibility
                if sys.platform == 'win32':
                    import msvcrt
                    print("\nPress 'r' to refresh, 'q' to quit...")
                    time.sleep(0.1)
                    if msvcrt.kbhit():
                        key = msvcrt.getch().decode('utf-8', errors='ignore').lower()
                        if key == 'q':
                            self.running = False
                        elif key == 'r':
                            continue
                    time.sleep(self._refresh_interval)
                else:
                    print("\nPress Enter to refresh, 'q' + Enter to quit...")
                    rlist, _, _ = select.select([sys.stdin], [], [], self._refresh_interval)
                    if rlist:
                        cmd = sys.stdin.readline().strip().lower()
                        if cmd == 'q':
                            self.running = False
            except Exception:
                time.sleep(self._refresh_interval)
        
        self.client.disconnect()
        print("\nDashboard closed.")
    
    def _clear_screen(self):
        """Clear terminal screen"""
        import os
        os.system('cls' if os.name == 'nt' else 'clear')
    
    def _display_header(self):
        """Display dashboard header"""
        print("\n" + "=" * 70)
        print(f"    G4Rezo Admin Dashboard | {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        print("=" * 70)
    
    def _display_clients(self):
        """Display connected clients table"""
        clients = self.client.get_client_list()
        
        print(f"\n📊 Connected Clients ({len(clients)})")
        print("-" * 70)
        
        if not clients:
            print("  No clients connected.")
            return
        
        # Header
        print(f"  {'Pseudo':<20} {'Room':<20} {'Connected At':<25}")
        print(f"  {'-'*20} {'-'*20} {'-'*25}")
        
        # Client rows
        for client in clients:
            pseudo = client.get('pseudo', 'Unknown')[:18]
            room = client.get('room', '-')[:18] if client.get('room') else '-'
            connected = client.get('connected_at', '-')[:23]
            print(f"  {pseudo:<20} {room:<20} {connected:<25}")
    
    def _display_menu(self):
        """Display menu options"""
        print("\n" + "-" * 70)
        print("  [R] Refresh    [Q] Quit")


# Add protocol methods for admin commands
# These should be added to protocol.py, but we add wrapper here

def extend_protocol():
    """Extend Protocol class with admin methods if not present"""
    if not hasattr(Protocol, 'build_admin_auth'):
        @staticmethod
        def build_admin_auth(token: str) -> bytes:
            """Build ADMIN_AUTH message"""
            payload = Protocol.encode_string_16(token)
            return Protocol.encode_message(MessageType.ADMIN_AUTH, payload)
        Protocol.build_admin_auth = build_admin_auth
    
    if not hasattr(Protocol, 'build_admin_list'):
        @staticmethod
        def build_admin_list() -> bytes:
            """Build ADMIN_LIST message"""
            return Protocol.encode_message(MessageType.ADMIN_LIST)
        Protocol.build_admin_list = build_admin_list
    
    if not hasattr(Protocol, 'parse_admin_info'):
        @staticmethod
        def parse_admin_info(payload: bytes) -> List[Dict]:
            """Parse ADMIN_INFO payload"""
            clients = []
            offset = 0
            
            # Number of clients (2 bytes)
            if len(payload) < 2:
                return clients
            
            import struct
            count = struct.unpack('>H', payload[0:2])[0]
            offset = 2
            
            for _ in range(count):
                if offset >= len(payload):
                    break
                
                # Pseudo
                pseudo, offset = Protocol.decode_string(payload, offset)
                
                # Room (can be empty)
                room, offset = Protocol.decode_string(payload, offset)
                
                # Connected time (ISO format string)
                connected_at, offset = Protocol.decode_string(payload, offset)
                
                clients.append({
                    'pseudo': pseudo,
                    'room': room if room else None,
                    'connected_at': connected_at
                })
            
            return clients
        Protocol.parse_admin_info = parse_admin_info

# Initialize protocol extensions
extend_protocol()


def main():
    """Main entry point for admin dashboard"""
    import argparse
    
    parser = argparse.ArgumentParser(description='G4Rezo Admin Dashboard')
    parser.add_argument('--host', default='localhost', help='Server host')
    parser.add_argument('--port', type=int, default=5000, help='Server port')
    parser.add_argument('--token', required=True, help='Admin token')
    
    args = parser.parse_args()
    
    dashboard = AdminDashboard(args.host, args.port)
    dashboard.start(args.token)


if __name__ == '__main__':
    main()
