# G4Rezo - Application de Chat

## Description
Application de chat en réseau utilisant des sockets TCP Python avec un protocole custom.

## Structure du Projet
```
├── PROTOCOL.md          # Documentation du protocole
├── README.md            # Ce fichier
├── src/
│   ├── protocol.py      # Implémentation du protocole
│   ├── client.py        # Client de chat
│   ├── server.py        # Serveur de chat
│   └── admin_dashboard.py # Dashboard admin
└── tests/
    └── test_protocol.py # Tests unitaires
```

## Installation

```bash
# Cloner le projet
git clone <repo-url>
cd devG4rezo

# Aucune dépendance externe requise (Python 3.8+)
```

## Utilisation

### Lancer le serveur
```bash
python src/server.py
```

### Lancer un client
```bash
python src/client.py
```

## Tests

```bash
python -m pytest tests/
# ou
python -m unittest discover tests/
```

## Équipe

- Lomudru (Killian)
- EnzoPOHU (Enzo)
- julien951 (Julien)
- elcrmt (Eliott)
