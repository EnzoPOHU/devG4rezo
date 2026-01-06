"""
Server module for G4Rezo Chat Application
Handles multi-client connections and room management
"""

import socket
import threading
import logging
from datetime import datetime
from typing import Dict, Optional, Set, Tuple
from dataclasses import dataclass, field
from protocol import Protocol, MessageType, ErrorCode, BroadcastType

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


@dataclass
class ClientInfo:
    """Information about a connected client"""
    socket: socket.socket
    address: Tuple[str, int]
    pseudo: Optional[str] = None
    room: Optional[str] = None
    is_admin: bool = False
    connected_at: datetime = None
    
    def __post_init__(self):
        if self.connected_at is None:
            self.connected_at = datetime.now()


@dataclass
class Room:
    """Chat room with connected clients"""
    name: str
    clients: Set[str] = field(default_factory=set)  # Set of pseudos


class ChatServer:
    """Multi-client chat server for G4Rezo application"""
    
    # Default admin token - should be configured in production
    ADMIN_TOKEN = "admin_secret_token_2024"
    
    def __init__(self, host: str = '0.0.0.0', port: int = 5000, admin_token: str = None):
        self.host = host
        self.port = port
        self.admin_token = admin_token or self.ADMIN_TOKEN
        self.server_socket: Optional[socket.socket] = None
        self.running = False
        
        # Client management
        self.clients: Dict[str, ClientInfo] = {}  # pseudo -> ClientInfo
        self.client_sockets: Dict[socket.socket, str] = {}  # socket -> pseudo
        self.clients_lock = threading.Lock()
        
        # Room management
        self.rooms: Dict[str, Room] = {}  # room_name -> Room
        self.rooms_lock = threading.Lock()
        
        # P2P request management
        # Maps target_pseudo -> list of requester_pseudos
        self.p2p_requests: Dict[str, Set[str]] = {}
        self.p2p_lock = threading.Lock()
        
        # Default rooms
        self._create_default_rooms()
    
    def _create_default_rooms(self):
        """Create default chat rooms"""
        default_rooms = ['general', 'random', 'tech']
        for room_name in default_rooms:
            self.rooms[room_name] = Room(name=room_name)
        logger.info(f"Created default rooms: {default_rooms}")
    
    def start(self):
        """Start the chat server"""
        try:
            self.server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            self.server_socket.bind((self.host, self.port))
            self.server_socket.listen(5)
            self.running = True
            
            logger.info(f"Server started on {self.host}:{self.port}")
            
            # Accept clients in main thread
            self._accept_clients()
            
        except Exception as e:
            logger.error(f"Failed to start server: {e}")
            self.stop()
    
    def _accept_clients(self):
        """Accept incoming client connections"""
        while self.running:
            try:
                client_socket, address = self.server_socket.accept()
                logger.info(f"New connection from {address}")
                
                # Handle client in separate thread
                client_thread = threading.Thread(
                    target=self._handle_client,
                    args=(client_socket, address),
                    daemon=True
                )
                client_thread.start()
                
            except socket.error as e:
                if self.running:
                    logger.error(f"Accept error: {e}")
    
    def _handle_client(self, client_socket: socket.socket, address: Tuple[str, int]):
        """Handle a single client connection"""
        client_info = ClientInfo(socket=client_socket, address=address)
        
        try:
            # First message must be CONNECT
            msg = self._receive_message(client_socket)
            if msg is None:
                logger.warning(f"No initial message from {address}")
                client_socket.close()
                return
            
            msg_type, payload = msg
            
            if msg_type == MessageType.CONNECT:
                # Parse pseudo and validate
                pseudo = Protocol.parse_connect(payload)
                
                if not Protocol.validate_pseudo(pseudo):
                    error_msg = Protocol.build_error(ErrorCode.INVALID_FORMAT, "Invalid pseudo format")
                    self._send_message(client_socket, error_msg)
                    client_socket.close()
                    return
                
                # Check if pseudo is taken
                with self.clients_lock:
                    if pseudo in self.clients:
                        error_msg = Protocol.build_error(ErrorCode.PSEUDO_TAKEN, f"Pseudo '{pseudo}' is already taken")
                        self._send_message(client_socket, error_msg)
                        client_socket.close()
                        return
                    
                    # Register client
                    client_info.pseudo = pseudo
                    self.clients[pseudo] = client_info
                    self.client_sockets[client_socket] = pseudo
                
                # Send ACK_CONNECT
                ack_msg = Protocol.build_ack_connect(0, f"Welcome {pseudo}!")
                self._send_message(client_socket, ack_msg)
                logger.info(f"Client '{pseudo}' connected from {address}")
                
            elif msg_type == MessageType.ADMIN_AUTH:
                # Handle admin auth
                self._handle_admin_auth(client_socket, client_info, payload)
                if client_info.is_admin:
                    # Register as admin client
                    pseudo = "admin"
                    with self.clients_lock:
                        client_info.pseudo = pseudo
                        self.clients[pseudo] = client_info
                        self.client_sockets[client_socket] = pseudo
                    logger.info(f"Admin connected from {address}")
                else:
                    # Auth failed, already sent error
                    client_socket.close()
                    return
            else:
                logger.warning(f"Expected CONNECT or ADMIN_AUTH, got {msg_type} from {address}")
                error_msg = Protocol.build_error(ErrorCode.INVALID_FORMAT, "Expected CONNECT or ADMIN_AUTH message")
                self._send_message(client_socket, error_msg)
                client_socket.close()
                return
            
            # Main client loop
            self._client_loop(client_socket, client_info)
            
        except Exception as e:
            logger.error(f"Error handling client {address}: {e}")
        finally:
            self._disconnect_client(client_socket)
    
    def _client_loop(self, client_socket: socket.socket, client_info: ClientInfo):
        """Main loop for handling client messages"""
        while self.running:
            msg = self._receive_message(client_socket)
            if msg is None:
                break
            
            msg_type, payload = msg
            
            try:
                if msg_type == MessageType.DISCONNECT:
                    break
                    
                elif msg_type == MessageType.JOIN_ROOM:
                    self._handle_join_room(client_socket, client_info, payload)
                    
                elif msg_type == MessageType.LEAVE_ROOM:
                    self._handle_leave_room(client_socket, client_info, payload)
                    
                elif msg_type == MessageType.LIST_ROOMS:
                    self._handle_list_rooms(client_socket)
                    
                elif msg_type == MessageType.LIST_USERS:
                    self._handle_list_users(client_socket, client_info, payload)
                
                elif msg_type == MessageType.MSG_ROOM:
                    self._handle_msg_room(client_socket, client_info, payload)
                
                elif msg_type == MessageType.MSG_PRIVATE:
                    self._handle_msg_private(client_socket, client_info, payload)
                
                elif msg_type == MessageType.ADMIN_AUTH:
                    self._handle_admin_auth(client_socket, client_info, payload)
                
                elif msg_type == MessageType.ADMIN_LIST:
                    self._handle_admin_list(client_socket, client_info)
                
                elif msg_type == MessageType.ADMIN_KICK:
                    self._handle_admin_kick(client_socket, client_info, payload)
                
                elif msg_type == MessageType.ADMIN_BROADCAST:
                    self._handle_admin_broadcast(client_socket, client_info, payload)
                
                elif msg_type == MessageType.P2P_REQUEST:
                    self._handle_p2p_request(client_socket, client_info, payload)
                
                elif msg_type == MessageType.P2P_ACCEPT:
                    self._handle_p2p_accept(client_socket, client_info, payload)
                
                elif msg_type == MessageType.P2P_REFUSE:
                    self._handle_p2p_refuse(client_socket, client_info, payload)
                    
                else:
                    logger.warning(f"Unhandled message type {msg_type} from {client_info.pseudo}")
                    
            except Exception as e:
                logger.error(f"Error processing message from {client_info.pseudo}: {e}")
    
    def _handle_join_room(self, client_socket: socket.socket, client_info: ClientInfo, payload: bytes):
        """Handle JOIN_ROOM message"""
        room_name = Protocol.parse_join_room(payload)
        
        if not Protocol.validate_room_name(room_name):
            error_msg = Protocol.build_error(ErrorCode.INVALID_FORMAT, "Invalid room name")
            self._send_message(client_socket, error_msg)
            return
        
        # Get list of existing room members before joining
        existing_members = set()
        
        with self.rooms_lock:
            # Create room if doesn't exist
            if room_name not in self.rooms:
                self.rooms[room_name] = Room(name=room_name)
                logger.info(f"Created new room: {room_name}")
            
            # Leave current room if any
            if client_info.room:
                old_room = self.rooms.get(client_info.room)
                if old_room and client_info.pseudo in old_room.clients:
                    old_room.clients.discard(client_info.pseudo)
                    # Notify old room members that user left
                    self._notify_room_members(client_info.room, client_info.pseudo, left=True)
            
            # Get existing members before adding the new client
            room = self.rooms[room_name]
            existing_members = set(room.clients)
            
            # Join new room
            room.clients.add(client_info.pseudo)
            client_info.room = room_name
        
        # Send ACK
        ack_msg = Protocol.build_ack_join(0, f"Joined room '{room_name}'")
        self._send_message(client_socket, ack_msg)
        
        # Notify existing room members about the new user
        self._notify_room_members(room_name, client_info.pseudo, left=False, exclude_self=True)
        
        logger.info(f"Client '{client_info.pseudo}' joined room '{room_name}'")
    
    def _notify_room_members(self, room_name: str, pseudo: str, left: bool = False, exclude_self: bool = False):
        """Notify room members about a user joining or leaving"""
        if left:
            notification = Protocol.build_user_left(pseudo, room_name)
        else:
            notification = Protocol.build_user_joined(pseudo, room_name)
        
        with self.rooms_lock:
            room = self.rooms.get(room_name)
            if room:
                for member in room.clients:
                    if exclude_self and member == pseudo:
                        continue
                    with self.clients_lock:
                        if member in self.clients:
                            target_client = self.clients[member]
                            self._send_message(target_client.socket, notification)
    
    def _handle_leave_room(self, client_socket: socket.socket, client_info: ClientInfo, payload: bytes):
        """Handle LEAVE_ROOM message"""
        room_name = Protocol.parse_leave_room(payload)
        
        with self.rooms_lock:
            if room_name in self.rooms:
                room = self.rooms[room_name]
                room.clients.discard(client_info.pseudo)
                
                if client_info.room == room_name:
                    client_info.room = None
        
        # Notify other room members that user left
        self._notify_room_members(room_name, client_info.pseudo, left=True)
        
        ack_msg = Protocol.build_ack_leave(0)
        self._send_message(client_socket, ack_msg)
        logger.info(f"Client '{client_info.pseudo}' left room '{room_name}'")
    
    def _handle_list_rooms(self, client_socket: socket.socket):
        """Handle LIST_ROOMS message"""
        with self.rooms_lock:
            room_names = list(self.rooms.keys())
        
        list_msg = Protocol.build_room_list(room_names)
        self._send_message(client_socket, list_msg)
    
    def _handle_list_users(self, client_socket: socket.socket, client_info: ClientInfo, payload: bytes):
        """Handle LIST_USERS message"""
        room_name = Protocol.parse_join_room(payload)  # Same format
        
        with self.rooms_lock:
            if room_name in self.rooms:
                users = list(self.rooms[room_name].clients)
            else:
                users = []
        
        # Build user list message
        list_msg = Protocol.build_user_list(users)
        self._send_message(client_socket, list_msg)
    
    def _handle_msg_room(self, client_socket: socket.socket, client_info: ClientInfo, payload: bytes):
        """Handle MSG_ROOM message - broadcast to room"""
        message = Protocol.parse_msg_room(payload)
        
        if not client_info.room:
            error_msg = Protocol.build_error(ErrorCode.NOT_AUTHORIZED, "You must join a room first")
            self._send_message(client_socket, error_msg)
            return
        
        # Broadcast to all clients in the room (except sender)
        recv_msg = Protocol.build_recv_msg(client_info.pseudo, message)
        
        with self.rooms_lock:
            room = self.rooms.get(client_info.room)
            if room:
                for pseudo in room.clients:
                    if pseudo != client_info.pseudo:
                        with self.clients_lock:
                            if pseudo in self.clients:
                                target_client = self.clients[pseudo]
                                self._send_message(target_client.socket, recv_msg)
        
        logger.debug(f"Message from {client_info.pseudo} to room {client_info.room}: {message[:50]}...")
    
    def _handle_msg_private(self, client_socket: socket.socket, client_info: ClientInfo, payload: bytes):
        """Handle MSG_PRIVATE message - send to specific user"""
        target_pseudo, message = Protocol.parse_msg_private(payload)
        
        with self.clients_lock:
            if target_pseudo not in self.clients:
                error_msg = Protocol.build_error(ErrorCode.USER_NOT_FOUND, f"User '{target_pseudo}' not found")
                self._send_message(client_socket, error_msg)
                return
            
            target_client = self.clients[target_pseudo]
            recv_msg = Protocol.build_recv_private(client_info.pseudo, message)
            self._send_message(target_client.socket, recv_msg)
        
        logger.debug(f"Private message from {client_info.pseudo} to {target_pseudo}")

    def _handle_admin_auth(self, client_socket: socket.socket, client_info: ClientInfo, payload: bytes):
        """Handle ADMIN_AUTH message - authenticate as admin"""
        token = Protocol.parse_admin_auth(payload)
        
        if token == self.admin_token:
            client_info.is_admin = True
            ack_msg = Protocol.build_ack_admin_auth(0, "Admin authentication successful")
            self._send_message(client_socket, ack_msg)
            logger.info(f"Admin authenticated from {client_info.address}")
        else:
            error_msg = Protocol.build_error(ErrorCode.NOT_AUTHORIZED, "Invalid admin token")
            self._send_message(client_socket, error_msg)
            logger.warning(f"Failed admin auth attempt from {client_info.address}")
    
    def _handle_admin_list(self, client_socket: socket.socket, client_info: ClientInfo):
        """Handle ADMIN_LIST message - send list of all connected clients"""
        if not client_info.is_admin:
            error_msg = Protocol.build_error(ErrorCode.NOT_AUTHORIZED, "Admin privileges required")
            self._send_message(client_socket, error_msg)
            return
        
        # Build client list
        clients = []
        with self.clients_lock:
            for pseudo, info in self.clients.items():
                clients.append({
                    'pseudo': pseudo,
                    'room': info.room,
                    'connected_at': info.connected_at.isoformat() if info.connected_at else ''
                })
        
        # Send admin info
        info_msg = Protocol.build_admin_info(clients)
        self._send_message(client_socket, info_msg)
        logger.debug(f"Admin list sent: {len(clients)} clients")

    def _handle_admin_kick(self, client_socket: socket.socket, client_info: ClientInfo, payload: bytes):
        """Handle ADMIN_KICK message - kick a user from the server"""
        if not client_info.is_admin:
            error_msg = Protocol.build_error(ErrorCode.NOT_AUTHORIZED, "Admin privileges required")
            self._send_message(client_socket, error_msg)
            return
        
        target_pseudo, reason = Protocol.parse_admin_kick(payload)
        
        with self.clients_lock:
            if target_pseudo not in self.clients:
                error_msg = Protocol.build_error(ErrorCode.USER_NOT_FOUND, f"User '{target_pseudo}' not found")
                self._send_message(client_socket, error_msg)
                return
            
            target_client = self.clients[target_pseudo]
            target_socket = target_client.socket
            
            # Send KICKED message to the target user
            kick_msg = Protocol.build_kicked(reason or "You have been kicked by an admin")
            try:
                self._send_message(target_socket, kick_msg)
            except:
                pass
        
        # Disconnect the target user
        self._disconnect_client(target_socket)
        
        # Send success ACK to admin
        ack_msg = Protocol.build_ack_connect(0, f"User '{target_pseudo}' has been kicked")
        self._send_message(client_socket, ack_msg)
        
        logger.info(f"Admin kicked user '{target_pseudo}': {reason}")

    def _handle_admin_broadcast(self, client_socket: socket.socket, client_info: ClientInfo, payload: bytes):
        """Handle ADMIN_BROADCAST message - broadcast to all, room, or specific user"""
        if not client_info.is_admin:
            error_msg = Protocol.build_error(ErrorCode.NOT_AUTHORIZED, "Admin privileges required")
            self._send_message(client_socket, error_msg)
            return
        
        broadcast_type, target, message = Protocol.parse_admin_broadcast(payload)
        broadcast_msg = Protocol.build_broadcast(message, "SERVER")
        
        sent_count = 0
        
        if broadcast_type == BroadcastType.ALL:
            # Broadcast to all connected clients
            with self.clients_lock:
                for pseudo, info in self.clients.items():
                    try:
                        self._send_message(info.socket, broadcast_msg)
                        sent_count += 1
                    except:
                        pass
            logger.info(f"Admin broadcast to ALL: {message[:50]}...")
            
        elif broadcast_type == BroadcastType.ROOM:
            # Broadcast to specific room
            with self.rooms_lock:
                room = self.rooms.get(target)
                if not room:
                    error_msg = Protocol.build_error(ErrorCode.ROOM_NOT_FOUND, f"Room '{target}' not found")
                    self._send_message(client_socket, error_msg)
                    return
                
                with self.clients_lock:
                    for pseudo in room.clients:
                        if pseudo in self.clients:
                            try:
                                self._send_message(self.clients[pseudo].socket, broadcast_msg)
                                sent_count += 1
                            except:
                                pass
            logger.info(f"Admin broadcast to room '{target}': {message[:50]}...")
            
        elif broadcast_type == BroadcastType.PRIVATE:
            # Send to specific user
            with self.clients_lock:
                if target not in self.clients:
                    error_msg = Protocol.build_error(ErrorCode.USER_NOT_FOUND, f"User '{target}' not found")
                    self._send_message(client_socket, error_msg)
                    return
                
                try:
                    self._send_message(self.clients[target].socket, broadcast_msg)
                    sent_count = 1
                except:
                    pass
            logger.info(f"Admin broadcast to user '{target}': {message[:50]}...")
        
        # Send success ACK to admin
        ack_msg = Protocol.build_ack_connect(0, f"Broadcast sent to {sent_count} user(s)")
        self._send_message(client_socket, ack_msg)

    def _handle_p2p_request(self, client_socket: socket.socket, client_info: ClientInfo, payload: bytes):
        """Handle P2P_REQUEST message - request P2P connection with another user"""
        target_pseudo = Protocol.parse_p2p_request(payload)
        
        with self.clients_lock:
            if target_pseudo not in self.clients:
                error_msg = Protocol.build_error(ErrorCode.USER_NOT_FOUND, f"User '{target_pseudo}' not found")
                self._send_message(client_socket, error_msg)
                return
            
            target_client = self.clients[target_pseudo]
        
        # Store the P2P request
        with self.p2p_lock:
            if target_pseudo not in self.p2p_requests:
                self.p2p_requests[target_pseudo] = set()
            self.p2p_requests[target_pseudo].add(client_info.pseudo)
        
        # Forward the request to the target user
        request_msg = Protocol.build_p2p_request(client_info.pseudo)
        self._send_message(target_client.socket, request_msg)
        
        logger.info(f"P2P request from '{client_info.pseudo}' to '{target_pseudo}'")
    
    def _handle_p2p_accept(self, client_socket: socket.socket, client_info: ClientInfo, payload: bytes):
        """Handle P2P_ACCEPT message - accept a P2P connection request"""
        requester_pseudo = Protocol.parse_p2p_accept(payload)
        
        # Verify there's a pending request
        with self.p2p_lock:
            if client_info.pseudo not in self.p2p_requests:
                error_msg = Protocol.build_error(ErrorCode.NOT_AUTHORIZED, "No pending P2P request")
                self._send_message(client_socket, error_msg)
                return
            
            if requester_pseudo not in self.p2p_requests[client_info.pseudo]:
                error_msg = Protocol.build_error(ErrorCode.NOT_AUTHORIZED, f"No P2P request from '{requester_pseudo}'")
                self._send_message(client_socket, error_msg)
                return
            
            # Remove the request
            self.p2p_requests[client_info.pseudo].discard(requester_pseudo)
        
        with self.clients_lock:
            if requester_pseudo not in self.clients:
                error_msg = Protocol.build_error(ErrorCode.USER_NOT_FOUND, f"User '{requester_pseudo}' not found")
                self._send_message(client_socket, error_msg)
                return
            
            requester_client = self.clients[requester_pseudo]
            
            # Get connection info for both clients
            requester_ip = requester_client.address[0]
            accepter_ip = client_info.address[0]
            
            # Use a port derived from the socket for P2P (in real implementation, clients would open a port)
            # Here we just provide the client's connected address info
            
            # Send P2P_INFO to requester with accepter's info
            info_to_requester = Protocol.build_p2p_info(client_info.pseudo, accepter_ip, client_info.address[1])
            self._send_message(requester_client.socket, info_to_requester)
            
            # Send P2P_INFO to accepter with requester's info
            info_to_accepter = Protocol.build_p2p_info(requester_pseudo, requester_ip, requester_client.address[1])
            self._send_message(client_socket, info_to_accepter)
        
        logger.info(f"P2P connection established between '{requester_pseudo}' and '{client_info.pseudo}'")
    
    def _handle_p2p_refuse(self, client_socket: socket.socket, client_info: ClientInfo, payload: bytes):
        """Handle P2P_REFUSE message - refuse a P2P connection request"""
        requester_pseudo, reason = Protocol.parse_p2p_refuse(payload)
        
        # Remove the pending request
        with self.p2p_lock:
            if client_info.pseudo in self.p2p_requests:
                self.p2p_requests[client_info.pseudo].discard(requester_pseudo)
        
        with self.clients_lock:
            if requester_pseudo in self.clients:
                requester_client = self.clients[requester_pseudo]
                
                # Send refusal to requester
                refuse_msg = Protocol.build_p2p_refuse(client_info.pseudo, reason or "P2P request refused")
                self._send_message(requester_client.socket, refuse_msg)
        
        logger.info(f"P2P request from '{requester_pseudo}' refused by '{client_info.pseudo}'")

    def _receive_message(self, client_socket: socket.socket) -> Optional[Tuple[MessageType, bytes]]:
        """Receive and decode a message from client"""
        try:
            header = self._recv_exact(client_socket, Protocol.HEADER_SIZE)
            if not header:
                return None
            
            payload_size, msg_type = Protocol.decode_header(header)
            
            if payload_size > 0:
                payload = self._recv_exact(client_socket, payload_size)
                if not payload:
                    return None
            else:
                payload = b''
            
            return msg_type, payload
            
        except Exception as e:
            logger.debug(f"Receive error: {e}")
            return None
    
    def _recv_exact(self, sock: socket.socket, size: int) -> Optional[bytes]:
        """Receive exact number of bytes"""
        data = b''
        while len(data) < size:
            try:
                chunk = sock.recv(size - len(data))
                if not chunk:
                    return None
                data += chunk
            except socket.error:
                return None
        return data
    
    def _send_message(self, client_socket: socket.socket, message: bytes) -> bool:
        """Send message to client"""
        try:
            client_socket.sendall(message)
            return True
        except socket.error as e:
            logger.error(f"Send error: {e}")
            return False
    
    def _disconnect_client(self, client_socket: socket.socket):
        """Disconnect and cleanup client"""
        pseudo = None
        room_name = None
        
        with self.clients_lock:
            if client_socket in self.client_sockets:
                pseudo = self.client_sockets.pop(client_socket)
                if pseudo in self.clients:
                    client_info = self.clients.pop(pseudo)
                    room_name = client_info.room
                    
                    # Remove from room
                    with self.rooms_lock:
                        if room_name and room_name in self.rooms:
                            self.rooms[room_name].clients.discard(pseudo)
        
        # Notify room members that user left (after releasing locks)
        if pseudo and room_name:
            self._notify_room_members(room_name, pseudo, left=True)
        
        try:
            client_socket.close()
        except:
            pass
        
        if pseudo:
            logger.info(f"Client '{pseudo}' disconnected")
    
    def get_connected_clients(self) -> list:
        """Get list of connected client pseudos"""
        with self.clients_lock:
            return list(self.clients.keys())
    
    def get_client_count(self) -> int:
        """Get number of connected clients"""
        with self.clients_lock:
            return len(self.clients)
    
    def stop(self):
        """Stop the server"""
        self.running = False
        
        # Close all client connections
        with self.clients_lock:
            for client_info in self.clients.values():
                try:
                    client_info.socket.close()
                except:
                    pass
            self.clients.clear()
            self.client_sockets.clear()
        
        # Close server socket
        if self.server_socket:
            try:
                self.server_socket.close()
            except:
                pass
        
        logger.info("Server stopped")


if __name__ == "__main__":
    server = ChatServer()
    try:
        server.start()
    except KeyboardInterrupt:
        print("\nArrêt du serveur...")
        server.stop()
