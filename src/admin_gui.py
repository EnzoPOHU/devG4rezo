"""
GUI Admin Dashboard for G4Rezo Chat Server
Story #09 - Dashboard admin avec tous les clients connectés
Story #10 - Kick utilisateur
"""

import tkinter as tk
from tkinter import ttk, messagebox, scrolledtext
import threading
import socket
from protocol import Protocol, MessageType, ErrorCode
from collections import defaultdict
import datetime


class AdminGUI:
    """Interface graphique pour le dashboard admin"""
    
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("G4Rezo Admin Dashboard")
        self.root.geometry("900x600")
        self.root.minsize(700, 500)
        
        # Connection state
        self.socket = None
        self.authenticated = False
        self.running = False
        
        # Data
        self.clients = []  # list of (pseudo, room, ip)
        
        # Create UI
        self._create_login_frame()
        self._create_dashboard_frame()
        
        # Show login first
        self.show_login()
        
        # Handle window close
        self.root.protocol("WM_DELETE_WINDOW", self.on_closing)
    
    def _create_login_frame(self):
        """Create login/connection frame"""
        self.login_frame = ttk.Frame(self.root, padding=20)
        
        # Title
        title = ttk.Label(self.login_frame, text="🔧 G4Rezo Admin", font=('Helvetica', 24, 'bold'))
        title.pack(pady=20)
        
        # Token input
        token_frame = ttk.LabelFrame(self.login_frame, text="Authentification Admin", padding=15)
        token_frame.pack(fill='x', pady=10)
        
        ttk.Label(token_frame, text="Token Admin:").pack(anchor='w')
        self.token_var = tk.StringVar()
        token_entry = ttk.Entry(token_frame, textvariable=self.token_var, show='*')
        token_entry.pack(fill='x', pady=5)
        
        # Connect button
        self.connect_btn = ttk.Button(token_frame, text="Se connecter", command=self.connect)
        self.connect_btn.pack(pady=10)
        
        # Status
        self.login_status = ttk.Label(token_frame, text="")
        self.login_status.pack(pady=5)
    
    def _create_dashboard_frame(self):
        """Create dashboard frame"""
        self.dashboard_frame = ttk.Frame(self.root, padding=10)
        
        # Header
        header = ttk.Label(self.dashboard_frame, text="📊 Dashboard Admin", font=('Helvetica', 18, 'bold'))
        header.pack(pady=10)
        
        # Stats frame
        stats_frame = ttk.LabelFrame(self.dashboard_frame, text="Statistiques", padding=10)
        stats_frame.pack(fill='x', pady=5)
        
        self.stats_label = ttk.Label(stats_frame, text="Clients connectés: 0")
        self.stats_label.pack(anchor='w')
        
        # Clients list
        clients_frame = ttk.LabelFrame(self.dashboard_frame, text="Clients Connectés", padding=10)
        clients_frame.pack(fill='both', expand=True, pady=5)
        
        # Treeview for clients
        columns = ('pseudo', 'room', 'ip', 'actions')
        self.clients_tree = ttk.Treeview(clients_frame, columns=columns, show='headings', height=10)
        self.clients_tree.heading('pseudo', text='Pseudo')
        self.clients_tree.heading('room', text='Salon')
        self.clients_tree.heading('ip', text='IP')
        self.clients_tree.heading('actions', text='Actions')
        
        self.clients_tree.column('pseudo', width=100)
        self.clients_tree.column('room', width=100)
        self.clients_tree.column('ip', width=150)
        self.clients_tree.column('actions', width=100)
        
        scrollbar = ttk.Scrollbar(clients_frame, orient=tk.VERTICAL, command=self.clients_tree.yview)
        self.clients_tree.configure(yscroll=scrollbar.set)
        
        self.clients_tree.pack(side=tk.LEFT, fill='both', expand=True)
        scrollbar.pack(side=tk.RIGHT, fill='y')
        
        # Buttons
        btn_frame = ttk.Frame(clients_frame)
        btn_frame.pack(fill='x', pady=5)
        
        ttk.Button(btn_frame, text="🔄 Actualiser", command=self.refresh_clients).pack(side=tk.LEFT, padx=5)
        ttk.Button(btn_frame, text="🚪 Kick", command=self.kick_selected).pack(side=tk.LEFT, padx=5)
        
        # Log area
        log_frame = ttk.LabelFrame(self.dashboard_frame, text="Logs", padding=10)
        log_frame.pack(fill='both', expand=True, pady=5)
        
        self.log_area = scrolledtext.ScrolledText(log_frame, height=8, state='disabled')
        self.log_area.pack(fill='both', expand=True)
    
    def show_login(self):
        """Show login frame"""
        self.dashboard_frame.pack_forget()
        self.login_frame.pack(fill='both', expand=True)
    
    def show_dashboard(self):
        """Show dashboard frame"""
        self.login_frame.pack_forget()
        self.dashboard_frame.pack(fill='both', expand=True)
    
    def connect(self):
        """Connect to server as admin"""
        token = self.token_var.get().strip()
        if not token:
            self.login_status.config(text="Token requis", foreground='red')
            return
        
        self.connect_btn.config(state='disabled')
        self.login_status.config(text="Connexion...", foreground='blue')
        
        # Connect in thread
        threading.Thread(target=self._connect_thread, args=(token,), daemon=True).start()
    
    def _connect_thread(self, token):
        """Thread for connection"""
        try:
            self.socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.socket.connect(('localhost', 5000))
            
            # Authenticate
            auth_msg = Protocol.build_admin_auth(token)
            self.socket.sendall(auth_msg)
            
            # Wait for response
            header = self._recv_exact(Protocol.HEADER_SIZE)
            if not header:
                raise Exception("No response")
            
            payload_size, msg_type = Protocol.decode_header(header)
            payload = self._recv_exact(payload_size) if payload_size > 0 else b''
            
            if msg_type == MessageType.ACK_ADMIN_AUTH:
                status, message = Protocol.parse_ack_admin_auth(payload)
                if status == 0:
                    self.authenticated = True
                    self.running = True
                    self.root.after(0, lambda: self._on_connected())
                    # Start receive loop
                    threading.Thread(target=self._receive_loop, daemon=True).start()
                else:
                    raise Exception(f"Auth failed: {message}")
            elif msg_type == MessageType.ERROR:
                error_code, message = Protocol.parse_error(payload)
                raise Exception(f"Auth error: {message}")
            else:
                raise Exception("Unexpected response")
                
        except Exception as e:
            self.root.after(0, lambda err=str(e): self._on_connect_error(err))
    
    def _on_connected(self):
        """Called when connected and authenticated"""
        self.show_dashboard()
        self.log("Connecté au serveur en tant qu'admin")
        self.refresh_clients()
    
    def _on_connect_error(self, error):
        """Called when connection failed"""
        self.login_status.config(text=f"Erreur: {error}", foreground='red')
        self.connect_btn.config(state='normal')
    
    def refresh_clients(self):
        """Refresh clients list"""
        if not self.authenticated or not self.socket:
            return
        
        try:
            list_msg = Protocol.build_admin_list()
            self.socket.sendall(list_msg)
            self.log("Demande de liste des clients envoyée...")
        except Exception as e:
            self.log(f"Erreur refresh: {e}")
    
    def kick_selected(self):
        """Kick selected client"""
        selected = self.clients_tree.selection()
        if not selected:
            messagebox.showwarning("Sélection", "Sélectionnez un client à kicker")
            return
        
        item = selected[0]
        pseudo = self.clients_tree.item(item, 'values')[0]
        
        if messagebox.askyesno("Confirmation", f"Kicker {pseudo} ?"):
            self._kick_user(pseudo)
    
    def _kick_user(self, pseudo):
        """Send kick command"""
        if not self.authenticated or not self.socket:
            return
        
        try:
            kick_msg = Protocol.build_admin_kick(pseudo, "Kicked by admin")
            self.socket.sendall(kick_msg)
            self.log(f"Kick envoyé pour {pseudo}")
        except Exception as e:
            self.log(f"Erreur kick: {e}")
    
    def _receive_loop(self):
        """Background thread for receiving messages"""
        while self.running and self.authenticated:
            try:
                header = self._recv_exact(Protocol.HEADER_SIZE)
                if not header:
                    break
                
                payload_size, msg_type = Protocol.decode_header(header)
                payload = self._recv_exact(payload_size) if payload_size > 0 else b''
                
                # Handle message in main thread
                self.root.after(0, lambda: self._handle_message(msg_type, payload))
                
            except Exception as e:
                if self.running:
                    self.log(f"Erreur réception: {e}")
                break
        
        self.running = False
    
    def _handle_message(self, msg_type, payload):
        """Handle incoming message"""
        try:
            if msg_type == MessageType.ADMIN_INFO:
                clients = Protocol.parse_admin_info(payload)
                self._update_clients_list(clients)
                self.log(f"Liste mise à jour: {len(clients)} clients")
            elif msg_type == MessageType.KICKED:
                # If admin gets kicked? unlikely
                pass
            # Add other admin messages if needed
        except Exception as e:
            self.log(f"Erreur traitement message: {e}")
    
    def _update_clients_list(self, clients):
        """Update the clients treeview"""
        # Clear existing
        for item in self.clients_tree.get_children():
            self.clients_tree.delete(item)
        
        # Add new
        for client in clients:
            pseudo = client.get('pseudo', '')
            room = client.get('room', '')
            ip = 'N/A'  # Not in the message
            self.clients_tree.insert('', 'end', values=(pseudo, room, ip, 'Kick'))
        
        # Update stats
        self.stats_label.config(text=f"Clients connectés: {len(clients)}")
    
    def _recv_exact(self, size):
        """Receive exactly size bytes"""
        data = b''
        while len(data) < size:
            chunk = self.socket.recv(size - len(data))
            if not chunk:
                return None
            data += chunk
        return data
    
    def log(self, message):
        """Add message to log"""
        self.log_area.config(state='normal')
        self.log_area.insert(tk.END, f"[{datetime.datetime.now().strftime('%H:%M:%S')}] {message}\n")
        self.log_area.see(tk.END)
        self.log_area.config(state='disabled')
    
    def on_closing(self):
        """Handle window close"""
        self.running = False
        if self.socket:
            try:
                self.socket.close()
            except:
                pass
        self.root.destroy()


if __name__ == "__main__":
    app = AdminGUI()
    app.root.mainloop()