# Guide d’administration – Réservation de bureaux partagés

Ce guide décrit l’**administration au sein de l’application**. Il s’adresse aux utilisateurs
disposant d’autorisations d’administration et est accessible dans le système sous **Aide**.
(La documentation technique d’exploitation – installation, serveur, sauvegarde – ne fait pas partie
de l’application ; elle se trouve auprès de l’équipe technique.)

Toutes les rubriques sont accessibles depuis l’entrée de menu **Administration**.

---

## 1. Vue d’ensemble

Le tableau de bord affiche des chiffres clés (utilisateurs, zones actives, bureaux, réservations du
jour) et contient des liens vers toutes les rubriques d’administration.

## 2. Gestion des utilisateurs

- **Créer des utilisateurs locaux** : nom d’utilisateur, nom affiché, e-mail (facultatif, avec
  vérification du format), mot de passe (10 caractères minimum ; enregistré uniquement sous forme de
  hachage) et rôles.
- **Modifier** : vous pouvez modifier le nom affiché et l’e-mail (tous deux uniquement pour les
  comptes locaux, sinon ils proviennent de l’AD), les rôles et l’état actif ; pour les comptes locaux,
  vous pouvez définir un **nouveau mot de passe** (réinitialisation). Toutes les sessions en cours du
  compte sont alors fermées.
- Les **utilisateurs AD** apparaissent automatiquement après leur première connexion. Leurs mots de
  passe et leurs données de base sont gérés dans Active Directory ; leurs rôles leur sont attribués
  par les correspondances de groupes AD (voir ci-dessous).
- Vous ne pouvez ni supprimer ni désactiver votre propre compte.
- Il doit rester au moins un **administrateur complet** actif (les trois autorisations
  d’administration) dont les autorisations ne dépendent pas de l’AD : un compte local ou un compte AD
  avec un rôle attribué manuellement. Les modifications d’utilisateurs ou de rôles qui feraient
  disparaître le dernier sont refusées.
- **Supprimer** ou **désactiver** un utilisateur annule ses réservations en cours et à venir (les
  bureaux redeviennent libres). La désactivation ferme en outre immédiatement toutes ses sessions et
  invalide les liens de réinitialisation du mot de passe encore ouverts ; après une réactivation, une
  nouvelle connexion est nécessaire. Les postes attitrés restent attribués.

## 3. Rôles, autorisations et groupes AD

Les autorisations sont accordées au moyen de **rôles** :

| Autorisation | Signification |
|--------------|---------------|
| Réserver des bureaux | Créer des réservations pour soi-même |
| Réserver pour d’autres personnes (utilisateurs AD et externes) | Créer des réservations pour des utilisateurs AD et des personnes externes (n’a d’effet qu’avec « Réserver des bureaux ») |
| Créer des réservations en série (en plus du droit de réserver) | Réserver plusieurs dates à la fois (n’a d’effet qu’avec « Réserver des bureaux »). Incluse au départ dans tous les rôles |
| Consulter la liste de présence (nécessaire uniquement si elle est réservée aux rôles autorisés) | N’a d’importance que si la liste est réservée aux rôles autorisés (section 6) |
| Consulter et proposer des suggestions, voter | Affiche la partie « Suggestions » sur la page Feedback. **Incluse au départ dans aucun rôle** |
| Gérer les zones, les bureaux et l’éditeur de plan ; consulter et annuler toutes les réservations | Gérer les couloirs/zones, les salles et les bureaux ; **en outre, consulter toutes les réservations avec les noms** (même si « Afficher qui a réservé un bureau » est désactivé) **et les annuler** |
| Gérer les utilisateurs, les rôles et les correspondances de groupes AD | Gestion des utilisateurs et des autorisations |
| Gérer les paramètres système (réservation, LDAP, e-mail, caractéristiques) | Règles de réservation, LDAP, e-mail, caractéristiques ; en outre signalements et suggestions |

Les rôles prédéfinis sont **Administrateur**, **Gestionnaire des réservations** et **Utilisateur** (rôles
système : ils ne peuvent être ni supprimés ni renommés et, à l’exception de « Créer des réservations en
série » et de l’autorisation relative aux suggestions, leurs autorisations peuvent seulement être complétées, pas retirées – ces rôles sont référencés
par leur nom, par exemple comme rôle par défaut des utilisateurs AD).
Vous pouvez définir librement vos propres rôles. Un rôle ne peut être renommé que par une personne
possédant elle-même toutes les autorisations d’administration de ce rôle ; le rôle actuellement défini
comme rôle par défaut des utilisateurs AD ne peut être ni supprimé ni renommé (choisissez d’abord un
autre rôle par défaut).

**Désactiver les réservations en série :** décochez « Créer des réservations en série » dans les rôles concernés ;
cela est aussi possible pour les rôles système. Les autorisations de plusieurs rôles
s’additionnent : toute personne qui possède cette autorisation par l’un de ses rôles peut réserver des séries. Les
dates déjà réservées sont conservées.

**Activer les suggestions :** les suggestions sont désactivées au départ, y compris après une mise à jour depuis une
version antérieure. Cochez « Consulter et proposer des suggestions, voter » dans les rôles concernés. Le rôle
Administrateur en a aussi besoin pour gérer les suggestions. Sans cette autorisation, la page Feedback n’affiche que
la partie consacrée aux signalements. Les suggestions et les votes existants sont conservés.

**Imposer une langue :** dans le formulaire du rôle, vous pouvez définir une langue pour tous les utilisateurs du
rôle. Elle s’applique à l’interface, aux e-mails et à l’abonnement au calendrier, et le choix dans le profil est
verrouillé. Pour les personnes connectées, la langue change au prochain chargement de page. Avec *Ne pas imposer*,
c’est le choix fait dans le profil qui s’applique, sinon la valeur par défaut de la section 6 (à la livraison, la
langue du navigateur). Si plusieurs rôles d’une personne imposent des langues différentes, celle du premier rôle par
ordre alphabétique s’applique. Avant la connexion, la langue imposée ne peut pas prendre effet.

**Paramètres critiques pour la sécurité réservés aux administrateurs complets :** seules les personnes
possédant **toutes** les autorisations d’administration peuvent **modifier** les paramètres LDAP et
Kerberos (y compris le keytab), le serveur de messagerie, le port, le chiffrement, les identifiants et le
certificat client, l’URL de base ainsi que la sécurité des cookies – y compris par l’import de
paramètres. Sinon, quiconque contrôle ces paramètres pourrait accéder à n’importe quel compte au moyen de
son propre serveur d’authentification ou de messagerie. Le test de connexion LDAP et l’e-mail de test
sont eux aussi réservés aux administrateurs complets ; leurs messages d’erreur n’indiquent que le type
d’erreur, les détails figurent dans le journal du backend.

**Protection contre l’élévation de privilèges :** vous ne pouvez accorder ou retirer que des
autorisations d’administration que vous possédez vous-même – cela vaut pour les rôles, l’attribution de
rôles aux utilisateurs, les correspondances de groupes AD et le rôle par défaut. Vous ne pouvez ni
modifier ni supprimer les comptes dotés d’autorisations d’administration que vous n’avez pas vous-même
(p. ex. un administrateur complet), ni réinitialiser leur mot de passe. Les gestionnaires d’utilisateurs
peuvent toujours gérer librement les utilisateurs ordinaires et les autorisations de réservation
(réserver, réserver pour d’autres personnes). Une personne qui ne possède que l’autorisation « Gérer les
utilisateurs, les rôles et les correspondances de groupes AD » ne peut donc pas se nommer elle-même
administrateur complet.

**Groupes AD → rôles :** saisissez un groupe AD (DN complet ou seulement le nom du groupe/CN) et
choisissez le rôle. À chaque connexion, les utilisateurs AD reçoivent automatiquement les rôles
**associés** à leurs groupes – et les perdent lorsqu’un groupe disparaît. Les rôles attribués
**manuellement** (sous *Utilisateurs*) ne sont pas concernés par cette synchronisation et sont conservés
lors des connexions – même si le même rôle découle plus tard aussi d’un groupe.
Seules les appartenances **directes** (`memberOf`) sont prises en compte, pas les groupes imbriqués ni
le groupe principal (généralement « Utilisateurs du domaine »).
Sans correspondance de groupe, c’est le **rôle par défaut** configuré qui s’applique (voir les paramètres
LDAP). Il est conservé même si vous attribuez manuellement d’autres rôles à l’utilisateur. Si vous ne le
souhaitez pas, retirez-le à l’utilisateur : tant que celui-ci possède un autre rôle, le rôle par défaut
n’est pas rétabli à la connexion.

## 3a. Sites et étages

Sous *Sites*, vous représentez la structure des bâtiments : les **sites** (adresse facultative, nom
par défaut « Site ») contiennent des **étages** (nom libre, nom par défaut « Étage », unique sur un même site). Les boutons
fléchés permettent de modifier l’ordre. L’association d’un couloir à un étage et son ordre se
définissent sous *Zones* ; la page de réservation trie les zones en conséquence (site · étage –
couloir).

Pour chaque site, vous pouvez en outre définir :
- **Pays** et **Région** : ils déterminent les jours fériés légaux affichés lors de la réservation. Sans
  indication, c’est la sélection faite sous *Réservation et système* qui s’applique. Les jours fériés communaux
  et ceux qui ne valent que dans certaines parties d’une région peuvent manquer ; au besoin, saisissez-les comme
  jours fériés personnalisés.
- **Fuseau horaire** : il est proposé en fonction du pays ; pour les pays comptant plusieurs fuseaux horaires,
  veuillez vérifier la proposition. Sans indication, c’est le fuseau horaire de l’installation qui s’applique
  (`TIMEZONE`, voir le manuel d’exploitation).

Les réservations s’entendent toujours à l’**heure locale du site** et ne sont converties pour personne. La notion
d’« aujourd’hui », l’horizon de réservation, les e-mails de rappel et la remise à zéro quotidienne de la liste de
présence suivent eux aussi cette heure. Si vous changez le fuseau horaire ou associez une zone à un autre site, les
réservations existantes conservent leur heure : 8:00 reste 8:00. La plage horaire réservable (p. ex. de 6 h à 20 h)
est la même pour tous les sites.

## 4. Couloirs/zones et éditeur graphique

Sous **Zones**, vous gérez les zones réservables (typiquement un **couloir** avec des salles) :
nom, identifiant (code court), description, association à un site/étage, active/inactive.
« Éditeur graphique » ouvre le plan.

### 4.1 Principes de base

- La **désactivation** d’une zone ayant des réservations en cours ou à venir doit être confirmée ;
  ces réservations sont alors annulées.
- Une zone comporte un **couloir** au milieu et des **salles** sur les côtés.
  Le couloir peut **former un coude**, et il n’est pas nécessaire qu’il y ait des salles partout.
- **Échelle :** 1 m = 100 px. L’éditeur offre une **surface libre** : vous pouvez dessiner dans
  **toutes les directions** ; la surface affichée s’agrandit et se réduit automatiquement selon le
  contenu.
- Les **bureaux** ne peuvent être placés qu’**à l’intérieur des salles** ; bureaux, tables, armoires et
  casiers **ne doivent pas se chevaucher** – les positions non valides sont marquées en rouge et
  annulées lorsque vous relâchez l’objet ; la vérification a également lieu à l’enregistrement.
  C’est le **centre** du bureau qui compte ; si le bureau traverse un mur, il est **marqué en orange**
  (simple indication). Lorsqu’une salle est déformée ou réduite, ses bureaux restent en place ; si l’un
  d’eux ne se trouve plus dans aucune salle, il est **marqué en rouge** jusqu’à ce qu’il soit déplacé ou
  que la salle soit adaptée.
- **Taille :** un plan peut mesurer au maximum **200 m × 200 m**, marge comprise ; si les objets sont
  plus éloignés les uns des autres, l’éditeur le signale à l’enregistrement.

### 4.2 Objets

La barre d’outils permet d’ajouter les objets suivants : **Salle, Bureau, Table de réunion,
Section de couloir, Mur, Porte, Fenêtre, Armoire, Bloc de casiers, Armoire à fournitures, Photocopieur,
Serveur, Escalier, Ascenseur, Extincteur, Défibrillateur, Trousse de premiers secours, Fontaine à eau,
Kitchenette, Machine à café, Réfrigérateur, Lave-vaisselle, WC femmes, WC hommes,
WC accessibles, Douche, Issue de secours à gauche/à droite (panneaux de secours verts, infobulle
active par défaut), Système de visio, Baby-foot, Destructeur de documents, Libellé**
(le menu contextuel « Ajouter ici : » de l’éditeur propose les mêmes objets par ordre alphabétique).
Les objets de cuisine peuvent être placés librement (p. ex. la machine à café sur la
kitchenette) ; le destructeur de documents est soumis, comme les armoires, au contrôle de chevauchement.
Les sections de couloir sont toujours affichées sous tous les autres objets.
Une **couleur** peut être définie pour chaque objet – à l’exception des panneaux
normalisés (extincteur, défibrillateur, trousse de premiers secours, issue de secours à gauche/à droite,
WC femmes/hommes/accessibles) ; les dimensions par défaut des nouveaux objets se définissent
sous l’entrée de menu *Objets*.

La palette est divisée en groupes que vous pouvez déplier et replier ; le navigateur s’en souvient. Elle contient aussi
d’autres **panneaux de sécurité** (Alarme incendie, Robinet d’incendie armé, Point de rassemblement, Téléphone d’urgence,
Rince-œil, Douche de sécurité) et des **pictogrammes** (Accueil, Vestiaire, Cabine téléphonique, Salle de repos, Cantine,
Bibliothèque, Service courrier, Tableau d’affichage, Distributeur d’en-cas, Distributeur de boissons, Plante, Poubelle,
Recyclage, WC mixtes, Stationnement vélos, Parking, Borne de recharge). Leur couleur n’est pas réglable, ils se placent
librement et apparaissent dans la légende du plan de réservation dès que la zone en contient. S’il vous manque quelque
chose, créez des **objets personnalisés** ([section 4a](#4a-objets-dimensions-et-infobulle)).

- **Tables de réunion** : « Réservable (actif) » détermine si elles peuvent être réservées.
- **Salles** : saisissez un **numéro de salle** pour chaque salle (il apparaît sur le plan et dans la
  liste des bureaux de la page de réservation). Les numéros de salle sont propres aux salles – sous
  *Zones*, les couloirs/zones ne reçoivent qu’un **identifiant** (code court). La propriété
  **« Vidéoprojecteur disponible »** est indiquée sur le plan (symbole de projecteur). Avec **« Afficher
  la surface de la salle (m²) »**, vous choisissez pour chaque salle si la surface calculée à partir de la
  longueur des murs apparaît sur le plan (par défaut : oui).
- **Postes attitrés** : dans les propriétés du bureau, saisissez un nom d’utilisateur sous
  **« Poste attitré de »** (local ou AD, avec suggestions). La place est alors attribuée de façon
  permanente et exclue de la réservation libre ; champ vide = bureau partagé.
- **Supprimer un bureau** : à l’enregistrement, les bureaux retirés sont **supprimés avec toutes leurs
  réservations**. S’il existe des réservations pour aujourd’hui ou à venir, un **avertissement**
  s’affiche au préalable et vous devez le confirmer expressément.

### 4.3 Utilisation

- **Insérer :** ajoutez de nouveaux objets avec la **barre d’outils** ou par un
  **clic droit sur la surface de dessin** (menu contextuel) – avec le clic droit, l’objet est créé
  **à l’endroit du clic** (les règles de placement sont vérifiées).
  Lors d’une insertion avec la barre d’outils, la page défile automatiquement jusqu’à la surface de
  dessin et la vue se centre sur le nouvel objet (le niveau de zoom est conservé).
- **Sélection multiple :** **Ctrl+clic** (macOS : Cmd ; ou **Maj+clic**) sélectionne plusieurs objets
  (un nouveau clic désélectionne).
  La sélection se déplace d’un bloc (en faisant glisser l’un de ses objets ou avec les touches
  fléchées) et se supprime d’un bloc avec **Suppr** (après confirmation) ; les propriétés sont alors
  grisées. Le **cadre de sélection** est plus rapide : **Maj + glisser** sur une zone vide ajoute à la
  sélection tous les objets situés dans le cadre – le mobilier si son centre s’y trouve, les salles,
  couloirs et murs seulement s’ils y sont entièrement.
- **Aligner pendant le déplacement :** le mobilier s’aligne sur les bords et les centres du mobilier voisin ainsi
  que sur les murs et le centre de sa salle ; des **lignes guides** de couleur montrent sur quoi. Le calcul se fait
  selon la rotation de l’objet déplacé : dans une salle oblique, « à la même hauteur » signifie parallèlement à ses
  murs. Avec des voisins orientés différemment, seul le centre est aimanté. **Maj** désactive l’aimantation.
- **Aligner la sélection :** sélectionnez au moins deux meubles et cliquez sur un bord ou un centre sous
  **Aligner**. Le meuble au **contour continu** sert de référence et ne bouge pas ; au départ, c’est le dernier
  sélectionné ; cliquez sur un autre objet de la sélection pour en faire la référence. Les salles, couloirs, murs,
  portes et fenêtres de la sélection ne sont pas modifiés. Gauche, droite, haut et bas s’entendent tels que vous les
  voyez à l’écran, même lorsque la vue est pivotée. **Espacement ↔/↕** répartit régulièrement les intervalles à
  partir de trois objets. **Aligner la rotation** reprend la rotation de la référence ou, pour un seul objet, celle
  du mur le plus proche, toujours par le chemin le plus court – des bureaux placés face à face le restent donc. Si
  des objets devaient se chevaucher ou des bureaux se trouver hors d’une salle, rien n’est modifié.
- **Dupliquer et copier :** **« Dupliquer »** (Ctrl+D) place une copie de la sélection au prochain
  emplacement libre, si possible juste à droite ; **« Copier »** (Ctrl+C) et **« Coller »** (Ctrl+V) font la
  même chose en deux étapes. Avec un **clic droit → « Coller la copie ici »**, vous choisissez vous-même
  l’endroit. Une **salle** est copiée avec ses bureaux, son équipement, ses portes et ses fenêtres et partage
  un mur avec l’original. La copie est ensuite sélectionnée dans son ensemble et peut être déplacée d’un
  bloc. Les bureaux reçoivent de nouveaux noms ; veuillez attribuer à nouveau les **numéros de salle et les
  postes attitrés**.
- **Faire pivoter la sélection :** saisissez l’angle en degrés et cliquez sur **↺/↻** juste à côté. Les salles
  pivotent avec leur contenu, une sélection multiple pivote d’un bloc autour de son centre. Si des bureaux
  devaient se trouver hors d’une salle ou se chevaucher, la rotation est refusée.
- **Déplacer :** cliquez sur l’objet et faites-le glisser ; une salle emporte ses bureaux, son équipement,
  ses portes et ses fenêtres (grille globale de 1 cm – ainsi, même les éléments pivotés s’ajustent
  parfaitement). Lors du déplacement, les **murs, sections de couloir et salles** s’aimantent bord à bord
  (de préférence coin à coin, les jonctions en T sont possibles) : deux salles s’accolent de telle sorte que
  les **traits de leurs murs se superposent en un mur commun** ; les couloirs et les salles s’arrêtent au
  **bord extérieur visible** des murs. Lorsque vous les relâchez, les **portes et fenêtres** se fixent
  au mur le plus proche : elles en reprennent l’**épaisseur**, s’orientent parallèlement et le recouvrent
  exactement ; leur position le long du mur est conservée. **Touche Maj = aimantation désactivée :** tant que
  Maj est enfoncée pendant le déplacement, rien n’est aimanté (seule la grille de 1 cm subsiste) – vous pouvez
  ainsi placer délibérément des éléments tout près d’une position d’aimantation. Une fois la touche relâchée,
  l’aimantation est de nouveau active au déplacement suivant ; Maj+clic sans mouvement continue d’ajouter à la
  sélection multiple ou d’en retirer.
- **Modifier les propriétés :** les textes (nom, texte, numéro de salle) sont repris
  **immédiatement pendant la saisie** ; tous les autres champs le sont au plus tard lorsque vous quittez le
  champ ou cliquez sur un autre objet – aucune saisie n’est perdue.
- **Objet Libellé :** texte libre sur le plan avec **taille du texte**, **gras**, **italique** et
  **couleur du texte** réglables (panneau des propriétés). Les valeurs par défaut se définissent sous
  **Administration → Objets**, directement dans la ligne « Libellé ».
- **Système de visio :** la case à cocher **« Système de visio disponible »** permet de signaler les salles
  équipées (par défaut : non cochée) ; un symbole de caméra apparaît alors sur le plan, en haut à droite
  de la salle.
- **Style de texte des salles :** pour les trois textes d’une salle (**libellé, numéro de salle,
  surface**), la taille et la couleur du texte, le gras et l’italique sont réglables salle par salle
  (rubrique « Style de texte » dans les propriétés de la salle). Valeurs par défaut :
  **Administration → Objets**, ligne « Salle ». Vous pouvez aussi y appliquer le style de texte par défaut
  enregistré à **toutes les salles d’une zone** (choisissez la zone et confirmez la demande ; agit sur le
  plan publié et sur un éventuel brouillon enregistré).
- **Libellés des objets :** les armoires à fournitures et les casiers n’affichent leur libellé que s’il a
  été saisi. Le libellé possède une **poignée jaune** pour le déplacer librement et, à côté, une
  **poignée de rotation** (par pas de 15° ; au degré près avec Maj/Ctrl) ; lorsque l’objet est déplacé, le
  libellé le suit.
- **Taille des murs :** les murs ont **deux poignées distinctes** – à l’**extrémité du mur**
  pour la **longueur** (dans le sens du mur) et sur le **long côté** pour la
  **largeur/épaisseur** (perpendiculairement au mur). Les valeurs exactes figurent comme d’habitude dans
  les propriétés (longueur/profondeur en mètres).
- **Faire pivoter :** pendant la rotation, une petite indication à côté du pointeur affiche l’**angle actuel
  en degrés** (elle disparaît lorsque vous relâchez).
  Chaque objet pouvant pivoter possède une **poignée de rotation** (cercle au-dessus) ;
  en la faisant glisser, vous faites pivoter l’objet **par pas de 15°** ; avec la touche **Maj ou Ctrl**
  enfoncée, il pivote **au degré près**.
- **Redimensionner :** poignée au coin de l’objet (également pour les armoires, les casiers, etc.).
  Avec la **touche Maj** enfoncée, les **proportions** sont conservées – l’axe le plus étiré
  commande, l’autre suit.
- **Murs des salles :** lorsqu’une salle est sélectionnée, des **poignées de bord apparaissent sur tous
  les murs** (également pour les salles polygonales) : les faire glisser déplace tout le mur perpendiculairement
  (la taille change de ce côté) et l’aligne sur les salles voisines, les murs et les couloirs (Maj = aimantation
  désactivée). Un **clic sans glisser** sélectionne le mur (mise en évidence) et ouvre
  un **petit champ directement sur le mur**, dans lequel vous saisissez la longueur en mètres –
  il disparaît à la désélection. Toutes les longueurs de mur figurent aussi dans les propriétés.
  Lorsqu’une longueur est modifiée, seul le **mur voisin se déplace parallèlement** ; tous les angles sont
  conservés (un rectangle reste un rectangle, une salle en L garde ses angles droits). Si la forme est
  impossible avec cette longueur, l’éditeur le signale et ne modifie rien.
- **Libellé des salles :** le nom, le numéro de salle et la surface en m² pivotent avec la salle et peuvent
  être **déplacés librement** avec la poignée jaune. Sans position personnalisée, le bloc se trouve en haut au
  milieu dans un rectangle, sinon au centre **à l’intérieur** de la salle – même pour les formes en L, en U et en
  T. Dans les salles étroites, le bloc est vertical ou plus petit. Les symboles du vidéoprojecteur et du système
  de visio se trouvent dans le coin supérieur droit de la salle ou, pour les formes libres, dans le coin le plus
  proche où ils tiennent.
- **Poignées :** dans les vues très réduites de grands plans, les poignées gardent une taille minimale qui
  permet de les saisir ; pour les travaux précis sur de petits objets, agrandissez la vue.
- **Coins des salles (trapèze) :** chaque salle possède en outre des **poignées de coin** (vertes). Faire
  glisser un coin déforme librement la salle – même **en trapèze**. Les murs ne doivent pas se croiser : une
  telle forme est marquée en rouge et annulée lorsque vous relâchez. Les coins s’alignent sur des **angles de
  90°** (par rapport aux coins voisins) ainsi que sur les murs d’autres salles et les bords des couloirs. Dès le
  premier déplacement d’un coin, un rectangle devient automatiquement une forme libre ; **« Convertir en
  rectangle »** (propriétés) permet de revenir au rectangle. L’affichage des m² et la règle « bureaux et tables
  uniquement dans les salles » tiennent compte de la forme réelle.
- **Fixer l’angle d’un coin :** lorsque le pointeur s’approche **d’une poignée de coin**,
  une **petite fenêtre d’angle** s’ouvre automatiquement et affiche l’**angle intérieur** actuel du coin.
  Saisissez-y un **angle fixe** (1–359°) :
  le mur sortant pivote d’un bloc autour du coin avec tous les coins suivants
  (toutes les longueurs de mur sont conservées), et le mur de fermeture compense. Les angles
  fixés sont également conservés lorsque vous **faites glisser d’autres coins ou murs**,
  sont **enregistrés avec le plan** et signalés en **violet** sur la poignée de coin.
  Si plusieurs angles fixes ne peuvent pas être respectés en même temps, la modification est
  refusée ; lorsqu’un coin est supprimé, les angles fixés des coins voisins sont abandonnés. **« Automatique »**
  lève la contrainte – le coin peut alors de nouveau être déplacé librement.
- **Sections de couloir :** un couloir se compose de **sections de couloir indépendantes** (quadrilatères
  libres). Chaque section peut être **supprimée (Suppr), rattachée et détachée individuellement** et possède
  sa **propre largeur**. Les **poignées de coin** modèlent librement la section –
  même **en trapèze** ; les coins s’aimantent **exactement** aux coins des autres
  sections de couloir (jonction continue) et s’alignent **bord à bord sur les extrémités et les lignes des murs
  ainsi que sur les murs des salles** – les couloirs se terminent ainsi sans décalage avec les murs.
  Les **poignées de bord** déplacent – comme pour les
  salles – **chaque côté séparément** ; vous modifiez ainsi la largeur d’un seul côté et non
  symétriquement. Le bord déplacé est lui aussi aimanté : il passe **exactement par les
  coins proches des salles et des murs** ou se place **contre le bord extérieur des murs**
  (le rayon d’aimantation s’adapte au zoom).
  La **poignée de rotation** (cercle dans la section, au-dessus si elle est étroite) **fait pivoter** toute la
  section autour de son centre (par pas de 15° ; au degré près avec Maj/Ctrl). Les largeurs exactes se
  saisissent en mètres dans les propriétés.
  **« Ajouter une section de couloir (début) »** ou **« (fin) »** crée une nouvelle section séparable au
  bord d’extrémité partagé ; **« Embranchement au coin choisi »** (cliquez d’abord sur le coin) crée un
  embranchement perpendiculaire accolé. **« Rattacher à la section de couloir la plus
  proche »** place le bord qui lui fait face contre la section la plus proche,
  **« Détacher »** décale la section pour qu’elle puisse être déplacée librement.
  Les sections rattachées partagent leur bord et se rejoignent **sans encoche ni chevauchement**.
  Les couloirs créés avec des versions antérieures sont automatiquement décomposés en sections
  à l’ouverture de l’éditeur (les jonctions restent continues).
- **Navigation :** **molette** = zoom (autour du pointeur) ; déplacez la vue avec le
  **bouton central de la souris** ou – sur une zone vide – avec le **bouton gauche enfoncé**
  (le pointeur s’y transforme en main) ; boutons +/−/« Ajuster ».
- Les **couloirs** forment un **angle** à leurs coins et vont jusqu’au mur, dans l’angle
  (pas d’arrondi).
- **Infobulle par objet :** dans les propriétés de l’objet, sous
  **« Infobulle dans le plan de réservation »**, choisissez entre *Par défaut (selon « Objets »)*
  (réglage de l’entrée de menu « Objets »), *Afficher* et *Ne pas afficher*.
- **Supprimer :** supprimez l’objet sélectionné avec la **touche Suppr** ou avec le bouton.
- **Annuler :** **Ctrl+Z** ou bouton « ↶ Annuler (Ctrl+Z) » (jusqu’à 60 étapes).
- **Clavier :** les touches fléchées déplacent les objets sélectionnés de **0,1 m**,
  avec **Maj de 0,01 m** (réglage fin) ; toutes les valeurs peuvent aussi être saisies
  sous forme de nombres.
  **Tab** parcourt les objets du plan, **Entrée** sélectionne (plusieurs avec **Ctrl**), une nouvelle pression sur
  Entrée mène aux propriétés et **Échap** ramène à l’objet ; sur le plan, Échap annule la sélection. Les boutons
  fléchés du plan déplacent aussi la partie visible.
- **Sans souris :** sous **Coins**, dans les propriétés d’une salle, vous réglez la position et l’angle de chaque coin
  (« Automatique » libère un angle fixe), insérez des coins et en supprimez. La **position du libellé** et le **coin de
  départ de l’embranchement** d’une section de couloir s’y règlent aussi dans des champs.
- **Faire pivoter la vue** (affichage uniquement ; les textes restent lisibles) : les boutons **↺/↻** font
  pivoter la vue par pas de 15° ; l’angle peut aussi être **saisi librement sous forme de nombre**
  (« Réinitialiser » rétablit 0°). Lorsque la vue est pivotée, les **nouveaux objets sont insérés selon l’angle
  de rotation**, le **zoom reste centré sur le pointeur** et le **déplacement avec les
  touches fléchées suit les directions de l’écran** – vous pouvez ainsi dessiner fidèlement des parties de
  bâtiment réellement obliques. Les **poignées de coin** d’une salle ou d’une section de couloir dessinée
  dans la vue pivotée s’alignent alors sur l’**horizontale/la verticale de l’écran**
  par rapport aux coins voisins (angles droits comme à 0°).
  « Réinitialiser » ramène la vue à 0° autour du centre de l’image – l’endroit en cours de modification reste
  visible ; **l’enregistrement et la publication** ne changent ni la rotation, ni le zoom, ni la partie affichée.
- **Escalier :** l’objet affiche une **flèche de direction centrée** (pas de
  texte « Escalier »). La propriété **Sens de l’escalier** permet de choisir
  **Montée ↑** ou **Descente ↓**.
- **Coins des salles :** un **clic droit sur un mur de salle** y ajoute un nouveau
  **coin** (les salles en L, formant un coude, sont également possibles) ; un **clic droit sur
  une poignée de coin** supprime le coin (trois coins au minimum). Les salles sont toujours
  fermées – il n’y a jamais de segment de mur ouvert ; l’affichage des m² suit la
  forme réelle.
- **Segments de mur :** dans les propriétés de la salle, la **longueur de chaque
  segment de mur** se définit individuellement en mètres (au lieu de longueur/largeur) ; le dernier
  mur ferme la salle et résulte des autres.
- **Taille et position :** les changements de taille ne déplacent pas non plus les **objets pivotés** –
  le coin supérieur gauche (dans l’orientation de l’objet) reste fixe et sert d’ancrage.
- **Actions (brouillon et publication) :** juste au-dessus de la surface de dessin se trouvent
  **« ↶ Annuler (Ctrl+Z) »**, **« Enregistrer le brouillon »** (sauvegarde l’état actuel comme brouillon –
  pas encore visible sous « Réserver »), **« Publier le brouillon »** (met cet état en ligne pour
  tous les utilisateurs ; l’avertissement s’affiche toujours si des bureaux réservés sont supprimés),
  **« Restaurer la version publiée »** (abandonne le brouillon et les modifications en cours et
  rétablit la dernière version publiée) ainsi que **« Abandonner et revenir à la liste
  des zones »**. Si quelqu’un d’autre a entre-temps enregistré la même zone, l’éditeur demande
  confirmation avant d’écraser. Un brouillon enregistré est automatiquement chargé à la prochaine
  ouverture de l’éditeur (avec un message).

### 4.4 Bureaux

Pour chaque bureau, vous définissez le nom, la possibilité de le réserver, la couleur, le cas échéant la
personne dont c’est le poste attitré et les **caractéristiques d’équipement** (p. ex. Nombre d’écrans,
Réglable en hauteur). Les écrans et le symbole ↕ (réglable en hauteur) sont affichés directement sur le
bureau. Pour la suppression de bureaux ayant des réservations, voir « Supprimer un bureau » ci-dessus
(avertissement avec confirmation).

Si un bureau est défini comme **non réservable**, ses réservations à venir sont annulées lors de la
publication ; s’il devient le **poste attitré** d’une personne, les réservations à venir des **autres**
personnes pour ce bureau sont annulées. Après la publication, l’éditeur indique le nombre de réservations
annulées.

### 4.5 Export / import

Sous *Zones*, vous exportez toute la configuration des zones (zones, plans, bureaux, caractéristiques) ainsi que
l’adresse, le pays, la région et le fuseau horaire des sites au format **JSON** et pouvez la réimporter. L’import
crée les sites manquants avec ces indications, y compris ceux qui n’ont pas de zone ; les sites existants restent
inchangés ; si le pays ou le fuseau horaire d’un site existant diffère, une remarque s’affiche. L’import met à jour
les zones d’après leur identifiant et les bureaux d’après leur nom ; les anciens fichiers d’export
(version 1) sont repris automatiquement. Les noms de bureau en double dans une même zone et
les couleurs non valides sont refusés avec un message d’erreur ; les bureaux désactivés par
l’import perdent leurs réservations à venir. Si une zone entière est désactivée dans le
fichier, ses réservations à venir sont annulées et leur nombre est indiqué dans les remarques.

- **Équipement :** les caractéristiques que le fichier connaît mais laisse sans valeur sont supprimées lors de
  l’importation. Une sauvegarde rétablit ainsi l’état d’origine.
- **Postes attitrés :** si le système ne connaît pas une personne à qui un poste est attribué (pas même dans
  l’AD) ou si son compte est désactivé, l’import entier est refusé avec l’indication du nom. Créez le
  compte ou supprimez `assigned_username` dans le fichier.
- **Placement :** les bureaux situés hors d’une salle et les chevauchements sont importés, mais signalés
  dans les remarques. L’éditeur n’enregistre de nouveau la zone qu’une fois ces problèmes corrigés.
- **Objets personnalisés :** le fichier contient vos types d’objets personnalisés avec leurs images. L’importation crée
  ceux qui manquent ; ceux qui existent restent inchangés et une remarque apparaît en cas de différence. Le droit relatif aux salles suffit.

## 4a. Objets (dimensions et infobulle)

Sous l’entrée de menu **Objets** (auparavant « Dimensions des objets »), vous définissez deux valeurs par défaut pour
chaque type d’objet : le **comportement par défaut de l’infobulle** dans le plan de réservation
(case à cocher « Infobulle dans le plan de réservation » ; active par défaut pour Ascenseur, Extincteur,
Défibrillateur, Trousse de premiers secours, Photocopieur, Serveur, Bloc de casiers, Fontaine à eau,
Kitchenette, Machine à café, Réfrigérateur, Lave-vaisselle, WC femmes/hommes/accessibles,
Douche, Issue de secours à gauche/à droite, Système de visio, Baby-foot, Destructeur de documents et tous les autres signaux de sécurité et pictogrammes – les
bureaux affichent toujours leurs réservations à la place) ainsi que les dimensions par défaut
(longueur × largeur/profondeur en centimètres) de **tous** les objets de l’éditeur que l’on peut insérer –
de la salle aux icônes de sécurité, en passant par les bureaux et les armoires. Ces dimensions sont
appliquées dans un premier temps lors de l’insertion d’un objet dans l’éditeur graphique ; les objets
existants restent inchangés. « Rétablir les valeurs par défaut » permet de revenir aux
valeurs d’origine (enregistrez ensuite).

### Objets personnalisés

Sur la même page, sous **Objets personnalisés**, vous créez des types d’objets supplémentaires, par exemple une table de
ping-pong ou la mascotte de l’entreprise. Le droit relatif aux paramètres est nécessaire. Pour chaque type, vous indiquez :

- **Nom :** il apparaît dans l’éditeur, dans l’infobulle et dans la légende (uniquement pour les types avec image). Il n’est pas traduit et doit être unique.
- **Dimensions** et **infobulle dans le plan de réservation**, comme pour les objets fournis.
- **Mobilier :** si la case est cochée, l’objet ne doit chevaucher ni les bureaux ni d’autres meubles (comme une armoire).
- **Image** (facultative) : PNG, JPEG, GIF, WebP ou SVG jusqu’à 5 Mo et 16 mégapixels. Les vues de dessus et les pictogrammes simples sur
  fond transparent conviennent bien. Sans image, une surface de la **couleur** choisie s’affiche avec le nom.

Dans l’éditeur, ces types figurent sous « Objets personnalisés » et se déplacent, pivotent et se redimensionnent comme
les autres. Le nom, l’image, l’infobulle et « Mobilier » s’appliquent aussitôt à tous les plans, les dimensions et la
couleur seulement aux objets insérés ensuite. Si un chevauchement existe déjà quand vous activez « Mobilier », il
apparaît en rouge dans l’éditeur, et la zone ne peut être enregistrée qu’une fois le problème corrigé. Un type ne peut être supprimé que si aucun plan ni brouillon ne le contient ; le message indique les zones concernées.
Vous pouvez créer 200 types au maximum ; leurs images converties ne doivent pas dépasser 8 Mo au total.

Le serveur recrée les images importées à partir de leurs pixels ; tout autre contenu du fichier est supprimé. Si un
antivirus est configuré (manuel d’exploitation), il vérifie d’abord chaque fichier. N’utilisez que des images dont vous
détenez les droits nécessaires.

## 4b. Réservations (toutes les personnes)

Sous **Réservations**, vous voyez **toutes les réservations de toutes les personnes** sur une **période**
réglable – avec le bureau, la salle, la zone, « Réservé pour » / « Réservé par » et le statut.
Vous pouvez y **annuler** les réservations en cours et à venir (après confirmation ; elles portent
ensuite la mention « annulée ») ; les réservations terminées ne peuvent plus être modifiées.

**Conservation :** les réservations sont **automatiquement et définitivement supprimées 30 jours après leur
fin** (tâche nocturne en arrière-plan, exécutée aussi au démarrage du backend). Cette même tâche supprime les
sessions expirées, les liens de réinitialisation du mot de passe expirés et les anciennes entrées du blocage de
connexion. La vue d’ensemble ne peut donc remonter qu’à 30 jours au maximum.

**Taux d’occupation :** en dessous figure, pour chaque zone, la part des bureaux réservables qui sont réservés : en
moyenne, par jour de la semaine et le jour le plus chargé. Sont comptés les jours du lundi au vendredi, hors jours
fériés du site ; les postes attitrés et les bureaux désactivés ne sont pas pris en compte. Un bureau compte comme
réservé même s’il ne l’est que pour quelques heures. Le calcul se fonde sur les bureaux existant aujourd’hui.
L’analyse ne contient aucune donnée sur les personnes ; dans les zones ne comptant qu’un ou deux bureaux, il reste
toutefois possible d’en tirer des conclusions.

### Remarque sur l’import de fichiers (PEM, keytab)

Si votre navigateur s’exécute dans un bac à sable (Snap/Flatpak, p. ex. Firefox sous Ubuntu),
il n’a pas le droit de lire les fichiers de certains dossiers. Un message d’erreur correspondant
s’affiche alors lors de l’import – copiez le fichier dans votre **dossier
personnel** et sélectionnez-le à nouveau.

## 5. Catalogue de caractéristiques

Le catalogue de caractéristiques se gère sous **Objets**, directement au niveau de l’objet
**Bureau** (le bouton « Caractéristiques… » déplie le catalogue) :
caractéristiques d’équipement avec nom, domaine d’application
(bureau/salle/les deux) et type de données (nombre, oui/non, texte). Vous pouvez ajouter et supprimer
des caractéristiques ; les valeurs se définissent dans l’éditeur. La **liste des bureaux** de la page de
réservation propose aussi des filtres selon les caractéristiques « Nombre d’écrans »,
« Station d’accueil » et « Réglable en hauteur ».

## 6. Paramètres de réservation et du système

- **Nom de l’application :** laissez vide pour utiliser le nom prédéfini dans la langue de chaque personne (« Réservation
  de bureaux partagés », en anglais « Shared Desk Booking », etc.). Un nom personnalisé s’applique dans toutes les langues.
- **Logo :** importez un fichier image (PNG, JPEG, GIF, WebP ou SVG jusqu’à 5 Mo et 16 mégapixels) et affichez-le à gauche, avant le nom,
  ou en haut à droite. Il apparaît aussi sur la page de connexion. L’importation prend effet immédiatement, la position et
  le texte alternatif avec « Enregistrer les paramètres ». Les images importées sont traitées comme décrit à la [section 4a](#4a-objets-dimensions-et-infobulle).
- **Mentions légales et politique de confidentialité :** pour chacune, *Ne pas afficher*, *Lien vers un autre site web* ou
  *Texte saisi ici* (par langue). Les deux figurent dans le pied de page de chaque page, même avant la connexion. Les
  lignes vides séparent les paragraphes ; `## Titre`, `- élément` et `[texte](https://…)` servent à la mise en forme. Si
  une langue manque, le texte de la langue par défaut s’affiche, sinon le texte allemand ou un autre texte existant.
  L’application ne vérifie pas le contenu.
- **Horizon de réservation** (jours à l’avance ; par défaut 28 jours = 4 semaines, 365 au maximum),
  **réservation à la journée/à l’heure** (au moins l’une des deux doit être active) et plage horaire réservable (heure de début et de fin).
- **Limites quotidiennes** (dans chaque cas, **0 = illimité**, 100 au maximum) : **réservations
  personnelles** par personne et par jour (par défaut **1**) et **réservations pour d’autres personnes** –
  internes et externes confondus – par personne qui réserve et par jour (par défaut **6**). Au-delà de la
  limite, le système refuse la réservation avec un message ; les réservations annulées ne sont pas
  prises en compte.
- **Afficher qui a réservé un bureau** (oui/non) et **historique** (oui/non).
- **Liste de présence :** *Visible par toutes les personnes connectées* (par défaut), *Visible uniquement par
  les rôles autorisés* ou *Désactivée*. Avec l’option intermédiaire, seuls les rôles disposant de
  l’autorisation « Consulter la liste de présence » voient la liste ; tout le monde peut s’y inscrire, et la
  page d’accueil indique les rôles autorisés. La désactivation de la liste ou son ouverture à tous supprime les
  inscriptions existantes et l’affichage automatique lors des réservations. Si seuls les supérieurs
  hiérarchiques voient la liste, elle peut facilement être perçue comme un moyen de contrôle – en cas de doute,
  consultez au préalable les responsables de la protection des données et les représentants du personnel.
- **Abonnement au calendrier de ses propres réservations** (activé par défaut) : dans son profil, chaque personne
  peut créer un lien secret avec lequel les logiciels de calendrier consultent ses réservations sans connexion. Seul
  un hachage du lien est enregistré. La désactivation bloque immédiatement tous les liens ; ils redeviennent valables
  après la réactivation. Un lien prend fin lorsque la personne le remplace ou le supprime, lorsque son mot de passe
  est modifié ou lorsque son compte est désactivé ici. **Si un compte n’est bloqué que dans l’AD, le lien reste
  valable** – désactivez alors aussi le compte dans la gestion des utilisateurs.
- **Jours fériés :** le **pays** indiqué ici s’applique à tous les sites sans indication propre. Pour l’Allemagne,
  tous les jours fériés légaux sont proposés, et ceux valables dans tout le pays sont présélectionnés ; pour les
  autres pays, vous choisissez seulement la région. La sélection d’un **Land** coche les cases correspondantes ; vous
  pouvez ensuite modifier chaque jour férié individuellement. La page indique les jours fériés qui ne valent que dans
  certaines parties d’un Land, pour que vous les cochiez vous-même. Les jours fériés apparaissent comme remarque lors
  de la réservation et ne bloquent aucune réservation. Sous **Jours fériés et jours chômés personnalisés**, vous pouvez
  saisir d’autres jours ou périodes avec un nom de votre choix, au besoin répétés chaque année –
  par exemple les congés d’entreprise. Ils s’appliquent à tous les sites ; indiquez le lieu dans le nom s’ils n’en
  concernent qu’un seul.
- **Langue** (carte « Général ») : *Selon le navigateur*, *Deutsch*, *English*,
  *Français*, *Español*, *Italiano* ou *Português (Brasil)*. S’applique à toutes les personnes qui n’ont pas choisi de langue
  dans leur profil et dont le rôle n’en impose aucune (section 3), ainsi qu’aux e-mails qui leur sont adressés (avec
  *Selon le navigateur*, les e-mails sont en allemand). Les navigateurs déjà ouverts d’autres personnes appliquent
  une modification après la déconnexion ou au prochain démarrage du navigateur. Les rôles et caractéristiques fournis
  sont affichés traduits ; les noms que vous avez choisis, les salles et les jours fériés personnalisés restent tels
  qu’ils ont été saisis.
- **Sécurité des cookies** (attribut Secure) pour l’exploitation en HTTPS.
- **Exporter/importer les paramètres** : sauvegardez tous les paramètres dans un fichier JSON
  et réimportez-les (sans le logo et, pour des raisons de sécurité, sans les mots de passe).

## 6a. Comptes utilisateur : mots de passe

- Lors de la création ou de la modification de comptes locaux, vous pouvez enregistrer une **adresse
  e-mail** (pour les rappels et la fonction « Mot de passe oublié ? »).
- Lorsque vous définissez un mot de passe, vous pouvez cocher l’option qui impose de le **modifier à la
  prochaine connexion** (présélectionnée lors de la création) – l’utilisateur est alors dirigé vers la page de profil jusqu’à ce qu’il l’ait modifié.
- **Mot de passe oublié :** le lien de réinitialisation contenu dans l’e-mail est formé à partir de
  l’**URL de base** de l’application (paramètre `app.base_url`, p. ex. `https://buchung.firma.de` ;
  à défaut, définie par l’équipe technique dans `PUBLIC_BASE_URL`). Si aucune
  URL de base n’est configurée, **aucun** e-mail de réinitialisation n’est envoyé. Pour chaque saisie
  (nom d’utilisateur ou adresse e-mail), 5 demandes au maximum sont traitées en 15 minutes
  (20 par adresse IP) ; la connexion au
  compte n’en est pas affectée. Après une réinitialisation ou
  une modification du mot de passe, toutes les autres sessions du compte sont fermées et les
  liens de réinitialisation encore ouverts perdent leur validité.

## 6b. Signalements

Sous *Signalements*, vous voyez tous les signalements des utilisateurs avec la description,
les étapes pour reproduire le problème et les captures d’écran jointes. Vous pouvez en outre **ajouter des
commentaires** à chaque signalement (historique avec horodatage et auteur) – l’auteur du signalement
voit ces réponses sous Feedback → « Mes signalements ». Vous modifiez le **statut** de chaque
signalement : **nouveau → en cours → résolu**. Les suggestions se gèrent directement sur la page
*Feedback* (marquer comme réalisée ou supprimer), à condition que votre rôle comporte l’autorisation relative aux suggestions.

## 7. LDAP / Active Directory et SSO

Sous *LDAP et SSO*, vous configurez entièrement la liaison avec l’AD dans l’interface :

- Serveur, port, LDAPS/StartTLS, vérification du certificat, DN de liaison et mot de passe de liaison
  (compte de service), DN de base et filtre utilisateur. Le **filtre utilisateur
  par défaut** accepte l’**UPN ou le sAMAccountName** comme nom d’utilisateur :
  `(&(objectClass=user)(!(objectClass=computer))(!(userAccountControl:1.2.840.113556.1.4.803:=2))(|(userPrincipalName={username})(sAMAccountName={username})))` –
  ainsi, la résolution du principal Kerberos (nom court) après le SSO fonctionne aussi.
  Si un nom correspond à **plusieurs** comptes, la connexion est refusée.
- Les **comptes désactivés et les comptes d’ordinateur** sont refusés quel que soit le filtre et
  n’apparaissent pas dans la recherche de personnes. Une **session déjà ouverte** reste toutefois active
  jusqu’à **12 heures** après la désactivation dans l’AD. Si l’accès doit prendre fin immédiatement,
  désactivez aussi le compte sous *Utilisateurs*.
- **Correspondance des attributs** : les noms d’attribut pour **UUID/GUID, UPN, nom affiché,
  prénom, nom et adresse e-mail** sont librement configurables (par défaut :
  objectGUID, userPrincipalName, displayName, givenName, sn, mail). L’**identification
  unique** d’un utilisateur se fait par l’**UUID/GUID** – un compte est ainsi correctement reconnu même
  après un changement de nom ; l’**UPN** sert de nom d’utilisateur.
  Le nom et l’adresse e-mail sont repris de l’AD à chaque connexion ; une adresse
  **supprimée** dans l’AD l’est également ici (de même qu’une adresse ajoutée manuellement).
- **« Tester la connexion »** vérifie immédiatement les valeurs saisies (même non enregistrées).
- **AD inaccessible :** la page de connexion le signale expressément et ne le compte pas comme une
  tentative infructueuse. Les **comptes locaux** (p. ex. `admin`) peuvent toujours se connecter.
- La **désactivation de LDAP** n’est possible que s’il existe un administrateur complet actif avec un
  compte **local** ; sinon, plus personne n’aurait accès à l’administration.
- **Autorité de certification interne :** voir le manuel d’exploitation, section 3.4. Il ne faut pas
  désactiver la vérification du certificat pour cela.
- Rôle par défaut des utilisateurs AD sans correspondance de groupe (il doit exister ; pour les rôles
  fournis, saisissez leur nom allemand, même dans l’interface française, p. ex. `Benutzer`).
- **SSO Kerberos :** activez-le, saisissez le principal de service et importez le **fichier
  keytab**. Un fichier illisible est refusé (le précédent reste actif) ; si le
  keytab ne correspond pas au principal de service configuré, une remarque s’affiche. Le bouton « Connexion Windows (SSO) » apparaît ensuite sur la page de connexion.
  Seuls les identifiants Kerberos du **realm autorisé** sont acceptés (paramètre
  `kerberos.realm` ; vide = le realm du principal de service, p. ex. `FIRMA.DE` pour
  `HTTP/buchung.firma.de@FIRMA.DE`). Si **aucun** realm ne peut être déterminé, le SSO est
  refusé. Si LDAP est actif, l’identifiant doit être trouvé dans
  l’AD – sinon, la connexion SSO est refusée.
- **Les comptes locaux sont protégés contre l’AD et le SSO :** une connexion AD ou SSO ne prend
  jamais le contrôle d’un compte **local** du même nom (p. ex. `admin`) ; une telle
  collision est refusée et consignée dans le journal du backend.
- **Mot de passe de liaison enregistré et nouvelle cible :** si vous modifiez le serveur, le port,
  LDAPS/StartTLS ou la vérification du certificat, l’enregistrement et « Tester la
  connexion » exigent de **ressaisir le mot de passe de liaison** – le mot de passe enregistré ne peut ainsi
  pas être envoyé à un autre serveur ou sans chiffrement. Un
  import de paramètres comportant une autre cible **supprime** le mot de passe enregistré et le signale.
  Il en va de même pour le mot de passe du serveur de messagerie (serveur, port, chiffrement).
- **Rôle par défaut :** seuls les rôles dont vous possédez vous-même les autorisations d’administration
  peuvent être choisis comme rôle par défaut des utilisateurs AD.

## 7a. Version, journal des modifications et visibilité de l’aide

- La **version** installée figure dans le pied de page de chaque page ; le **journal des modifications**
  est accessible aux administrateurs complets sous *Aide*. Les mises à niveau de la base de données
  s’exécutent automatiquement au démarrage – à partir de n’importe quelle version antérieure.
- Le guide d’utilisation et le guide d’administration existent dans les six langues, les autres documents en allemand et en anglais.
- Visibilité des documents d’aide : **Guide d’utilisation** pour tout le monde ;
  **Guide d’administration, Aperçu des fonctionnalités** pour tous les administrateurs (y compris ceux aux autorisations partielles) ;
  **Journal des modifications, Exigences, User stories, Référence du code source** uniquement pour les
  **administrateurs complets** (les trois autorisations d’administration).

## 8. Serveur de messagerie et rappels

Sous *E-mail*, vous configurez :

- **Serveur SMTP** (hôte, port, STARTTLS/SSL/aucun chiffrement, nom d’utilisateur/mot de passe,
  adresse d’expéditeur).
- En option, un **certificat client** (certificat PEM + clé privée) pour
  l’authentification auprès du serveur de messagerie.
- **E-mails de rappel** : activez-les et définissez le délai en heures. Un seul rappel au maximum est
  envoyé par réservation, à la personne pour qui la réservation a été faite.
- **E-mail de test** pour vérifier la configuration (enregistrez d’abord).
