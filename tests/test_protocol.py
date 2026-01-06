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


if __name__ == '__main__':
    unittest.main()
