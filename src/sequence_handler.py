"""
Sequence handler for multi-step operations in G4Rezo
Implements blocking state machine for complex operations
"""

import threading
from enum import Enum, auto
from typing import Optional, Callable, Dict, Any
from dataclasses import dataclass, field
from protocol import Protocol, MessageType, SequenceType


class SequenceState(Enum):
    """States of a sequence operation"""
    IDLE = auto()
    STARTED = auto()
    RECEIVING_DATA = auto()
    COMPLETED = auto()
    CANCELLED = auto()
    ERROR = auto()


@dataclass
class SequenceContext:
    """Context for an active sequence"""
    seq_type: SequenceType
    seq_id: int
    state: SequenceState = SequenceState.IDLE
    data_chunks: list = field(default_factory=list)
    total_chunks: int = 0
    received_chunks: int = 0
    metadata: Dict[str, Any] = field(default_factory=dict)
    lock: threading.Lock = field(default_factory=threading.Lock)
    complete_event: threading.Event = field(default_factory=threading.Event)


class SequenceHandler:
    """
    Handles multi-step sequences with blocking states
    Ensures operations complete fully before allowing new ones
    """
    
    def __init__(self):
        self._sequences: Dict[int, SequenceContext] = {}
        self._seq_counter = 0
        self._counter_lock = threading.Lock()
        self._active_sequence: Optional[int] = None
        self._blocking_lock = threading.Lock()
        
        # Callbacks
        self._on_complete: Optional[Callable] = None
        self._on_error: Optional[Callable] = None
        self._on_progress: Optional[Callable] = None
    
    def set_callbacks(self, on_complete: Callable = None, 
                     on_error: Callable = None,
                     on_progress: Callable = None):
        """Set callback functions for sequence events"""
        self._on_complete = on_complete
        self._on_error = on_error
        self._on_progress = on_progress
    
    def _get_next_seq_id(self) -> int:
        """Generate unique sequence ID"""
        with self._counter_lock:
            self._seq_counter += 1
            return self._seq_counter
    
    def start_sequence(self, seq_type: SequenceType, total_chunks: int = 0,
                       metadata: Dict = None, timeout: float = 30.0) -> Optional[int]:
        """
        Start a new sequence (blocking if another is active)
        
        Args:
            seq_type: Type of sequence
            total_chunks: Expected number of data chunks
            metadata: Additional metadata for the sequence
            timeout: Timeout for waiting on blocking lock
            
        Returns:
            Sequence ID or None if blocked/timeout
        """
        # Try to acquire blocking lock
        if not self._blocking_lock.acquire(timeout=timeout):
            return None
        
        try:
            seq_id = self._get_next_seq_id()
            
            context = SequenceContext(
                seq_type=seq_type,
                seq_id=seq_id,
                state=SequenceState.STARTED,
                total_chunks=total_chunks,
                metadata=metadata or {}
            )
            
            self._sequences[seq_id] = context
            self._active_sequence = seq_id
            
            return seq_id
            
        except Exception as e:
            self._blocking_lock.release()
            raise e
    
    def add_data(self, seq_id: int, data: bytes) -> bool:
        """
        Add data chunk to sequence
        
        Args:
            seq_id: Sequence ID
            data: Data chunk to add
            
        Returns:
            True if added successfully
        """
        if seq_id not in self._sequences:
            return False
        
        context = self._sequences[seq_id]
        
        with context.lock:
            if context.state not in (SequenceState.STARTED, SequenceState.RECEIVING_DATA):
                return False
            
            context.state = SequenceState.RECEIVING_DATA
            context.data_chunks.append(data)
            context.received_chunks += 1
            
            # Notify progress
            if self._on_progress:
                progress = context.received_chunks / max(1, context.total_chunks)
                self._on_progress(seq_id, progress, context.received_chunks)
        
        return True
    
    def complete_sequence(self, seq_id: int) -> Optional[bytes]:
        """
        Complete a sequence and get combined data
        
        Args:
            seq_id: Sequence ID
            
        Returns:
            Combined data or None if sequence invalid
        """
        if seq_id not in self._sequences:
            return None
        
        context = self._sequences[seq_id]
        
        with context.lock:
            context.state = SequenceState.COMPLETED
            context.complete_event.set()
            combined_data = b''.join(context.data_chunks)
        
        # Release blocking lock
        if self._active_sequence == seq_id:
            self._active_sequence = None
            self._blocking_lock.release()
        
        # Notify completion
        if self._on_complete:
            self._on_complete(seq_id, combined_data, context.metadata)
        
        return combined_data
    
    def cancel_sequence(self, seq_id: int, reason: str = ""):
        """Cancel an active sequence"""
        if seq_id not in self._sequences:
            return
        
        context = self._sequences[seq_id]
        
        with context.lock:
            context.state = SequenceState.CANCELLED
            context.metadata['cancel_reason'] = reason
            context.complete_event.set()
        
        # Release blocking lock
        if self._active_sequence == seq_id:
            self._active_sequence = None
            self._blocking_lock.release()
        
        # Notify error/cancel
        if self._on_error:
            self._on_error(seq_id, reason)
    
    def wait_for_completion(self, seq_id: int, timeout: float = None) -> bool:
        """
        Wait for sequence to complete
        
        Args:
            seq_id: Sequence ID
            timeout: Maximum time to wait
            
        Returns:
            True if completed, False if timeout/cancelled
        """
        if seq_id not in self._sequences:
            return False
        
        context = self._sequences[seq_id]
        return context.complete_event.wait(timeout=timeout)
    
    def get_state(self, seq_id: int) -> Optional[SequenceState]:
        """Get current state of a sequence"""
        if seq_id not in self._sequences:
            return None
        return self._sequences[seq_id].state
    
    def is_blocked(self) -> bool:
        """Check if handler is blocked on a sequence"""
        return self._active_sequence is not None
    
    def cleanup_sequence(self, seq_id: int):
        """Remove completed/cancelled sequence from memory"""
        if seq_id in self._sequences:
            del self._sequences[seq_id]
    
    # ==================== Protocol Builders ====================
    
    @staticmethod
    def build_seq_start(seq_type: SequenceType, seq_id: int, total_chunks: int) -> bytes:
        """Build SEQ_START message"""
        payload = struct.pack('>BIH', seq_type, seq_id, total_chunks)
        return Protocol.encode_message(MessageType.SEQ_START, payload)
    
    @staticmethod
    def build_seq_data(seq_id: int, chunk_num: int, data: bytes) -> bytes:
        """Build SEQ_DATA message"""
        payload = struct.pack('>IH', seq_id, chunk_num) + Protocol.encode_string_16(data.decode('utf-8', errors='replace'))
        return Protocol.encode_message(MessageType.SEQ_DATA, payload)
    
    @staticmethod
    def build_seq_end(seq_id: int) -> bytes:
        """Build SEQ_END message"""
        payload = struct.pack('>I', seq_id)
        return Protocol.encode_message(MessageType.SEQ_END, payload)
    
    @staticmethod
    def build_seq_cancel(seq_id: int, reason: str = "") -> bytes:
        """Build SEQ_CANCEL message"""
        payload = struct.pack('>I', seq_id) + Protocol.encode_string_16(reason)
        return Protocol.encode_message(MessageType.SEQ_CANCEL, payload)
    
    @staticmethod
    def build_ack_seq_start(seq_id: int, status: int) -> bytes:
        """Build ACK_SEQ_START message"""
        payload = struct.pack('>IB', seq_id, status)
        return Protocol.encode_message(MessageType.ACK_SEQ_START, payload)


# Import struct for the static methods
import struct
