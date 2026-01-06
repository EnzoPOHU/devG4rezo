# Protocole de Communication G4Rezo

## Description
Ce document décrit le protocole de communication utilisé pour l'application de chat G4Rezo.
Le protocole est conçu pour être réutilisable et indépendant de l'application.

## Format des Messages

### Structure Générale
```
[TAILLE:4 octets][TYPE:2 octets][PAYLOAD:variable]
```

- **TAILLE** : Entier 32 bits (4 octets) en big-endian représentant la taille totale du message (hors champ TAILLE)
- **TYPE** : Code sur 2 octets identifiant le type de message
- **PAYLOAD** : Données variables selon le type de message

## Types de Messages

### Messages Client → Serveur

| Code | Type | Description | Format Payload |
|------|------|-------------|----------------|
| 01 | CONNECT | Connexion initiale | `pseudo_length:1 + pseudo:variable` |
| 02 | JOIN_ROOM | Rejoindre une room | `room_length:1 + room_name:variable` |
| 03 | LEAVE_ROOM | Quitter une room | `room_length:1 + room_name:variable` |
| 04 | MSG_ROOM | Message à la room | `msg_length:2 + message:variable` |
| 05 | MSG_PRIVATE | Message privé | `target_length:1 + target:variable + msg_length:2 + message:variable` |
| 06 | LIST_ROOMS | Lister les rooms | (vide) |
| 07 | LIST_USERS | Lister les utilisateurs | `room_length:1 + room_name:variable` |
| 08 | DISCONNECT | Déconnexion | (vide) |
| 09 | P2P_REQUEST | Demande connexion P2P | `target_length:1 + target:variable` |
| 0A | P2P_ACCEPT | Accepter P2P | `target_length:1 + target:variable` |
| 0B | P2P_REFUSE | Refuser P2P | `target_length:1 + target:variable` |

### Messages Serveur → Client

| Code | Type | Description | Format Payload |
|------|------|-------------|----------------|
| 81 | ACK_CONNECT | Confirmation connexion | `status:1 + msg_length:2 + message:variable` |
| 82 | ACK_JOIN | Confirmation join room | `status:1 + msg_length:2 + message:variable` |
| 83 | ACK_LEAVE | Confirmation leave room | `status:1` |
| 84 | RECV_MSG | Message reçu | `sender_length:1 + sender:variable + msg_length:2 + message:variable` |
| 85 | RECV_PRIVATE | Message privé reçu | `sender_length:1 + sender:variable + msg_length:2 + message:variable` |
| 86 | ROOM_LIST | Liste des rooms | `count:2 + [room_length:1 + room_name:variable]*` |
| 87 | USER_LIST | Liste des utilisateurs | `count:2 + [user_length:1 + username:variable]*` |
| 88 | USER_JOINED | Utilisateur connecté | `user_length:1 + username:variable` |
| 89 | USER_LEFT | Utilisateur déconnecté | `user_length:1 + username:variable` |
| 8A | ERROR | Erreur | `error_code:1 + msg_length:2 + message:variable` |
| 8B | BROADCAST | Message broadcast | `type:1 + msg_length:2 + message:variable` |
| 8C | P2P_INFO | Info connexion P2P | `ip_length:1 + ip:variable + port:2` |
| 8D | KICKED | Utilisateur kické | `reason_length:2 + reason:variable` |
| 8E | REDIRECT | Redirection serveur | `ip_length:1 + ip:variable + port:2` |

### Messages Admin

| Code | Type | Description | Format Payload |
|------|------|-------------|----------------|
| A1 | ADMIN_AUTH | Authentification admin | `password_length:1 + password:variable` |
| A2 | ADMIN_KICK | Kicker utilisateur | `target_length:1 + target:variable + reason_length:2 + reason:variable` |
| A3 | ADMIN_BROADCAST | Broadcast message | `type:1 + target_length:1 + target:variable + msg_length:2 + message:variable` |
| A4 | ADMIN_LIST | Liste clients | (vide) |
| A5 | ADMIN_INFO | Info client | `client_id:4 + pseudo_length:1 + pseudo:variable + room_length:1 + room:variable + ip_length:1 + ip:variable + port:2` |

## Codes d'Erreur

| Code | Description |
|------|-------------|
| 01 | Pseudo déjà utilisé |
| 02 | Room inexistante |
| 03 | Utilisateur non trouvé |
| 04 | Non autorisé |
| 05 | Format invalide |
| 06 | Serveur plein |
| 07 | Connexion refusée |

## Types de Broadcast

| Code | Description |
|------|-------------|
| 01 | Tous les clients (ALL) |
| 02 | Room spécifique (ROOM) |
| 03 | Message privé (MP) |

## Séquences

### Connexion Standard
```
Client                          Serveur
  |                                |
  |------- CONNECT(pseudo) ------->|
  |<------ ACK_CONNECT ------------|
  |------- JOIN_ROOM(room) ------->|
  |<------ ACK_JOIN ---------------|
  |                                |
```

### Établissement P2P
```
Client A        Serveur         Client B
  |                |                |
  |-- P2P_REQUEST->|                |
  |                |--P2P_REQUEST-->|
  |                |<--P2P_ACCEPT---|
  |<--P2P_INFO-----|--P2P_INFO----->|
  |                |                |
  |<========= Connexion P2P =======>|
```

### État Intermédiaire (Séquence)
```
Client                          Serveur
  |                                |
  |------- MSG_SEQUENCE_START ---->|
  |<------ ACK_SEQUENCE -----------|  (état bloquant)
  |------- MSG_SEQUENCE_DATA ----->|
  |------- MSG_SEQUENCE_END ------>|
  |<------ ACK_COMPLETE -----------|
  |                                |
```

## Règles de Validation

1. **Strict en émission** : Le client/serveur doit toujours envoyer des messages conformes au protocole
2. **Laxiste en réception** : Le récepteur doit gérer gracieusement les messages malformés
3. **Taille maximale** : Un message ne peut pas dépasser 65535 octets (payload)
4. **Pseudo** : Entre 3 et 32 caractères alphanumériques
5. **Room** : Entre 1 et 64 caractères alphanumériques + underscore

## Notes d'Implémentation

- Tous les entiers sont en big-endian (network byte order)
- Les chaînes de caractères sont encodées en UTF-8
- Le JSON est autorisé uniquement dans le payload, jamais pour le protocole lui-même
- La connexion TCP doit rester ouverte pendant toute la session
