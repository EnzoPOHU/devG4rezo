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
    
    def get_current_room(self) -> Optional[str]:
        """Get current room name"""
        return self.current_room

    def join_room(self, room_name: str) -> bool:
        """
        Join a chat room
        
        Args:
            room_name: Name of the room to join
            
        Returns:
            True if joined successfully, False otherwise
        """
        if not self.connected:
            print("Erreur: Non connecté au serveur")
            return False
        
        if not Protocol.validate_room_name(room_name):
            print(f"Erreur: Nom de room invalide. Max {Protocol.MAX_ROOM_LENGTH} caractères alphanumériques ou underscore.")
            return False
        
        try:
            join_msg = Protocol.build_join_room(room_name)
            self.socket.sendall(join_msg)
            
            response = self._receive_message()
            if response is None:
                print("Erreur: Pas de réponse du serveur")
                return False
            
            msg_type, payload = response
            
            if msg_type == MessageType.ACK_JOIN:
                status, message = Protocol.parse_ack_join(payload)
                if status == 0:  # Success
                    self.current_room = room_name
                    print(f"Vous avez rejoint la room '{room_name}'")
                    return True
                else:
                    print(f"Impossible de rejoindre la room: {message}")
                    return False
                    
            elif msg_type == MessageType.ERROR:
                error_code, message = Protocol.parse_error(payload)
                print(f"Erreur ({error_code.name}): {message}")
                return False
                
            else:
                print(f"Réponse inattendue: {msg_type}")
                return False
                
        except Exception as e:
            print(f"Erreur lors de la connexion à la room: {e}")
            return False
    
    def leave_room(self) -> bool:
        """
        Leave current room
        
        Returns:
            True if left successfully, False otherwise
        """
        if not self.connected:
            print("Erreur: Non connecté au serveur")
            return False
        
        if not self.current_room:
            print("Erreur: Vous n'êtes dans aucune room")
            return False
        
        try:
            leave_msg = Protocol.build_leave_room(self.current_room)
            self.socket.sendall(leave_msg)
            
            response = self._receive_message()
            if response is None:
                print("Erreur: Pas de réponse du serveur")
                return False
            
            msg_type, payload = response
            
            if msg_type == MessageType.ACK_LEAVE:
                old_room = self.current_room
                self.current_room = None
                print(f"Vous avez quitté la room '{old_room}'")
                return True
            else:
                print(f"Réponse inattendue: {msg_type}")
                return False
                
        except Exception as e:
            print(f"Erreur lors de la déconnexion de la room: {e}")
            return False
    
    def list_rooms(self) -> Optional[list]:
        """
        Get list of available rooms
        
        Returns:
            List of room names or None on error
        """
        if not self.connected:
            print("Erreur: Non connecté au serveur")
            return None
        
        try:
            list_msg = Protocol.build_list_rooms()
            self.socket.sendall(list_msg)
            
            response = self._receive_message()
            if response is None:
                print("Erreur: Pas de réponse du serveur")
                return None
            
            msg_type, payload = response
            
            if msg_type == MessageType.ROOM_LIST:
                rooms = Protocol.parse_room_list(payload)
                return rooms
            else:
                print(f"Réponse inattendue: {msg_type}")
                return None
                
        except Exception as e:
            print(f"Erreur lors de la récupération des rooms: {e}")
            return None

    def send_message(self, message: str) -> bool:
        """
        Send a message to current room
        
        Args:
            message: The message to send
            
        Returns:
            True if sent successfully, False otherwise
        """
        if not self.connected:
            print("Erreur: Non connecté au serveur")
            return False
        
        if not self.current_room:
            print("Erreur: Vous devez rejoindre une room d'abord")
            return False
        
        if not message:
            print("Erreur: Message vide")
            return False
        
        try:
            msg = Protocol.build_msg_room(message)
            self.socket.sendall(msg)
            return True
        except Exception as e:
            print(f"Erreur lors de l'envoi du message: {e}")
            return False
    
    def send_private_message(self, target: str, message: str) -> bool:
        """
        Send a private message to specific user
        
        Args:
            target: Username of the recipient
            message: The message to send
            
        Returns:
            True if sent successfully, False otherwise
        """
        if not self.connected:
            print("Erreur: Non connecté au serveur")
            return False
        
        if not message:
            print("Erreur: Message vide")
            return False
        
        if not target:
            print("Erreur: Destinataire non spécifié")
            return False
        
        try:
            msg = Protocol.build_msg_private(target, message)
            self.socket.sendall(msg)
            return True
        except Exception as e:
            print(f"Erreur lors de l'envoi du message privé: {e}")
            return False
    
    def request_p2p(self, target_pseudo: str) -> bool:
        """
        Request a P2P connection with another user
        
        Args:
            target_pseudo: The pseudo of the user to connect with
            
        Returns:
            True if request sent successfully, False otherwise
        """
        if not self.connected:
            print("Erreur: Non connecté au serveur")
            return False
        
        try:
            request_msg = Protocol.build_p2p_request(target_pseudo)
            self._send(request_msg)
            print(f"Demande de connexion P2P envoyée à {target_pseudo}")
            return True
        except Exception as e:
            print(f"Erreur lors de la demande P2P: {e}")
            return False
    
    def accept_p2p(self, requester_pseudo: str) -> bool:
        """
        Accept a P2P connection request
        
        Args:
            requester_pseudo: The pseudo of the user who requested P2P
            
        Returns:
            True if acceptance sent successfully, False otherwise
        """
        if not self.connected:
            return False
        
        try:
            accept_msg = Protocol.build_p2p_accept(requester_pseudo)
            self._send(accept_msg)
            return True
        except Exception as e:
            print(f"Erreur lors de l'acceptation P2P: {e}")
            return False
    
    def refuse_p2p(self, requester_pseudo: str, reason: str = '') -> bool:
        """
        Refuse a P2P connection request
        
        Args:
            requester_pseudo: The pseudo of the user who requested P2P
            reason: Optional reason for refusal
            
        Returns:
            True if refusal sent successfully, False otherwise
        """
        if not self.connected:
            return False
        
        try:
            refuse_msg = Protocol.build_p2p_refuse(requester_pseudo, reason)
            self._send(refuse_msg)
            return True
        except Exception as e:
            print(f"Erreur lors du refus P2P: {e}")
            return False
    
    def start_receiving(self, on_message: callable = None, on_private: callable = None):
        """
        Start background thread to receive messages
        
        Args:
            on_message: Callback for room messages (sender, message)
            on_private: Callback for private messages (sender, message)
        """
        if self._receive_thread and self._receive_thread.is_alive():
            return
        
        self.running = True
        self._message_handlers['room'] = on_message
        self._message_handlers['private'] = on_private
        
        self._receive_thread = threading.Thread(target=self._receive_loop, daemon=True)
        self._receive_thread.start()
    
    def stop_receiving(self):
        """Stop the receiving thread"""
        self.running = False
    
    def _receive_loop(self):
        """Background loop for receiving messages"""
        while self.running and self.connected:
            msg = self._receive_message()
            if msg is None:
                if self.running:
                    print("\nConnexion perdue avec le serveur")
                break
            
            msg_type, payload = msg
            
            try:
                if msg_type == MessageType.RECV_MSG:
                    sender, message = Protocol.parse_recv_msg(payload)
                    if self._message_handlers.get('room'):
                        self._message_handlers['room'](sender, message)
                    else:
                        print(f"\n[{sender}]: {message}")
                
                elif msg_type == MessageType.RECV_PRIVATE:
                    sender, message = Protocol.parse_recv_private(payload)
                    if self._message_handlers.get('private'):
                        self._message_handlers['private'](sender, message)
                    else:
                        print(f"\n[MP de {sender}]: {message}")
                
                elif msg_type == MessageType.USER_JOINED:
                    user, room = Protocol.parse_user_joined(payload)
                    if self._message_handlers.get('user_joined'):
                        self._message_handlers['user_joined'](user, room)
                    else:
                        print(f"\n*** {user} a rejoint le salon {room} ***")
                
                elif msg_type == MessageType.USER_LEFT:
                    user, room = Protocol.parse_user_left(payload)
                    if self._message_handlers.get('user_left'):
                        self._message_handlers['user_left'](user, room)
                    else:
                        print(f"\n*** {user} a quitté le salon {room} ***")
                
                elif msg_type == MessageType.KICKED:
                    reason = Protocol.parse_kicked(payload)
                    if self._message_handlers.get('kicked'):
                        self._message_handlers['kicked'](reason)
                    else:
                        print(f"\n*** Vous avez été expulsé: {reason} ***")
                    self.connected = False
                    break
                
                elif msg_type == MessageType.BROADCAST:
                    sender, message = Protocol.parse_broadcast(payload)
                    if self._message_handlers.get('broadcast'):
                        self._message_handlers['broadcast'](sender, message)
                    else:
                        print(f"\n[📢 {sender}]: {message}")
                
                elif msg_type == MessageType.P2P_REQUEST:
                    requester = Protocol.parse_p2p_request(payload)
                    if self._message_handlers.get('p2p_request'):
                        self._message_handlers['p2p_request'](requester)
                    else:
                        print(f"\n*** {requester} souhaite établir une connexion P2P ***")
                        print("  Utilisez accept_p2p() ou refuse_p2p() pour répondre")
                
                elif msg_type == MessageType.P2P_INFO:
                    pseudo, ip, port = Protocol.parse_p2p_info(payload)
                    if self._message_handlers.get('p2p_info'):
                        self._message_handlers['p2p_info'](pseudo, ip, port)
                    else:
                        print(f"\n*** Connexion P2P avec {pseudo} établie ***")
                        print(f"    Adresse: {ip}:{port}")
                
                elif msg_type == MessageType.P2P_REFUSE:
                    refuser, reason = Protocol.parse_p2p_refuse(payload)
                    if self._message_handlers.get('p2p_refuse'):
                        self._message_handlers['p2p_refuse'](refuser, reason)
                    else:
                        print(f"\n*** {refuser} a refusé la connexion P2P: {reason} ***")
                
                elif msg_type == MessageType.ERROR:
                    error_code, message = Protocol.parse_error(payload)
                    print(f"\nErreur: {message}")
                    
            except Exception as e:
                print(f"\nErreur lors du traitement du message: {e}")


def get_room_from_user() -> str:
    """
    Interactive function to get room name from user
    
    Returns:
        Valid room name string
    """
    while True:
        room = input("Entrez le nom de la room: ").strip()
        if Protocol.validate_room_name(room):
            return room
        else:
            print(f"Nom de room invalide. Max {Protocol.MAX_ROOM_LENGTH} caractères alphanumériques ou underscore.")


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
        
        # Join a room
        room = get_room_from_user()
        if client.join_room(room):
            print(f"Vous êtes dans la room '{client.get_current_room()}'")
        
        client.disconnect()
