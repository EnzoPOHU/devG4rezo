"""
Client module for G4Rezo Chat Application
Handles client-side connection and communication
"""

import socket
import threading
from typing import Optional, Callable
from protocol import Protocol, MessageType, ErrorCode


class ChatClient:
    """Chat client for G4Rezo application"""
    
    def __init__(self, host: str = 'localhost', port: int = 5000):
        self.host = host
        self.port = port
        self.socket: Optional[socket.socket] = None
        self.pseudo: Optional[str] = None
        self.current_room: Optional[str] = None
        self.connected = False
        self.running = False
        self._receive_thread: Optional[threading.Thread] = None
        self._message_handlers: dict = {}
        
    def connect(self, pseudo: str) -> bool:
        """
        Connect to server with given pseudo
        
        Args:
            pseudo: The username to use
            
        Returns:
            True if connection successful, False otherwise
        """
        # Validate pseudo first
        if not Protocol.validate_pseudo(pseudo):
            print(f"Erreur: Pseudo invalide. Doit contenir {Protocol.MIN_PSEUDO_LENGTH}-{Protocol.MAX_PSEUDO_LENGTH} caractères alphanumériques.")
            return False
        
        try:
            self.socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.socket.connect((self.host, self.port))
            
            # Send CONNECT message
            connect_msg = Protocol.build_connect(pseudo)
            self.socket.sendall(connect_msg)
            
            # Wait for ACK_CONNECT
            response = self._receive_message()
            if response is None:
                print("Erreur: Pas de réponse du serveur")
                self._cleanup()
                return False
            
            msg_type, payload = response
            
            if msg_type == MessageType.ACK_CONNECT:
                status, message = Protocol.parse_ack_connect(payload)
                if status == 0:  # Success
                    self.pseudo = pseudo
                    self.connected = True
                    print(f"Connecté en tant que '{pseudo}'")
                    return True
                else:
                    print(f"Connexion refusée: {message}")
                    self._cleanup()
                    return False
                    
            elif msg_type == MessageType.ERROR:
                error_code, message = Protocol.parse_error(payload)
                print(f"Erreur ({error_code.name}): {message}")
                self._cleanup()
                return False
                
            else:
                print(f"Réponse inattendue du serveur: {msg_type}")
                self._cleanup()
                return False
                
        except ConnectionRefusedError:
            print(f"Erreur: Impossible de se connecter à {self.host}:{self.port}")
            self._cleanup()
            return False
        except Exception as e:
            print(f"Erreur de connexion: {e}")
            self._cleanup()
            return False
    
    def _receive_message(self) -> Optional[tuple]:
        """
        Receive and decode a single message from server
        
        Returns:
            Tuple of (MessageType, payload_bytes) or None on error
        """
        try:
            # Read header (6 bytes)
            header = self._recv_exact(Protocol.HEADER_SIZE)
            if not header:
                return None
            
            payload_size, msg_type = Protocol.decode_header(header)
            
            # Read payload
            if payload_size > 0:
                payload = self._recv_exact(payload_size)
                if not payload:
                    return None
            else:
                payload = b''
            
            return msg_type, payload
            
        except Exception as e:
            print(f"Erreur de réception: {e}")
            return None
    
    def _recv_exact(self, size: int) -> Optional[bytes]:
        """Receive exact number of bytes from socket"""
        data = b''
        while len(data) < size:
            try:
                chunk = self.socket.recv(size - len(data))
                if not chunk:
                    return None
                data += chunk
            except socket.error:
                return None
        return data
    
    def _cleanup(self):
        """Cleanup connection resources"""
        self.connected = False
        self.pseudo = None
        self.current_room = None
        if self.socket:
            try:
                self.socket.close()
            except:
                pass
            self.socket = None
    
    def disconnect(self):
        """Disconnect from server"""
        if self.connected and self.socket:
            try:
                disconnect_msg = Protocol.encode_message(MessageType.DISCONNECT)
                self.socket.sendall(disconnect_msg)
            except:
                pass
        self.running = False
        self._cleanup()
        print("Déconnecté du serveur")
    
    def get_pseudo(self) -> Optional[str]:
        """Get current pseudo"""
        return self.pseudo
    
    def is_connected(self) -> bool:
        """Check if client is connected"""
        return self.connected


def get_pseudo_from_user() -> str:
    """
    Interactive function to get pseudo from user
    
    Returns:
        Valid pseudo string
    """
    while True:
        pseudo = input("Entrez votre pseudo: ").strip()
        if Protocol.validate_pseudo(pseudo):
            return pseudo
        else:
            print(f"Pseudo invalide. Utilisez {Protocol.MIN_PSEUDO_LENGTH}-{Protocol.MAX_PSEUDO_LENGTH} caractères alphanumériques.")


if __name__ == "__main__":
    # Simple test
    client = ChatClient()
    pseudo = get_pseudo_from_user()
    if client.connect(pseudo):
        print(f"Bienvenue {client.get_pseudo()}!")
        client.disconnect()
