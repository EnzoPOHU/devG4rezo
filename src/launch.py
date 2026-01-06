"""
G4Rezo Chat - Lanceur principal
Lance le serveur et ouvre l'interface client
"""

import subprocess
import sys
import os
import time
import threading

def main():
    # Chemin du dossier src
    src_dir = os.path.dirname(os.path.abspath(__file__))
    
    print("=" * 50)
    print("       🌐 G4Rezo Chat - Lanceur")
    print("=" * 50)
    print()
    
    # 1. Démarrer le serveur en arrière-plan
    print("🚀 Démarrage du serveur...")
    server_process = subprocess.Popen(
        [sys.executable, os.path.join(src_dir, "server.py")],
        cwd=src_dir,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == 'win32' else 0
    )
    
    # Attendre que le serveur démarre
    time.sleep(1)
    
    if server_process.poll() is not None:
        print("❌ Erreur: Le serveur n'a pas pu démarrer")
        return
    
    print("✅ Serveur démarré sur localhost:5000")
    print()
    
    # 2. Lancer l'interface client
    print("🖥️  Ouverture de l'interface client...")
    print()
    print("=" * 50)
    print("  Pour arrêter, fermez cette fenêtre")
    print("=" * 50)
    
    try:
        # Lancer le client GUI (bloquant)
        client_process = subprocess.Popen(
            [sys.executable, os.path.join(src_dir, "gui_client.py")],
            cwd=src_dir
        )
        
        # Attendre que le client se ferme
        client_process.wait()
        
    except KeyboardInterrupt:
        pass
    finally:
        # Arrêter le serveur
        print("\n🛑 Arrêt du serveur...")
        server_process.terminate()
        try:
            server_process.wait(timeout=3)
        except:
            server_process.kill()
        print("✅ Serveur arrêté")


if __name__ == "__main__":
    main()
