"""
Protocol module for G4Rezo Chat Application
Handles message encoding/decoding according to PROTOCOL.md
"""

import struct
from enum import IntEnum
from typing import Tuple, Optional, Any


class MessageType(IntEnum):
    """Message type codes for client-server communication"""
    # Client -> Server
    CONNECT = 0x01
    JOIN_ROOM = 0x02
    LEAVE_ROOM = 0x03
    MSG_ROOM = 0x04
    MSG_PRIVATE = 0x05
    LIST_ROOMS = 0x06
    LIST_USERS = 0x07
    DISCONNECT = 0x08
    P2P_REQUEST = 0x09
    P2P_ACCEPT = 0x0A
    P2P_REFUSE = 0x0B
    
    # Sequence messages (for multi-step operations)
    SEQ_START = 0x10
    SEQ_DATA = 0x11
    SEQ_END = 0x12
    SEQ_CANCEL = 0x13
    
    # Server -> Client
    ACK_CONNECT = 0x81
    ACK_JOIN = 0x82
    ACK_LEAVE = 0x83
    RECV_MSG = 0x84
    RECV_PRIVATE = 0x85
    ROOM_LIST = 0x86
    USER_LIST = 0x87
    USER_JOINED = 0x88
    USER_LEFT = 0x89
    ERROR = 0x8A
    BROADCAST = 0x8B
    P2P_INFO = 0x8C
    KICKED = 0x8D
    REDIRECT = 0x8E
    
    # Sequence acknowledgements
    ACK_SEQ_START = 0x90
    ACK_SEQ_DATA = 0x91
    ACK_SEQ_END = 0x92
    
    # Admin
    ADMIN_AUTH = 0xA1
    ADMIN_KICK = 0xA2
    ADMIN_BROADCAST = 0xA3
    ADMIN_LIST = 0xA4
    ADMIN_INFO = 0xA5
    ACK_ADMIN_AUTH = 0xA6


class SequenceType(IntEnum):
    """Types of multi-step sequences"""
    FILE_TRANSFER = 0x01
    MULTI_PART_MSG = 0x02
    CUSTOM = 0xFF


class ErrorCode(IntEnum):
    """Error codes for protocol errors"""
    PSEUDO_TAKEN = 0x01
    ROOM_NOT_FOUND = 0x02
    USER_NOT_FOUND = 0x03
    NOT_AUTHORIZED = 0x04
    INVALID_FORMAT = 0x05
    SERVER_FULL = 0x06
    CONNECTION_REFUSED = 0x07


class BroadcastType(IntEnum):
    """Broadcast target types"""
    ALL = 0x01
    ROOM = 0x02
    PRIVATE = 0x03


class Protocol:
    """Protocol encoder/decoder for G4Rezo messages"""
    
    HEADER_SIZE = 6  # 4 bytes size + 2 bytes type
    MAX_PAYLOAD_SIZE = 65535
    MIN_PSEUDO_LENGTH = 3
    MAX_PSEUDO_LENGTH = 32
    MAX_ROOM_LENGTH = 64
    
    @staticmethod
    def encode_message(msg_type: MessageType, payload: bytes = b'') -> bytes:
        """
        Encode a message with header (size + type) and payload
        
        Args:
            msg_type: The message type code
            payload: The payload bytes
            
        Returns:
            Complete encoded message
        """
        if len(payload) > Protocol.MAX_PAYLOAD_SIZE:
            raise ValueError(f"Payload too large: {len(payload)} > {Protocol.MAX_PAYLOAD_SIZE}")
        
        # Size = type (2 bytes) + payload length
        size = 2 + len(payload)
        header = struct.pack('>I', size) + struct.pack('>H', msg_type)
        return header + payload
    
    @staticmethod
    def decode_header(data: bytes) -> Tuple[int, MessageType]:
        """
        Decode message header
        
        Args:
            data: At least 6 bytes of header data
            
        Returns:
            Tuple of (payload_size, message_type)
        """
        if len(data) < Protocol.HEADER_SIZE:
            raise ValueError(f"Header too short: {len(data)} < {Protocol.HEADER_SIZE}")
        
        size = struct.unpack('>I', data[:4])[0]
        msg_type = struct.unpack('>H', data[4:6])[0]
        payload_size = size - 2  # Subtract type size
        
        return payload_size, MessageType(msg_type)
    
    @staticmethod
    def encode_string(s: str) -> bytes:
        """Encode a string with 1-byte length prefix"""
        encoded = s.encode('utf-8')
        if len(encoded) > 255:
            raise ValueError(f"String too long: {len(encoded)} > 255")
        return struct.pack('B', len(encoded)) + encoded
    
    @staticmethod
    def encode_string_16(s: str) -> bytes:
        """Encode a string with 2-byte length prefix"""
        encoded = s.encode('utf-8')
        if len(encoded) > 65535:
            raise ValueError(f"String too long: {len(encoded)} > 65535")
        return struct.pack('>H', len(encoded)) + encoded
    
    @staticmethod
    def decode_string(data: bytes, offset: int = 0) -> Tuple[str, int]:
        """
        Decode a string with 1-byte length prefix
        
        Returns:
            Tuple of (decoded_string, new_offset)
        """
        length = data[offset]
        start = offset + 1
        end = start + length
        return data[start:end].decode('utf-8'), end
    
    @staticmethod
    def decode_string_16(data: bytes, offset: int = 0) -> Tuple[str, int]:
        """
        Decode a string with 2-byte length prefix
        
        Returns:
            Tuple of (decoded_string, new_offset)
        """
        length = struct.unpack('>H', data[offset:offset+2])[0]
        start = offset + 2
        end = start + length
        return data[start:end].decode('utf-8'), end
    
    @staticmethod
    def validate_pseudo(pseudo: str) -> bool:
        """Validate pseudo according to protocol rules"""
        if not pseudo:
            return False
        if len(pseudo) < Protocol.MIN_PSEUDO_LENGTH:
            return False
        if len(pseudo) > Protocol.MAX_PSEUDO_LENGTH:
            return False
        return pseudo.isalnum()
    
    @staticmethod
    def validate_room_name(room: str) -> bool:
        """Validate room name according to protocol rules"""
        if not room:
            return False
        if len(room) > Protocol.MAX_ROOM_LENGTH:
            return False
        return all(c.isalnum() or c == '_' for c in room)
    
    # ==================== Message Builders ====================
    
    @staticmethod
    def build_connect(pseudo: str) -> bytes:
        """Build CONNECT message"""
        if not Protocol.validate_pseudo(pseudo):
            raise ValueError(f"Invalid pseudo: {pseudo}")
        payload = Protocol.encode_string(pseudo)
        return Protocol.encode_message(MessageType.CONNECT, payload)
    
    @staticmethod
    def build_ack_connect(status: int, message: str = "") -> bytes:
        """Build ACK_CONNECT response"""
        payload = struct.pack('B', status) + Protocol.encode_string_16(message)
        return Protocol.encode_message(MessageType.ACK_CONNECT, payload)
    
    @staticmethod
    def build_error(error_code: ErrorCode, message: str) -> bytes:
        """Build ERROR message"""
        payload = struct.pack('B', error_code) + Protocol.encode_string_16(message)
        return Protocol.encode_message(MessageType.ERROR, payload)
    
    # ==================== Message Parsers ====================
    
    @staticmethod
    def parse_connect(payload: bytes) -> str:
        """Parse CONNECT message payload, returns pseudo"""
        pseudo, _ = Protocol.decode_string(payload, 0)
        return pseudo
    
    @staticmethod
    def parse_ack_connect(payload: bytes) -> Tuple[int, str]:
        """Parse ACK_CONNECT payload, returns (status, message)"""
        status = payload[0]
        message, _ = Protocol.decode_string_16(payload, 1)
        return status, message
    
    @staticmethod
    def parse_error(payload: bytes) -> Tuple[ErrorCode, str]:
        """Parse ERROR payload, returns (error_code, message)"""
        error_code = ErrorCode(payload[0])
        message, _ = Protocol.decode_string_16(payload, 1)
        return error_code, message

    # ==================== Room Message Builders ====================
    
    @staticmethod
    def build_join_room(room_name: str) -> bytes:
        """Build JOIN_ROOM message"""
        if not Protocol.validate_room_name(room_name):
            raise ValueError(f"Invalid room name: {room_name}")
        payload = Protocol.encode_string(room_name)
        return Protocol.encode_message(MessageType.JOIN_ROOM, payload)
    
    @staticmethod
    def build_leave_room(room_name: str) -> bytes:
        """Build LEAVE_ROOM message"""
        payload = Protocol.encode_string(room_name)
        return Protocol.encode_message(MessageType.LEAVE_ROOM, payload)
    
    @staticmethod
    def build_ack_join(status: int, message: str = "") -> bytes:
        """Build ACK_JOIN response"""
        payload = struct.pack('B', status) + Protocol.encode_string_16(message)
        return Protocol.encode_message(MessageType.ACK_JOIN, payload)
    
    @staticmethod
    def build_ack_leave(status: int) -> bytes:
        """Build ACK_LEAVE response"""
        payload = struct.pack('B', status)
        return Protocol.encode_message(MessageType.ACK_LEAVE, payload)
    
    @staticmethod
    def build_room_list(rooms: list) -> bytes:
        """Build ROOM_LIST message"""
        payload = struct.pack('>H', len(rooms))
        for room in rooms:
            payload += Protocol.encode_string(room)
        return Protocol.encode_message(MessageType.ROOM_LIST, payload)
    
    @staticmethod
    def build_list_rooms() -> bytes:
        """Build LIST_ROOMS request"""
        return Protocol.encode_message(MessageType.LIST_ROOMS)
    
    @staticmethod
    def build_list_users(room_name: str) -> bytes:
        """Build LIST_USERS request for a specific room"""
        payload = Protocol.encode_string(room_name)
        return Protocol.encode_message(MessageType.LIST_USERS, payload)
    
    # ==================== Room Message Parsers ====================
    
    @staticmethod
    def parse_join_room(payload: bytes) -> str:
        """Parse JOIN_ROOM payload, returns room_name"""
        room_name, _ = Protocol.decode_string(payload, 0)
        return room_name
    
    @staticmethod
    def parse_leave_room(payload: bytes) -> str:
        """Parse LEAVE_ROOM payload, returns room_name"""
        room_name, _ = Protocol.decode_string(payload, 0)
        return room_name
    
    @staticmethod
    def parse_ack_join(payload: bytes) -> Tuple[int, str]:
        """Parse ACK_JOIN payload, returns (status, message)"""
        status = payload[0]
        message, _ = Protocol.decode_string_16(payload, 1)
        return status, message
    
    @staticmethod
    def parse_room_list(payload: bytes) -> list:
        """Parse ROOM_LIST payload, returns list of room names"""
        count = struct.unpack('>H', payload[:2])[0]
        rooms = []
        offset = 2
        for _ in range(count):
            room, offset = Protocol.decode_string(payload, offset)
            rooms.append(room)
        return rooms
    
    @staticmethod
    def build_user_list(users: list) -> bytes:
        """Build USER_LIST message"""
        payload = struct.pack('>H', len(users))
        for user in users:
            payload += Protocol.encode_string(user)
        return Protocol.encode_message(MessageType.USER_LIST, payload)
    
    @staticmethod
    def parse_user_list(payload: bytes) -> list:
        """Parse USER_LIST payload, returns list of usernames"""
        count = struct.unpack('>H', payload[:2])[0]
        users = []
        offset = 2
        for _ in range(count):
            user, offset = Protocol.decode_string(payload, offset)
            users.append(user)
        return users

    # ==================== Message Sending ====================
    
    @staticmethod
    def build_msg_room(message: str) -> bytes:
        """Build MSG_ROOM message to send to room"""
        payload = Protocol.encode_string_16(message)
        return Protocol.encode_message(MessageType.MSG_ROOM, payload)
    
    @staticmethod
    def build_msg_private(target: str, message: str) -> bytes:
        """Build MSG_PRIVATE message for private messaging"""
        payload = Protocol.encode_string(target) + Protocol.encode_string_16(message)
        return Protocol.encode_message(MessageType.MSG_PRIVATE, payload)
    
    @staticmethod
    def build_recv_msg(sender: str, message: str) -> bytes:
        """Build RECV_MSG to forward message to clients"""
        payload = Protocol.encode_string(sender) + Protocol.encode_string_16(message)
        return Protocol.encode_message(MessageType.RECV_MSG, payload)
    
    @staticmethod
    def build_recv_private(sender: str, message: str) -> bytes:
        """Build RECV_PRIVATE to forward private message"""
        payload = Protocol.encode_string(sender) + Protocol.encode_string_16(message)
        return Protocol.encode_message(MessageType.RECV_PRIVATE, payload)
    
    @staticmethod
    def parse_msg_room(payload: bytes) -> str:
        """Parse MSG_ROOM payload, returns message"""
        message, _ = Protocol.decode_string_16(payload, 0)
        return message
    
    @staticmethod
    def parse_msg_private(payload: bytes) -> Tuple[str, str]:
        """Parse MSG_PRIVATE payload, returns (target, message)"""
        target, offset = Protocol.decode_string(payload, 0)
        message, _ = Protocol.decode_string_16(payload, offset)
        return target, message
    
    @staticmethod
    def parse_recv_msg(payload: bytes) -> Tuple[str, str]:
        """Parse RECV_MSG payload, returns (sender, message)"""
        sender, offset = Protocol.decode_string(payload, 0)
        message, _ = Protocol.decode_string_16(payload, offset)
        return sender, message
    
    @staticmethod
    def parse_recv_private(payload: bytes) -> Tuple[str, str]:
        """Parse RECV_PRIVATE payload, returns (sender, message)"""
        sender, offset = Protocol.decode_string(payload, 0)
        message, _ = Protocol.decode_string_16(payload, offset)
        return sender, message

    # ==================== Notification Message Builders ====================
    
    @staticmethod
    def build_user_joined(pseudo: str, room_name: str) -> bytes:
        """Build USER_JOINED notification message"""
        payload = Protocol.encode_string(pseudo) + Protocol.encode_string(room_name)
        return Protocol.encode_message(MessageType.USER_JOINED, payload)
    
    @staticmethod
    def build_user_left(pseudo: str, room_name: str) -> bytes:
        """Build USER_LEFT notification message"""
        payload = Protocol.encode_string(pseudo) + Protocol.encode_string(room_name)
        return Protocol.encode_message(MessageType.USER_LEFT, payload)
    
    @staticmethod
    def parse_user_joined(payload: bytes) -> Tuple[str, str]:
        """Parse USER_JOINED payload, returns (pseudo, room_name)"""
        pseudo, offset = Protocol.decode_string(payload, 0)
        room_name, _ = Protocol.decode_string(payload, offset)
        return pseudo, room_name
    
    @staticmethod
    def parse_user_left(payload: bytes) -> Tuple[str, str]:
        """Parse USER_LEFT payload, returns (pseudo, room_name)"""
        pseudo, offset = Protocol.decode_string(payload, 0)
        room_name, _ = Protocol.decode_string(payload, offset)
        return pseudo, room_name

    # ==================== Admin Message Builders ====================
    
    @staticmethod
    def build_admin_auth(token: str) -> bytes:
        """Build ADMIN_AUTH message"""
        payload = Protocol.encode_string_16(token)
        return Protocol.encode_message(MessageType.ADMIN_AUTH, payload)
    
    @staticmethod
    def build_ack_admin_auth(status: int, message: str = "") -> bytes:
        """Build ACK_ADMIN_AUTH response"""
        payload = struct.pack('B', status) + Protocol.encode_string_16(message)
        return Protocol.encode_message(MessageType.ACK_ADMIN_AUTH, payload)
    
    @staticmethod
    def parse_ack_admin_auth(payload: bytes) -> Tuple[int, str]:
        """Parse ACK_ADMIN_AUTH payload, returns (status, message)"""
        status = payload[0]
        message, _ = Protocol.decode_string_16(payload, 1)
        return status, message
    
    @staticmethod
    def parse_admin_auth(payload: bytes) -> str:
        """Parse ADMIN_AUTH payload, returns token"""
        token, _ = Protocol.decode_string_16(payload, 0)
        return token
    
    @staticmethod
    def build_admin_list() -> bytes:
        """Build ADMIN_LIST request message"""
        return Protocol.encode_message(MessageType.ADMIN_LIST)
    
    @staticmethod
    def build_admin_info(clients: list) -> bytes:
        """
        Build ADMIN_INFO response with client list
        
        Args:
            clients: List of dicts with 'pseudo', 'room', 'connected_at' keys
        """
        # Count (2 bytes)
        payload = struct.pack('>H', len(clients))
        
        for client in clients:
            pseudo = client.get('pseudo', '')
            room = client.get('room', '') or ''
            connected_at = client.get('connected_at', '')
            
            payload += Protocol.encode_string(pseudo)
            payload += Protocol.encode_string(room)
            payload += Protocol.encode_string(connected_at)
        
        return Protocol.encode_message(MessageType.ADMIN_INFO, payload)
    
    @staticmethod
    def parse_admin_info(payload: bytes) -> list:
        """Parse ADMIN_INFO payload, returns list of client dicts"""
        clients = []
        
        if len(payload) < 2:
            return clients
        
        count = struct.unpack('>H', payload[0:2])[0]
        offset = 2
        
        for _ in range(count):
            if offset >= len(payload):
                break
            
            pseudo, offset = Protocol.decode_string(payload, offset)
            room, offset = Protocol.decode_string(payload, offset)
            connected_at, offset = Protocol.decode_string(payload, offset)
            
            clients.append({
                'pseudo': pseudo,
                'room': room if room else None,
                'connected_at': connected_at
            })
        
        return clients

    # ==================== Kick Message Builders ====================
    
    @staticmethod
    def build_admin_kick(pseudo: str, reason: str = '') -> bytes:
        """Build ADMIN_KICK message to kick a user"""
        payload = Protocol.encode_string(pseudo) + Protocol.encode_string_16(reason)
        return Protocol.encode_message(MessageType.ADMIN_KICK, payload)
    
    @staticmethod
    def parse_admin_kick(payload: bytes) -> Tuple[str, str]:
        """Parse ADMIN_KICK payload, returns (pseudo, reason)"""
        pseudo, offset = Protocol.decode_string(payload, 0)
        reason, _ = Protocol.decode_string_16(payload, offset)
        return pseudo, reason
    
    @staticmethod
    def build_kicked(reason: str) -> bytes:
        """Build KICKED notification message sent to the kicked user"""
        payload = Protocol.encode_string_16(reason)
        return Protocol.encode_message(MessageType.KICKED, payload)
    
    @staticmethod
    def parse_kicked(payload: bytes) -> str:
        """Parse KICKED payload, returns reason"""
        reason, _ = Protocol.decode_string_16(payload, 0)
        return reason

    # ==================== Broadcast Message Builders ====================
    
    @staticmethod
    def build_admin_broadcast(broadcast_type: 'BroadcastType', message: str, target: str = '') -> bytes:
        """
        Build ADMIN_BROADCAST message
        
        Args:
            broadcast_type: ALL, ROOM, or PRIVATE
            message: The message to broadcast
            target: Room name or pseudo (for ROOM/PRIVATE types)
        """
        payload = struct.pack('B', broadcast_type)
        payload += Protocol.encode_string(target)
        payload += Protocol.encode_string_16(message)
        return Protocol.encode_message(MessageType.ADMIN_BROADCAST, payload)
    
    @staticmethod
    def parse_admin_broadcast(payload: bytes) -> Tuple['BroadcastType', str, str]:
        """Parse ADMIN_BROADCAST payload, returns (broadcast_type, target, message)"""
        broadcast_type = BroadcastType(payload[0])
        target, offset = Protocol.decode_string(payload, 1)
        message, _ = Protocol.decode_string_16(payload, offset)
        return broadcast_type, target, message
    
    @staticmethod
    def build_broadcast(message: str, sender: str = 'SERVER') -> bytes:
        """Build BROADCAST message sent to clients"""
        payload = Protocol.encode_string(sender) + Protocol.encode_string_16(message)
        return Protocol.encode_message(MessageType.BROADCAST, payload)
    
    @staticmethod
    def parse_broadcast(payload: bytes) -> Tuple[str, str]:
        """Parse BROADCAST payload, returns (sender, message)"""
        sender, offset = Protocol.decode_string(payload, 0)
        message, _ = Protocol.decode_string_16(payload, offset)
        return sender, message

    # ==================== P2P Message Builders ====================
    
    @staticmethod
    def build_p2p_request(target_pseudo: str) -> bytes:
        """Build P2P_REQUEST message to request P2P connection with another user"""
        payload = Protocol.encode_string(target_pseudo)
        return Protocol.encode_message(MessageType.P2P_REQUEST, payload)
    
    @staticmethod
    def parse_p2p_request(payload: bytes) -> str:
        """Parse P2P_REQUEST payload, returns target_pseudo"""
        target, _ = Protocol.decode_string(payload, 0)
        return target
    
    @staticmethod
    def build_p2p_accept(requester_pseudo: str) -> bytes:
        """Build P2P_ACCEPT message to accept a P2P request"""
        payload = Protocol.encode_string(requester_pseudo)
        return Protocol.encode_message(MessageType.P2P_ACCEPT, payload)
    
    @staticmethod
    def parse_p2p_accept(payload: bytes) -> str:
        """Parse P2P_ACCEPT payload, returns requester_pseudo"""
        requester, _ = Protocol.decode_string(payload, 0)
        return requester
    
    @staticmethod
    def build_p2p_refuse(requester_pseudo: str, reason: str = '') -> bytes:
        """Build P2P_REFUSE message to refuse a P2P request"""
        payload = Protocol.encode_string(requester_pseudo) + Protocol.encode_string_16(reason)
        return Protocol.encode_message(MessageType.P2P_REFUSE, payload)
    
    @staticmethod
    def parse_p2p_refuse(payload: bytes) -> Tuple[str, str]:
        """Parse P2P_REFUSE payload, returns (requester_pseudo, reason)"""
        requester, offset = Protocol.decode_string(payload, 0)
        reason, _ = Protocol.decode_string_16(payload, offset)
        return requester, reason
    
    @staticmethod
    def build_p2p_info(pseudo: str, ip_address: str, port: int) -> bytes:
        """Build P2P_INFO message with connection details"""
        payload = Protocol.encode_string(pseudo)
        payload += Protocol.encode_string(ip_address)
        payload += struct.pack('>H', port)
        return Protocol.encode_message(MessageType.P2P_INFO, payload)
    
    @staticmethod
    def parse_p2p_info(payload: bytes) -> Tuple[str, str, int]:
        """Parse P2P_INFO payload, returns (pseudo, ip_address, port)"""
        pseudo, offset = Protocol.decode_string(payload, 0)
        ip_address, offset = Protocol.decode_string(payload, offset)
        port = struct.unpack('>H', payload[offset:offset+2])[0]
        return pseudo, ip_address, port
