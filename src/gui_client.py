"""
GUI Client for G4Rezo Chat Application
Interface graphique avec Tkinter
"""

import tkinter as tk
from tkinter import ttk, messagebox, scrolledtext
import threading
import socket
from protocol import Protocol, MessageType, ErrorCode
from collections import defaultdict


class ChatGUI:
    """Interface graphique pour le client de chat"""
    
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("G4Rezo Chat")
        self.root.geometry("800x600")
        self.root.minsize(600, 400)
        
        # Connection state
        self.socket = None
        self.connected = False
        self.pseudo = None
        self.current_room = None
        self.running = False
        
        # Room management
        self.room_messages = defaultdict(list)  # room -> list of (message, msg_type)
        self.joined_rooms = set()
        
        # Create UI
        self._create_login_frame()
        self._create_chat_frame()
        
        # Show login first
        self.show_login()
        
        # Handle window close
        self.root.protocol("WM_DELETE_WINDOW", self.on_closing)
    
    def _create_login_frame(self):
        """Create login/connection frame"""
        self.login_frame = ttk.Frame(self.root, padding=20)
        
        # Title
        title = ttk.Label(self.login_frame, text="🌐 G4Rezo Chat", font=('Helvetica', 24, 'bold'))
        title.pack(pady=20)
        
        # Connection settings
        settings_frame = ttk.LabelFrame(self.login_frame, text="Connexion", padding=15)
        settings_frame.pack(fill='x', pady=10)
        
        # Host
        host_frame = ttk.Frame(settings_frame)
        host_frame.pack(fill='x', pady=5)
        ttk.Label(host_frame, text="Serveur:", width=10).pack(side='left')
        self.host_var = tk.StringVar(value="localhost")
        ttk.Entry(host_frame, textvariable=self.host_var, width=30).pack(side='left', padx=5)
        
        # Port
        port_frame = ttk.Frame(settings_frame)
        port_frame.pack(fill='x', pady=5)
        ttk.Label(port_frame, text="Port:", width=10).pack(side='left')
        self.port_var = tk.StringVar(value="5000")
        ttk.Entry(port_frame, textvariable=self.port_var, width=30).pack(side='left', padx=5)
        
        # Pseudo
        pseudo_frame = ttk.Frame(settings_frame)
        pseudo_frame.pack(fill='x', pady=5)
        ttk.Label(pseudo_frame, text="Pseudo:", width=10).pack(side='left')
        self.pseudo_var = tk.StringVar()
        self.pseudo_entry = ttk.Entry(pseudo_frame, textvariable=self.pseudo_var, width=30)
        self.pseudo_entry.pack(side='left', padx=5)
        self.pseudo_entry.bind('<Return>', lambda e: self.connect())
        
        # Connect button
        self.connect_btn = ttk.Button(self.login_frame, text="Se connecter", command=self.connect)
        self.connect_btn.pack(pady=20)
        
        # Status
        self.login_status = ttk.Label(self.login_frame, text="", foreground='red')
        self.login_status.pack()
    
    def _create_chat_frame(self):
        """Create main chat frame"""
        self.chat_frame = ttk.Frame(self.root)
        
        # Top bar with user info
        top_bar = ttk.Frame(self.chat_frame)
        top_bar.pack(fill='x', padx=5, pady=5)
        
        self.user_label = ttk.Label(top_bar, text="", font=('Helvetica', 10, 'bold'))
        self.user_label.pack(side='left')
        
        self.room_label = ttk.Label(top_bar, text="", foreground='gray')
        self.room_label.pack(side='left', padx=20)
        
        ttk.Button(top_bar, text="Déconnexion", command=self.disconnect).pack(side='right')
        
        # Main content with paned window
        paned = ttk.PanedWindow(self.chat_frame, orient='horizontal')
        paned.pack(fill='both', expand=True, padx=5, pady=5)
        
        # Left panel - Rooms
        left_panel = ttk.Frame(paned, width=200)
        paned.add(left_panel, weight=1)
        
        ttk.Label(left_panel, text="📁 Salons", font=('Helvetica', 11, 'bold')).pack(pady=5)
        
        # Room list
        self.room_listbox = tk.Listbox(left_panel, height=10)
        self.room_listbox.pack(fill='both', expand=True, padx=5, pady=5)
        self.room_listbox.bind('<<ListboxSelect>>', self.on_room_select)
        
        # Room buttons
        room_btn_frame = ttk.Frame(left_panel)
        room_btn_frame.pack(fill='x', padx=5, pady=5)
        ttk.Button(room_btn_frame, text="Rejoindre", command=self.join_selected_room).pack(side='left')
        ttk.Button(room_btn_frame, text="Actualiser", command=self.refresh_rooms).pack(side='right')
        
        # New room
        new_room_frame = ttk.Frame(left_panel)
        new_room_frame.pack(fill='x', padx=5, pady=5)
        self.new_room_var = tk.StringVar()
        ttk.Entry(new_room_frame, textvariable=self.new_room_var, width=15).pack(side='left')
        ttk.Button(new_room_frame, text="+", width=3, command=self.create_room).pack(side='left', padx=2)
        
        # Users in room
        ttk.Label(left_panel, text="👥 Utilisateurs", font=('Helvetica', 11, 'bold')).pack(pady=5)
        self.users_listbox = tk.Listbox(left_panel, height=8)
        self.users_listbox.pack(fill='both', expand=True, padx=5, pady=5)
        
        # Right panel - Chat
        right_panel = ttk.Frame(paned)
        paned.add(right_panel, weight=3)
        
        # Messages area
        self.messages_area = scrolledtext.ScrolledText(right_panel, wrap='word', state='disabled', 
                                                        font=('Consolas', 10))
        self.messages_area.pack(fill='both', expand=True, padx=5, pady=5)
        
        # Configure tags for message styling
        self.messages_area.tag_configure('system', foreground='#888888', font=('Consolas', 10, 'italic'))
        self.messages_area.tag_configure('own', foreground='#0066cc')
        self.messages_area.tag_configure('other', foreground='#333333')
        self.messages_area.tag_configure('private', foreground='#9900cc')
        self.messages_area.tag_configure('broadcast', foreground='#cc6600', font=('Consolas', 10, 'bold'))
        self.messages_area.tag_configure('error', foreground='#cc0000')
        
        # Message input
        input_frame = ttk.Frame(right_panel)
        input_frame.pack(fill='x', padx=5, pady=5)
        
        self.message_var = tk.StringVar()
        self.message_entry = ttk.Entry(input_frame, textvariable=self.message_var)
        self.message_entry.pack(side='left', fill='x', expand=True)
        self.message_entry.bind('<Return>', lambda e: self.send_message())
        
        ttk.Button(input_frame, text="Envoyer", command=self.send_message).pack(side='left', padx=5)
        
        # Private message button
        ttk.Button(input_frame, text="MP", command=self.send_private_message).pack(side='left')
    
    def show_login(self):
        """Show login frame"""
        self.chat_frame.pack_forget()
        self.login_frame.pack(fill='both', expand=True)
        self.pseudo_entry.focus()
    
    def show_chat(self):
        """Show chat frame"""
        self.login_frame.pack_forget()
        self.chat_frame.pack(fill='both', expand=True)
        self.message_entry.focus()
    
    def connect(self):
        """Connect to server"""
        host = self.host_var.get().strip()
        port_str = self.port_var.get().strip()
        pseudo = self.pseudo_var.get().strip()
        
        if not pseudo:
            self.login_status.config(text="Veuillez entrer un pseudo")
            return
        
        if not Protocol.validate_pseudo(pseudo):
            self.login_status.config(text=f"Pseudo invalide (3-32 caractères alphanumériques)")
            return
        
        try:
            port = int(port_str)
        except ValueError:
            self.login_status.config(text="Port invalide")
            return
        
        self.login_status.config(text="Connexion en cours...", foreground='blue')
        self.connect_btn.config(state='disabled')
        self.root.update()
        
        # Connect in thread to not block UI
        threading.Thread(target=self._do_connect, args=(host, port, pseudo), daemon=True).start()
    
    def _do_connect(self, host, port, pseudo):
        """Perform connection in background"""
        try:
            self.socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.socket.connect((host, port))
            
            # Send CONNECT
            connect_msg = Protocol.build_connect(pseudo)
            self.socket.sendall(connect_msg)
            
            # Wait for response
            header = self._recv_exact(Protocol.HEADER_SIZE)
            if not header:
                raise Exception("Pas de réponse du serveur")
            
            payload_size, msg_type = Protocol.decode_header(header)
            payload = self._recv_exact(payload_size) if payload_size > 0 else b''
            
            if msg_type == MessageType.ACK_CONNECT:
                status, message = Protocol.parse_ack_connect(payload)
                if status == 0:
                    self.connected = True
                    self.pseudo = pseudo
                    self.running = True
                    
                    # Start receive thread
                    threading.Thread(target=self._receive_loop, daemon=True).start()
                    
                    # Update UI in main thread
                    self.root.after(0, self._on_connected)
                else:
                    raise Exception(message)
            elif msg_type == MessageType.ERROR:
                error_code, message = Protocol.parse_error(payload)
                raise Exception(message)
            else:
                raise Exception("Réponse inattendue du serveur")
                
        except Exception as e:
            error_msg = str(e)
            self.root.after(0, lambda msg=error_msg: self._on_connect_error(msg))
    
    def _on_connected(self):
        """Called when connection successful"""
        self.user_label.config(text=f"👤 {self.pseudo}")
        self.show_chat()
        
        # Clear previous session data
        self.room_messages.clear()
        self.joined_rooms.clear()
        
        self.add_message(f"Connecté au serveur en tant que {self.pseudo}", 'system')
        
        # Demander la liste des salons au serveur
        try:
            list_rooms_msg = Protocol.build_list_rooms()
            self.socket.sendall(list_rooms_msg)
        except Exception as e:
            self.add_message(f"Erreur lors de la demande de salons: {e}", 'error')
        
        # Rejoindre automatiquement le salon "general"
        self.root.after(300, lambda: self.join_room("general"))
    
    def _on_connect_error(self, error):
        """Called when connection failed"""
        self.login_status.config(text=f"Erreur: {error}", foreground='red')
        self.connect_btn.config(state='normal')
        if self.socket:
            try:
                self.socket.close()
            except:
                pass
            self.socket = None
    
    def disconnect(self):
        """Disconnect from server"""
        self.running = False
        self.connected = False
        
        if self.socket:
            try:
                disconnect_msg = Protocol.encode_message(MessageType.DISCONNECT)
                self.socket.sendall(disconnect_msg)
                self.socket.close()
            except:
                pass
            self.socket = None
        
        self.current_room = None
        self.room_listbox.delete(0, tk.END)
        self.users_listbox.delete(0, tk.END)
        self.messages_area.config(state='normal')
        self.messages_area.delete(1.0, tk.END)
        self.messages_area.config(state='disabled')
        
        self.connect_btn.config(state='normal')
        self.login_status.config(text="Déconnecté", foreground='gray')
        self.show_login()
    
    def refresh_rooms(self):
        """Refresh room list"""
        if not self.connected:
            return
        
        try:
            list_msg = Protocol.encode_message(MessageType.LIST_ROOMS)
            self.socket.sendall(list_msg)
        except:
            pass
    
    def join_selected_room(self):
        """Join selected room from listbox"""
        selection = self.room_listbox.curselection()
        if not selection:
            messagebox.showinfo("Info", "Sélectionnez un salon dans la liste")
            return
        
        room_name = self.room_listbox.get(selection[0])
        if room_name in self.joined_rooms:
            # Already joined, just switch
            self.current_room = room_name
            self.room_label.config(text=f"📍 {room_name}")
            self._update_message_display()
        else:
            self.join_room(room_name)
    
    def join_room(self, room_name):
        """Join a room"""
        if not self.connected:
            return
        
        try:
            join_msg = Protocol.build_join_room(room_name)
            self.socket.sendall(join_msg)
            # Mettre à jour immédiatement (sera confirmé par ACK_JOIN)
            self.current_room = room_name
            self.joined_rooms.add(room_name)
            self.room_label.config(text=f"📍 {room_name}")
            self.add_message(f"Vous avez rejoint le salon {room_name}", 'system', room_name)
            self._update_message_display()
            # Ajouter le salon à la liste si pas déjà présent
            if room_name not in [self.room_listbox.get(i) for i in range(self.room_listbox.size())]:
                self.room_listbox.insert(tk.END, room_name)
            # Demander la liste des utilisateurs
            list_msg = Protocol.build_list_users(room_name)
            self.socket.sendall(list_msg)
        except Exception as e:
            self.add_message(f"Erreur: {e}", 'error')
    
    def create_room(self):
        """Create and join a new room"""
        room_name = self.new_room_var.get().strip()
        if room_name and Protocol.validate_room_name(room_name):
            self.join_room(room_name)
            self.new_room_var.set('')
        else:
            messagebox.showwarning("Erreur", "Nom de salon invalide")
    
    def on_room_select(self, event):
        """Handle room selection"""
        pass
    
    def send_message(self):
        """Send message to current room or private"""
        message = self.message_var.get().strip()
        if not message or not self.connected:
            return
        
        if message.startswith('/pm '):
            # Private message: /pm pseudo message
            parts = message[4:].split(' ', 1)
            if len(parts) < 2:
                self.add_message("Usage: /pm pseudo message", 'error')
                return
            target, pm_message = parts
            self.send_private_message(target, pm_message)
        else:
            # Room message
            if not self.current_room or self.current_room not in self.joined_rooms:
                self.add_message("Rejoignez un salon d'abord!", 'error')
                return
            
            try:
                msg = Protocol.build_msg_room(message)
                self.socket.sendall(msg)
                self.add_message(f"[{self.pseudo}]: {message}", 'own', self.current_room)
                self.message_var.set('')
            except Exception as e:
                self.add_message(f"Erreur d'envoi: {e}", 'error')
    
    def send_private_message(self, target, message):
        """Send private message"""
        try:
            msg = Protocol.build_msg_private(target, message)
            self.socket.sendall(msg)
            self.add_message(f"[PM → {target}]: {message}", 'own')
            self.message_var.set('')
        except Exception as e:
            self.add_message(f"Erreur PM: {e}", 'error')
    
    def send_private_message(self):
        """Send private message dialog"""
        selection = self.users_listbox.curselection()
        if not selection:
            messagebox.showinfo("MP", "Sélectionnez un utilisateur dans la liste")
            return
        
        target = self.users_listbox.get(selection[0])
        if target == self.pseudo:
            return
        
        message = self.message_var.get().strip()
        if not message:
            messagebox.showinfo("MP", "Entrez un message d'abord")
            return
        
        try:
            msg = Protocol.build_msg_private(target, message)
            self.socket.sendall(msg)
            self.add_message(f"[MP → {target}]: {message}", 'private')
            self.message_var.set('')
        except Exception as e:
            self.add_message(f"Erreur: {e}", 'error')
    
    def add_message(self, text, tag='other', room=None):
        """Add message to chat area for specific room"""
        if room is None:
            room = self.current_room or 'general'
        self.room_messages[room].append((text, tag))
        if room == self.current_room:
            self._display_message(text, tag)
    
    def _display_message(self, text, tag='other'):
        """Display message in chat area"""
        self.messages_area.config(state='normal')
        self.messages_area.insert(tk.END, text + '\n', tag)
        self.messages_area.see(tk.END)
        self.messages_area.config(state='disabled')
    
    def _update_message_display(self):
        """Update chat area to show messages for current room"""
        self.messages_area.config(state='normal')
        self.messages_area.delete(1.0, tk.END)
        room = self.current_room or 'general'
        for text, tag in self.room_messages[room]:
            self.messages_area.insert(tk.END, text + '\n', tag)
        self.messages_area.see(tk.END)
        self.messages_area.config(state='disabled')
    
    def _receive_loop(self):
        """Background thread for receiving messages"""
        while self.running and self.connected:
            try:
                header = self._recv_exact(Protocol.HEADER_SIZE)
                if not header:
                    break
                
                payload_size, msg_type = Protocol.decode_header(header)
                payload = self._recv_exact(payload_size) if payload_size > 0 else b''
                
                # Handle message in main thread
                self.root.after(0, lambda t=msg_type, p=payload: self._handle_message(t, p))
                
            except Exception as e:
                if self.running:
                    self.root.after(0, lambda: self.add_message(f"Connexion perdue: {e}", 'error'))
                break
        
        if self.running:
            self.root.after(0, self.disconnect)
    
    def _handle_message(self, msg_type, payload):
        """Handle received message"""
        try:
            if msg_type == MessageType.RECV_MSG:
                sender, message = Protocol.parse_recv_msg(payload)
                self.add_message(f"[{sender}]: {message}", 'other', self.current_room)
                
            elif msg_type == MessageType.RECV_PRIVATE:
                sender, message = Protocol.parse_recv_private(payload)
                self.add_message(f"[MP de {sender}]: {message}", 'private')
                
            elif msg_type == MessageType.ROOM_LIST:
                rooms = Protocol.parse_room_list(payload)
                self.room_listbox.delete(0, tk.END)
                for room in rooms:
                    self.room_listbox.insert(tk.END, room)
                    
            elif msg_type == MessageType.USER_LIST:
                users = Protocol.parse_user_list(payload)
                self.users_listbox.delete(0, tk.END)
                for user in users:
                    self.users_listbox.insert(tk.END, user)
                    
            elif msg_type == MessageType.ACK_JOIN:
                status, message = Protocol.parse_ack_join(payload)
                if status == 0:
                    # Extract room name from message
                    if "'" in message:
                        self.current_room = message.split("'")[1]
                    self.room_label.config(text=f"📍 {self.current_room}")
                    self.add_message(f"✓ {message}", 'system')
                    # Request user list
                    if self.current_room:
                        list_msg = Protocol.build_list_users(self.current_room)
                        self.socket.sendall(list_msg)
                        
            elif msg_type == MessageType.USER_JOINED:
                user, room = Protocol.parse_user_joined(payload)
                self.add_message(f"→ {user} a rejoint le salon", 'system', room)
                # Refresh user list
                if self.current_room:
                    list_msg = Protocol.build_list_users(self.current_room)
                    self.socket.sendall(list_msg)
                    
            elif msg_type == MessageType.USER_LEFT:
                user, room = Protocol.parse_user_left(payload)
                self.add_message(f"← {user} a quitté le salon", 'system', room)
                # Refresh user list
                if self.current_room:
                    list_msg = Protocol.build_list_users(self.current_room)
                    self.socket.sendall(list_msg)
                    
            elif msg_type == MessageType.BROADCAST:
                sender, message = Protocol.parse_broadcast(payload)
                self.add_message(f"📢 [{sender}]: {message}", 'broadcast')
                
            elif msg_type == MessageType.KICKED:
                reason = Protocol.parse_kicked(payload)
                messagebox.showwarning("Expulsé", f"Vous avez été expulsé: {reason}")
                self.disconnect()
                
            elif msg_type == MessageType.ERROR:
                error_code, message = Protocol.parse_error(payload)
                self.add_message(f"⚠ {message}", 'error')
                
        except Exception as e:
            self.add_message(f"Erreur de traitement: {e}", 'error')
    
    def _recv_exact(self, size):
        """Receive exact number of bytes"""
        data = b''
        while len(data) < size:
            chunk = self.socket.recv(size - len(data))
            if not chunk:
                return None
            data += chunk
        return data
    
    def on_closing(self):
        """Handle window close"""
        if self.connected:
            self.disconnect()
        self.root.destroy()
    
    def run(self):
        """Start the application"""
        self.root.mainloop()


def main():
    app = ChatGUI()
    app.run()


if __name__ == '__main__':
    main()
