"""
Tests for protocol module
"""

import unittest
import struct
from protocol import Protocol, MessageType, ErrorCode, BroadcastType


class TestProtocol(unittest.TestCase):
    """Test cases for Protocol class"""
    
    def test_encode_decode_header(self):
        """Test header encoding and decoding"""
        payload = b'test payload'
        msg = Protocol.encode_message(MessageType.CONNECT, payload)
        
        # Decode header
        payload_size, msg_type = Protocol.decode_header(msg)
        
        self.assertEqual(msg_type, MessageType.CONNECT)
        self.assertEqual(payload_size, len(payload))
    
    def test_encode_string(self):
        """Test string encoding with 1-byte prefix"""
        test_str = "hello"
        encoded = Protocol.encode_string(test_str)
        
        self.assertEqual(encoded[0], len(test_str))
        self.assertEqual(encoded[1:], test_str.encode('utf-8'))
    
    def test_decode_string(self):
        """Test string decoding with 1-byte prefix"""
        test_str = "hello"
        encoded = Protocol.encode_string(test_str)
        
        decoded, offset = Protocol.decode_string(encoded, 0)
        
        self.assertEqual(decoded, test_str)
        self.assertEqual(offset, len(test_str) + 1)
    
    def test_encode_string_16(self):
        """Test string encoding with 2-byte prefix"""
        test_str = "hello world"
        encoded = Protocol.encode_string_16(test_str)
        
        length = struct.unpack('>H', encoded[:2])[0]
        self.assertEqual(length, len(test_str))
        self.assertEqual(encoded[2:], test_str.encode('utf-8'))
    
    def test_decode_string_16(self):
        """Test string decoding with 2-byte prefix"""
        test_str = "hello world"
        encoded = Protocol.encode_string_16(test_str)
        
        decoded, offset = Protocol.decode_string_16(encoded, 0)
        
        self.assertEqual(decoded, test_str)
        self.assertEqual(offset, len(test_str) + 2)
    
    def test_validate_pseudo_valid(self):
        """Test pseudo validation with valid pseudos"""
        valid_pseudos = ["abc", "User123", "TestUser", "a" * 32]
        for pseudo in valid_pseudos:
            self.assertTrue(Protocol.validate_pseudo(pseudo), f"{pseudo} should be valid")
    
    def test_validate_pseudo_invalid(self):
        """Test pseudo validation with invalid pseudos"""
        invalid_pseudos = ["ab", "", "a" * 33, "user@name", "user name", "user-name"]
        for pseudo in invalid_pseudos:
            self.assertFalse(Protocol.validate_pseudo(pseudo), f"{pseudo} should be invalid")
    
    def test_validate_room_valid(self):
        """Test room name validation with valid names"""
        valid_rooms = ["general", "room_1", "TestRoom", "a" * 64]
        for room in valid_rooms:
            self.assertTrue(Protocol.validate_room_name(room), f"{room} should be valid")
    
    def test_validate_room_invalid(self):
        """Test room name validation with invalid names"""
        invalid_rooms = ["", "a" * 65, "room@name", "room name", "room-name"]
        for room in invalid_rooms:
            self.assertFalse(Protocol.validate_room_name(room), f"{room} should be invalid")
    
    def test_build_connect(self):
        """Test building CONNECT message"""
        pseudo = "TestUser"
        msg = Protocol.build_connect(pseudo)
        
        # Decode and verify
        payload_size, msg_type = Protocol.decode_header(msg)
        self.assertEqual(msg_type, MessageType.CONNECT)
        
        payload = msg[Protocol.HEADER_SIZE:]
        decoded_pseudo = Protocol.parse_connect(payload)
        self.assertEqual(decoded_pseudo, pseudo)
    
    def test_build_connect_invalid_pseudo(self):
        """Test building CONNECT with invalid pseudo raises error"""
        with self.assertRaises(ValueError):
            Protocol.build_connect("ab")  # Too short
    
    def test_build_ack_connect(self):
        """Test building ACK_CONNECT message"""
        status = 0
        message = "Connected successfully"
        msg = Protocol.build_ack_connect(status, message)
        
        # Decode and verify
        payload_size, msg_type = Protocol.decode_header(msg)
        self.assertEqual(msg_type, MessageType.ACK_CONNECT)
        
        payload = msg[Protocol.HEADER_SIZE:]
        decoded_status, decoded_message = Protocol.parse_ack_connect(payload)
        self.assertEqual(decoded_status, status)
        self.assertEqual(decoded_message, message)
    
    def test_build_error(self):
        """Test building ERROR message"""
        error_code = ErrorCode.PSEUDO_TAKEN
        message = "This pseudo is already in use"
        msg = Protocol.build_error(error_code, message)
        
        # Decode and verify
        payload_size, msg_type = Protocol.decode_header(msg)
        self.assertEqual(msg_type, MessageType.ERROR)
        
        payload = msg[Protocol.HEADER_SIZE:]
        decoded_code, decoded_message = Protocol.parse_error(payload)
        self.assertEqual(decoded_code, error_code)
        self.assertEqual(decoded_message, message)
    
    def test_max_payload_size(self):
        """Test that oversized payload raises error"""
        large_payload = b'x' * (Protocol.MAX_PAYLOAD_SIZE + 1)
        with self.assertRaises(ValueError):
            Protocol.encode_message(MessageType.MSG_ROOM, large_payload)
    
    def test_header_size_constant(self):
        """Test header size is correct"""
        self.assertEqual(Protocol.HEADER_SIZE, 6)


class TestMessageSize(unittest.TestCase):
    """Test message size handling (Story #07)"""
    
    def test_message_size_field_is_32_bits(self):
        """Test that size field is exactly 4 bytes (32 bits)"""
        msg = Protocol.build_connect("TestUser")
        # First 4 bytes should be the size
        size_bytes = msg[:4]
        self.assertEqual(len(size_bytes), 4)
        
        # Verify it's a valid big-endian 32-bit integer
        size = struct.unpack('>I', size_bytes)[0]
        self.assertIsInstance(size, int)
        self.assertGreater(size, 0)
    
    def test_size_field_matches_content(self):
        """Test that size field correctly indicates payload + type size"""
        test_message = "Hello, this is a test message!"
        msg = Protocol.build_msg_room(test_message)
        
        # Extract size from header
        size = struct.unpack('>I', msg[:4])[0]
        
        # Size should be type (2 bytes) + payload
        expected_size = len(msg) - 4  # Total - size field
        self.assertEqual(size, expected_size)
    
    def test_size_field_for_empty_payload(self):
        """Test size field for messages with no payload"""
        msg = Protocol.encode_message(MessageType.DISCONNECT)
        
        size = struct.unpack('>I', msg[:4])[0]
        # Should just be the type size (2 bytes)
        self.assertEqual(size, 2)
    
    def test_size_field_for_large_payload(self):
        """Test size field for large payloads"""
        # Create a large but valid payload
        large_text = "x" * 10000
        msg = Protocol.build_msg_room(large_text)
        
        size = struct.unpack('>I', msg[:4])[0]
        
        # Size should match actual content
        actual_content_size = len(msg) - 4
        self.assertEqual(size, actual_content_size)
    
    def test_decode_correctly_uses_size(self):
        """Test that decoder correctly uses size field to read payload"""
        original_message = "Test message with special chars: àéïõü"
        msg = Protocol.build_msg_room(original_message)
        
        # Decode header
        payload_size, msg_type = Protocol.decode_header(msg)
        
        # Extract payload using size
        payload = msg[Protocol.HEADER_SIZE:Protocol.HEADER_SIZE + payload_size]
        
        # Parse and verify
        decoded_message = Protocol.parse_msg_room(payload)
        self.assertEqual(decoded_message, original_message)
    
    def test_size_big_endian(self):
        """Test that size is stored in big-endian (network byte order)"""
        # Create message with known size
        pseudo = "ABC"  # 3 chars
        msg = Protocol.build_connect(pseudo)
        
        # Size = 2 (type) + 1 (length byte) + 3 (pseudo) = 6
        expected_size = 6
        
        # Check raw bytes (big-endian: most significant byte first)
        size_bytes = msg[:4]
        self.assertEqual(size_bytes, b'\x00\x00\x00\x06')
    
    def test_multiple_message_parsing(self):
        """Test parsing multiple concatenated messages using size"""
        msg1 = Protocol.build_connect("User1")
        msg2 = Protocol.build_connect("User2")
        combined = msg1 + msg2
        
        # Parse first message
        payload_size1, type1 = Protocol.decode_header(combined[:6])
        
        # First message total length = 4 (size field) + 2 (type) + payload_size
        msg1_length = 4 + 2 + payload_size1
        
        # Parse second message starting after first
        payload_size2, type2 = Protocol.decode_header(combined[msg1_length:msg1_length+6])
        
        # Both should be CONNECT messages
        self.assertEqual(type1, MessageType.CONNECT)
        self.assertEqual(type2, MessageType.CONNECT)


class TestUserNotifications(unittest.TestCase):
    """Test user join/leave notification messages (Story #08)"""
    
    def test_build_user_joined(self):
        """Test building USER_JOINED message"""
        msg = Protocol.build_user_joined("TestUser", "general")
        
        # Decode header
        payload_size, msg_type = Protocol.decode_header(msg)
        self.assertEqual(msg_type, MessageType.USER_JOINED)
        
        # Parse payload
        payload = msg[Protocol.HEADER_SIZE:]
        user, room = Protocol.parse_user_joined(payload)
        self.assertEqual(user, "TestUser")
        self.assertEqual(room, "general")
    
    def test_build_user_left(self):
        """Test building USER_LEFT message"""
        msg = Protocol.build_user_left("TestUser", "general")
        
        # Decode header
        payload_size, msg_type = Protocol.decode_header(msg)
        self.assertEqual(msg_type, MessageType.USER_LEFT)
        
        # Parse payload
        payload = msg[Protocol.HEADER_SIZE:]
        user, room = Protocol.parse_user_left(payload)
        self.assertEqual(user, "TestUser")
        self.assertEqual(room, "general")
    
    def test_user_notification_with_special_chars(self):
        """Test notifications with special characters"""
        msg = Protocol.build_user_joined("Usér_123", "salon-général")
        payload = msg[Protocol.HEADER_SIZE:]
        user, room = Protocol.parse_user_joined(payload)
        self.assertEqual(user, "Usér_123")
        self.assertEqual(room, "salon-général")


class TestMessageType(unittest.TestCase):
    """Test MessageType enum"""
    
    def test_client_message_types(self):
        """Test client message type values"""
        self.assertEqual(MessageType.CONNECT, 0x01)
        self.assertEqual(MessageType.DISCONNECT, 0x08)
    
    def test_server_message_types(self):
        """Test server message type values"""
        self.assertEqual(MessageType.ACK_CONNECT, 0x81)
        self.assertEqual(MessageType.ERROR, 0x8A)
    
    def test_admin_message_types(self):
        """Test admin message type values"""
        self.assertEqual(MessageType.ADMIN_AUTH, 0xA1)
        self.assertEqual(MessageType.ADMIN_KICK, 0xA2)


class TestErrorCode(unittest.TestCase):
    """Test ErrorCode enum"""
    
    def test_error_codes(self):
        """Test error code values"""
        self.assertEqual(ErrorCode.PSEUDO_TAKEN, 0x01)
        self.assertEqual(ErrorCode.SERVER_FULL, 0x06)


class TestAdminMessages(unittest.TestCase):
    """Test admin message encoding/decoding (Story #09)"""
    
    def test_build_admin_auth(self):
        """Test building ADMIN_AUTH message"""
        token = "secret_admin_token"
        msg = Protocol.build_admin_auth(token)
        
        payload_size, msg_type = Protocol.decode_header(msg)
        self.assertEqual(msg_type, MessageType.ADMIN_AUTH)
        
        payload = msg[Protocol.HEADER_SIZE:]
        parsed_token = Protocol.parse_admin_auth(payload)
        self.assertEqual(parsed_token, token)
    
    def test_build_admin_list(self):
        """Test building ADMIN_LIST message"""
        msg = Protocol.build_admin_list()
        
        payload_size, msg_type = Protocol.decode_header(msg)
        self.assertEqual(msg_type, MessageType.ADMIN_LIST)
        self.assertEqual(payload_size, 0)
    
    def test_build_admin_info(self):
        """Test building ADMIN_INFO response"""
        clients = [
            {'pseudo': 'User1', 'room': 'general', 'connected_at': '2024-01-15T10:30:00'},
            {'pseudo': 'User2', 'room': None, 'connected_at': '2024-01-15T11:00:00'},
            {'pseudo': 'Admin', 'room': 'tech', 'connected_at': '2024-01-15T09:00:00'}
        ]
        
        msg = Protocol.build_admin_info(clients)
        
        payload_size, msg_type = Protocol.decode_header(msg)
        self.assertEqual(msg_type, MessageType.ADMIN_INFO)
        
        payload = msg[Protocol.HEADER_SIZE:]
        parsed_clients = Protocol.parse_admin_info(payload)
        
        self.assertEqual(len(parsed_clients), 3)
        self.assertEqual(parsed_clients[0]['pseudo'], 'User1')
        self.assertEqual(parsed_clients[0]['room'], 'general')
        self.assertEqual(parsed_clients[1]['pseudo'], 'User2')
        self.assertIsNone(parsed_clients[1]['room'])
    
    def test_admin_info_empty_list(self):
        """Test ADMIN_INFO with no clients"""
        msg = Protocol.build_admin_info([])
        
        payload = msg[Protocol.HEADER_SIZE:]
        parsed_clients = Protocol.parse_admin_info(payload)
        
        self.assertEqual(len(parsed_clients), 0)


class TestKickMessages(unittest.TestCase):
    """Test kick functionality messages (Story #10)"""
    
    def test_build_admin_kick(self):
        """Test building ADMIN_KICK message"""
        msg = Protocol.build_admin_kick("BadUser", "Spamming")
        
        payload_size, msg_type = Protocol.decode_header(msg)
        self.assertEqual(msg_type, MessageType.ADMIN_KICK)
        
        payload = msg[Protocol.HEADER_SIZE:]
        pseudo, reason = Protocol.parse_admin_kick(payload)
        self.assertEqual(pseudo, "BadUser")
        self.assertEqual(reason, "Spamming")
    
    def test_build_admin_kick_empty_reason(self):
        """Test ADMIN_KICK with empty reason"""
        msg = Protocol.build_admin_kick("User123", "")
        
        payload = msg[Protocol.HEADER_SIZE:]
        pseudo, reason = Protocol.parse_admin_kick(payload)
        self.assertEqual(pseudo, "User123")
        self.assertEqual(reason, "")
    
    def test_build_kicked(self):
        """Test building KICKED notification"""
        msg = Protocol.build_kicked("You have been kicked for bad behavior")
        
        payload_size, msg_type = Protocol.decode_header(msg)
        self.assertEqual(msg_type, MessageType.KICKED)
        
        payload = msg[Protocol.HEADER_SIZE:]
        reason = Protocol.parse_kicked(payload)
        self.assertEqual(reason, "You have been kicked for bad behavior")


class TestBroadcastMessages(unittest.TestCase):
    """Test broadcast message encoding/decoding (Story #11)"""
    
    def test_build_admin_broadcast_all(self):
        """Test ADMIN_BROADCAST to all users"""
        msg = Protocol.build_admin_broadcast(BroadcastType.ALL, "Server maintenance in 5 minutes", "")
        
        payload_size, msg_type = Protocol.decode_header(msg)
        self.assertEqual(msg_type, MessageType.ADMIN_BROADCAST)
        
        payload = msg[Protocol.HEADER_SIZE:]
        btype, target, message = Protocol.parse_admin_broadcast(payload)
        self.assertEqual(btype, BroadcastType.ALL)
        self.assertEqual(target, "")
        self.assertEqual(message, "Server maintenance in 5 minutes")
    
    def test_build_admin_broadcast_room(self):
        """Test ADMIN_BROADCAST to specific room"""
        msg = Protocol.build_admin_broadcast(BroadcastType.ROOM, "Room message", "general")
        
        payload = msg[Protocol.HEADER_SIZE:]
        btype, target, message = Protocol.parse_admin_broadcast(payload)
        self.assertEqual(btype, BroadcastType.ROOM)
        self.assertEqual(target, "general")
        self.assertEqual(message, "Room message")
    
    def test_build_admin_broadcast_private(self):
        """Test ADMIN_BROADCAST to specific user"""
        msg = Protocol.build_admin_broadcast(BroadcastType.PRIVATE, "Private admin message", "User123")
        
        payload = msg[Protocol.HEADER_SIZE:]
        btype, target, message = Protocol.parse_admin_broadcast(payload)
        self.assertEqual(btype, BroadcastType.PRIVATE)
        self.assertEqual(target, "User123")
        self.assertEqual(message, "Private admin message")
    
    def test_build_broadcast(self):
        """Test BROADCAST notification to clients"""
        msg = Protocol.build_broadcast("Welcome to the server!", "SERVER")
        
        payload_size, msg_type = Protocol.decode_header(msg)
        self.assertEqual(msg_type, MessageType.BROADCAST)
        
        payload = msg[Protocol.HEADER_SIZE:]
        sender, message = Protocol.parse_broadcast(payload)
        self.assertEqual(sender, "SERVER")
        self.assertEqual(message, "Welcome to the server!")


class TestP2PMessages(unittest.TestCase):
    """Test P2P message encoding/decoding (Story #12)"""
    
    def test_build_p2p_request(self):
        """Test building P2P_REQUEST message"""
        msg = Protocol.build_p2p_request("TargetUser")
        
        payload_size, msg_type = Protocol.decode_header(msg)
        self.assertEqual(msg_type, MessageType.P2P_REQUEST)
        
        payload = msg[Protocol.HEADER_SIZE:]
        target = Protocol.parse_p2p_request(payload)
        self.assertEqual(target, "TargetUser")
    
    def test_build_p2p_accept(self):
        """Test building P2P_ACCEPT message"""
        msg = Protocol.build_p2p_accept("Requester123")
        
        payload_size, msg_type = Protocol.decode_header(msg)
        self.assertEqual(msg_type, MessageType.P2P_ACCEPT)
        
        payload = msg[Protocol.HEADER_SIZE:]
        requester = Protocol.parse_p2p_accept(payload)
        self.assertEqual(requester, "Requester123")
    
    def test_build_p2p_refuse(self):
        """Test building P2P_REFUSE message"""
        msg = Protocol.build_p2p_refuse("Requester", "Not interested")
        
        payload_size, msg_type = Protocol.decode_header(msg)
        self.assertEqual(msg_type, MessageType.P2P_REFUSE)
        
        payload = msg[Protocol.HEADER_SIZE:]
        requester, reason = Protocol.parse_p2p_refuse(payload)
        self.assertEqual(requester, "Requester")
        self.assertEqual(reason, "Not interested")
    
    def test_build_p2p_info(self):
        """Test building P2P_INFO message"""
        msg = Protocol.build_p2p_info("PeerUser", "192.168.1.100", 12345)
        
        payload_size, msg_type = Protocol.decode_header(msg)
        self.assertEqual(msg_type, MessageType.P2P_INFO)
        
        payload = msg[Protocol.HEADER_SIZE:]
        pseudo, ip, port = Protocol.parse_p2p_info(payload)
        self.assertEqual(pseudo, "PeerUser")
        self.assertEqual(ip, "192.168.1.100")
        self.assertEqual(port, 12345)
    
    def test_p2p_info_with_ipv6(self):
        """Test P2P_INFO with IPv6 address"""
        msg = Protocol.build_p2p_info("User", "::1", 8080)
        
        payload = msg[Protocol.HEADER_SIZE:]
        pseudo, ip, port = Protocol.parse_p2p_info(payload)
        self.assertEqual(ip, "::1")
        self.assertEqual(port, 8080)


if __name__ == '__main__':
    unittest.main()
