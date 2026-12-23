# Réservation de bureaux partagés – solution auto-hébergée pour le flex office

[English](README.md) · [Deutsch](README.de.md) · **Français** · [Español](README.es.md) · [Italiano](README.it.md) · [Português (Brasil)](README.pt-BR.md)

**Système open source de réservation de bureaux pour les espaces de travail partagés** (flex office,
desk sharing, hot desking) : le personnel réserve sa place sur un plan interactif et
l’administration dessine les plans dans un éditeur graphique. Il fonctionne sur votre propre serveur
avec Docker Compose, avec connexion par Active Directory (LDAP, SSO Kerberos) ou comptes locaux.
Présentation pour la direction : [vue d’ensemble des fonctionnalités](docs/en/FEATURES.md) (en anglais).

![Page de réservation avec les réservations du jour, la présence, le choix de la date et le plan d’un couloir](docs/bilder/en-buchen.png)

<table>
<tr>
<td width="40%" valign="top"><img src="docs/bilder/en-editor.png" alt="Éditeur graphique de plans avec une salle sélectionnée et ses propriétés"></td>
<td width="37%" valign="top"><img src="docs/bilder/en-meine-buchungen.png" alt="Mes réservations : liste permettant d’annuler ou d’ajouter au calendrier"><br><img src="docs/bilder/en-einstellungen.png" alt="Administration : paramètres de réservation et du système"></td>
<td width="23%" valign="top"><img src="docs/bilder/en-handy.png" alt="Page de réservation sur un téléphone"></td>
</tr>
<tr><td align="center">Éditeur de plans</td><td align="center">Mes réservations et paramètres</td><td align="center">Sur un téléphone</td></tr>
</table>

## Fonctionnalités

### Réservation

- **Plan interactif** avec zoom ; chaque bureau indique son état par une couleur et un texte
- **Vue en liste** avec recherche et filtres : deux écrans, station d’accueil, réglable en hauteur, webcam, vidéoprojecteur, bureau individuel
- Réservation à la journée ou à l’heure – pour soi, pour des collègues ou pour des personnes externes
- **Réservations en série** aux jours choisis, toutes les une à quatre semaines, avec aperçu
- « Mes réservations » avec annulation, **fichier ou abonnement de calendrier**, e-mails de rappel
- **Liste de présence** facultative avec numéro de salle, effacée chaque nuit

### Éditeur de plans

- Dessiner les bureaux **à l’échelle** : salles au nombre d’angles libre, couloirs, murs, portes, fenêtres, mobilier – plus de 50 types d’objets, plus les vôtres avec image
- Glisser-déposer avec **magnétisme, lignes de repère, alignement et espacement régulier**, même dans les salles en biais
- Valeurs exactes en mètres et en degrés, sélection multiple, copier-coller, annulation
- Contrôle du plan : bureaux uniquement dans les salles, aucun meuble superposé
- **Brouillons** visibles seulement une fois publiés ; import et export en JSON

### Sites et calendrier

- Sites, étages et zones ; chaque site a son **pays, sa région et son fuseau horaire**
- **Jours fériés** de plus de 200 pays, complétés par vos propres jours chômés
- Heures réservables, délai maximal de réservation et limites quotidiennes configurables

### Administration

- Utilisateurs, **rôles avec droits individuels** et association de groupes Active Directory
- **Postes attitrés** pour certaines personnes, catalogue d’équipements, tables de réunion
- **Taux d’occupation** par zone et par jour de la semaine, sans données personnelles
- Suggestions avec vote (facultatif, activable par rôle), signalements d’erreurs avec captures d’écran
- Serveur de messagerie, y compris avec certificat client ; paramètres exportables et importables
- Votre propre **logo**, mentions légales et politique de confidentialité ; **antivirus** (ClamAV) en option pour les images importées

### Connexion

- Comptes locaux avec réinitialisation du mot de passe par e-mail
- **Active Directory** via LDAP/LDAPS et **authentification unique Windows** (Kerberos)

### Sécurité, protection des données et accessibilité

- Mots de passe hachés avec Argon2, sessions côté serveur, protection CSRF, politique de sécurité du contenu stricte, blocage après plusieurs échecs
- Protection des données par défaut : noms masquables, réservations supprimées 30 jours après leur fin, aucun chargement depuis des serveurs tiers
- Conçu selon les **WCAG 2.1 AA** et la BITV 2.0 (règlement allemand sur l’accessibilité) ; fonctionne sur ordinateur et smartphone
- **Six langues** : français, anglais, allemand, espagnol, italien, portugais (Brésil) – au choix par personne, par rôle ou pour l’installation

## Architecture

| Conteneur | Technologie | Rôle |
|-----------|------------|---------|
| `frontend` | nginx + application web statique (HTML/CSS/JS, modules ES) | Interface utilisateur, proxy inverse vers l’API |
| `backend` | Python 3.12, FastAPI, SQLAlchemy | API REST, authentification, logique métier |
| `db` | PostgreSQL 16 (open source) | Stockage des données |

## Démarrage rapide

```bash
git clone https://github.com/laserrapt0r/desk-booking-system.git
cd desk-booking-system
cp .env.example .env       # définir les trois mots de passe/clés dans ce fichier !
docker compose up -d --build
```

Application : **http://localhost:8080** – pour la première connexion et l’exploitation courante, voir
[docs/en/OPERATIONS.md](docs/en/OPERATIONS.md) (en anglais ; mot de passe initial, sauvegarde, HTTPS, Kerberos).

Définissez `APP_LANGUAGE=fr` dans `.env` avant le premier démarrage pour obtenir des données d’exemple en
français et le français comme langue par défaut ; sinon, les données d’exemple sont en allemand.
`TIMEZONE` définit le fuseau horaire (par défaut `Europe/Berlin`, en France `Europe/Paris`) ; chaque site
peut avoir le sien.

Au premier démarrage, deux couloirs d’exemple de 14 salles chacun sont créés. Vous pouvez les modifier dans
l’éditeur graphique, sous *Administration*.

## Documentation

- [Guide de l’utilisateur](docs/fr/GUIDE_UTILISATEUR.md) – utilisation courante (dans l’application sous « Aide », pour tout le monde)
- [Guide de l’administrateur](docs/fr/GUIDE_ADMINISTRATEUR.md) – administration dans l’application (visible uniquement par les administrateurs)
- [Manuel d’exploitation](docs/en/OPERATIONS.md) (en anglais) – installation et exploitation du système
- [Exigences](docs/en/REQUIREMENTS.md) · [User stories](docs/en/USER_STORIES.md) · [Référence du code source](docs/en/SOURCE_REFERENCE.md) (en anglais)
- [Journal des modifications](docs/en/CHANGELOG.md) · [Licences tierces](docs/en/LICENCES.md) (en anglais)
- [Tests](tests/README.md) (en allemand) – plus de 300 tests automatisés (API, connexion LDAP/Kerberos, navigateur)

## Remarque sur l’IA

Ce logiciel a été développé avec l’aide de l’**intelligence artificielle** : une grande partie du code
source, des tests et de la documentation a été écrite et vérifiée par Claude (Anthropic) selon les
instructions du responsable du projet ; cette participation figure dans l’historique Git. Des tests
automatisés et des contrôles de sécurité sont exécutés à chaque modification. Le code généré par IA peut
néanmoins contenir des erreurs : effectuez vos propres vérifications avant de l’utiliser avec des données réelles.
Cette traduction a elle aussi été réalisée par IA.

L’**application elle-même ne contient aucune fonction d’IA** et n’envoie aucune donnée à des services d’IA.

## Licence

Ce projet est publié sous [licence MIT](LICENSE) : vous pouvez l’utiliser, le modifier et le redistribuer
librement, y compris à des fins commerciales, à condition de conserver le texte de la licence. Aucune garantie
n’est fournie.

Signalisation de secours et d’incendie selon l’ISO 7010 : Wikimedia Commons, par MaxxL, AnonMoos, M!dgard et
Clemenspool (domaine public ou CC0), voir [pictogrammes](docs/en/LICENCES.md#pictograms) (en anglais).

Les composants tiers sont soumis à leurs propres licences, pour la plupart permissives (MIT, BSD, Apache-2.0,
ISC, PostgreSQL License) ; `ldap3` et `psycopg` sont sous **LGPL-3.0**. Liste complète et points à respecter en
cas de redistribution : [docs/en/LICENCES.md](docs/en/LICENCES.md) (en anglais).
