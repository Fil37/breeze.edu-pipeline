# Roadmap Excellence de Breeze

Version active : 2026-12-12

## Decision

Le prochain chantier prioritaire est la coherence editoriale du mode Histoire, pas un nouveau renderer ni davantage d'effets. Le defaut observe vient du contrat entre la recherche, le plan, le script et le QA : la chronologie melange les origines et les evenements posterieurs au sujet, puis le plan envoie toute cette chronologie dans l'acte 1.

Ordre cible :

```text
recherche sourcee et phasee
  -> plan qui separe histoire / explication / situation actuelle
  -> exemples resolus de facon deterministe
  -> narration
  -> storyboard et frise
  -> QA des faits, de l'ordre et des exemples
  -> rendu agent010
```

La simulation HTML de Riemann est un prototype editorial utile pour definir le resultat attendu. Elle n'est pas une sortie de la chaine agent001-agent010. La validation finale doit donc porter sur un vrai run Breeze, depuis la recherche jusqu'au MP4.

## Diagnostic confirme

- `agent001` demande actuellement 5 a 8 dates, de l'origine du sujet jusqu'au sujet et son etat actuel. Les elements posterieurs au tournant peuvent donc entrer dans la meme liste que les origines.
- `agent001` tronque la chronologie a 8 elements. `TIMELINE` accepte actuellement 2 a 8 evenements. Une cible de 6 a 12 dates exige donc une modification explicite du composant et du rendu; relever uniquement la limite du prompt perdrait encore des donnees.
- `agent002` place tous les elements de `timeline` dans l'acte 1, puis demande aussi l'etat actuel dans l'acte 2. Il ne connait pas le tournant et ne peut pas separer avant / apres.
- `agent003` met l'explication et un exemple travaille dans l'acte 2, mais traite toute la chronologie comme acte 1. Son hook pose une question, sans contrat de phases qui empeche une resolution d'arriver avant l'explication.
- `agent004` dessine une frise persistante pendant l'acte 1, mais ne garantit pas qu'un exemple calcule soit illustre par scene.
- `agent005` verifie deja que dates, noms et evenements d'une histoire se trouvent dans la chronologie. Il ne controle pas encore le tournant, l'ordre de revelation ni un exemple par beat d'origine.
- Il n'existe pas encore de `compute_catalog` ni de format de calcul resolu pour `{{compute:...}}`. Les nouveaux calculs ne doivent donc pas etre demandes au modele comme s'ils etaient deja supportes.

La consequence editoriale est nette : une preuve, un prix ou l'etat actuel peut etre annonce avant que le spectateur ait compris l'enonce. Une simple retouche du prompt d'agent003 ne corrige pas cette cause amont.

## Contrat Histoire v2

Les champs ci-dessous sont une cible de conception, pas une description du code actuel. Les anciens `research.json`, `outline.json` et `script.json` restent lisibles; le nouveau contrat doit porter sa version et ne pas reinterpreter silencieusement les anciens fichiers.

### Recherche agent001

Chaque evenement de `timeline` devient une entree sourcee et phasee :

```json
{
  "when": "annee ou periode",
  "who": ["personne ou institution"],
  "label": "libelle court",
  "event": "fait historique et importance pour la suite",
  "source": "URL de la source lue",
  "quote": "citation exacte qui justifie le fait",
  "phase": "origin | turning_point | after",
  "opens_question": "question laissee ouverte, ou null",
  "example": {
    "kind": "calculation",
    "compute_id": "identifiant autorise",
    "inputs": {"n": 10}
  }
}
```

Regles :

- `origin` : au moins deux etapes anterieures a la naissance du sujet.
- `turning_point` : exactement une etape, celle ou le sujet est formule ou nait.
- `after` : progres, reconnaissance institutionnelle, prix et statut le plus recent, seulement si les sources consultables les etablissent.
- Viser 6 a 12 etapes lorsque les sources le permettent. Ne jamais inventer ou ajouter une date pour atteindre le minimum; une chronologie trop courte ou sans source suffisante est signalee a la supervision et reste a revoir.
- Toute date, personne, attribution et conclusion doit etre justifiee par une source et une citation verifiable. Une date recente ou une annonce de preuve n'est jamais traitee comme acquise sans verification directe.
- Les etapes `origin` et `turning_point` doivent avoir un exemple demonstrable. Un calcul numerique est privilegie quand il correspond a ce qui a ete historiquement trouve. Si le calcul serait anachronique ou trompeur, utiliser un cas concret source; ne pas fabriquer un calcul attribue a une personne.
- `opens_question` transmet une question entre les etapes; la derniere etape avant le tournant peut reprendre la question du hook.

`story_schema_version` ou un champ equivalent identifie la nouvelle forme. Ne relever la limite de 8 qu'apres que le composant frise sait afficher et paginer 6 a 12 evenements lisiblement. Ne pas supprimer la limite actuelle avant ce test.

### Plan agent002

L'outline conserve des beats identifies, ordonnes et rattaches aux evenements de recherche. Chaque beat porte `phase`, `timeline_refs` et, si pertinent, `opens_question` et `example`. La sortie indique le beat du tournant par un identifiant stable, pas par un index dont la convention 0/1 pourrait diverger.

- Acte 1 : hook, toutes les etapes `origin` dans l'ordre, puis le beat `turning_point`. Aucun beat `after` dans cet acte.
- Acte 2 : enoncer le sujet en langage simple, preciser ce qu'il affirme et ce qu'il n'affirme pas lorsqu'une confusion est courante, developper l'idee et un exemple, puis presenter les etapes `after` dans l'ordre, et fermer le recit.
- La situation actuelle n'est racontee qu'apres l'explication. Une etape historique n'est ni omise ni dupliquee sans justification.
- `story_beats` compte explicitement les beats de l'acte 1; `turning_point_beat_id` identifie le tournant; `scene_count_target` est calcule depuis les beats, jamais fixe a 10.

Le hook pose la question a laquelle la video repond. Juste avant le tournant, le script rappelle cette question dans sa forme exacte. L'acte 1 s'arrete au tournant; l'acte 2 donne la reponse, pas avant.

### Script agent003

Le prompt Histoire est derive de l'outline phase. Il suit les references de beat, conserve les dates et les personnes sourcees, et ne deplace jamais un evenement `after` avant l'explication.

- Chaque beat `origin` et `turning_point` raconte son exemple avec des valeurs faciles a suivre et un resultat dit a voix haute lorsque le cas est quantitatif.
- Le modele ne calcule pas les valeurs et ne peut pas inventer un resultat. Il emet une reference structuree a un calcul autorise, resolue par le code avant storyboard et QA.
- L'enonce est explique apres la question; les progres, prix et preuves eventuelles ne viennent qu'apres cette explication.
- Le script distingue "ce que l'hypothese affirme" de "ce qu'elle n'affirme pas" lorsque le risque de contresens est reel.
- La limite actuelle de 520 a 950 mots reste le point de depart. Ne pas la pousser a 1 100 avant d'avoir mesure la duree et la lisibilite d'un run a 12-14 scenes.

### Calculs deterministes

Creer un registre ferme de calculs, et non un interpreteur de code ou une execution libre de fonctions choisies par le LLM. Chaque entree du registre definit : identifiant, schema et bornes des entrees, fonction Python autorisee, precision, format affiche et formulation prononcee.

Etape de resolution apres agent003 et avant agent004 :

1. Valider chaque `compute_id` et ses entrees contre le registre.
2. Executer le calcul deterministe; refuser un identifiant ou des entrees invalides.
3. Ecrire le resultat numerique et ses formes affichee/prononcee dans un artefact trace.
4. Remplacer les marqueurs de narration avant TTS et donner exactement les memes valeurs a agent004 et agent005.
5. Echouer de facon explicite si une valeur ne peut pas etre resolue; ne jamais laisser `{{compute:...}}` atteindre la voix ou la video finale.

Commencer avec des calculs deja implementes et verifies dans `app/pieces/` ou d'autres modules numeriques. N'ajouter `mpmath` que si l'inventaire montre un calcul necessaire sans implementation existante; dans ce cas, fixer la version, la precision, les arrondis et des tests de reference. Le modele ne fournit jamais les valeurs finales.

### Storyboard agent004

- En acte 1, la frise persiste et avance dans le meme ordre que les beats `origin` puis le tournant.
- Chaque scene d'origine et du tournant montre son exemple avec une piece typee adaptee (table, bar chart, graphe, grille, piece scientifique), pas une `CARD_SCENE` generique seule.
- La frise ne doit pas montrer 12 petits libelles simultanement. Ajouter une pagination, un defilement ou une fenetre de dates lisible; garder le nombre total de dates dans les donnees meme si seules certaines sont visibles a l'ecran.
- En acte 2, les evenements `after` sont introduits apres l'enonce. La frise complete peut revenir en synthese une fois l'ordre respecte.
- Transmettre aux composants les valeurs resolues du calcul, pas une seconde estimation ecrite par le modele.

### QA agent005

Ajouter des controles bloquants, avec le nom du beat et les faits attendus dans le retour :

- au moins deux beats `origin`, exactement un tournant et un ordre chronologique valide;
- aucun beat `after` avant la scene qui explique l'enonce;
- question de l'accroche posee avant sa reponse; pas de resolution annoncee trop tot;
- un exemple demonstrable pour chaque beat `origin` et `turning_point`; calcul, narration et affichage correspondent au meme resultat resolu;
- dates, personnes, evenements et statut actuel justifies par les citations sourcees de la recherche;
- aucune date, affirmation de preuve, reconnaissance ou resultat importe de la memoire du modele.

Les cas editoriaux non resolvables par patch doivent retourner vers l'agent responsable (`agent001`, `agent002` ou `agent003`), et pas etre masques par une correction cosmetique du storyboard.

## Ordre d'implementation

### P0 - Contrat et tests avant les prompts

1. Ajouter des fixtures JSON versionnees pour `research`, `outline` et `script`, avec validation des phases et des references de beats.
2. Fixer la semantique du tournant, de la question, des exemples et du statut actuel; conserver la compatibilite des histoires anciennes.
3. Tester `TIMELINE` avec 6, 8, 9 et 12 dates. Implementer la pagination et mesurer le rendu a taille video; seulement alors relever le plafond et retirer la troncature de `agent001`.
4. Ajouter un calcul enregistre minimal de bout en bout, avec tests d'entrees, de precision, de texte prononce et de texte affiche.

### P1 - Reparer le flux narratif

1. `agent001` : produire la chronologie phasee et les citations; ne pas accepter la phase `story` si le tournant ou les sources manquent.
2. `agent002` : construire les deux actes depuis les phases, sans etape `after` dans l'acte 1; generer le nombre de beats dynamiquement.
3. Resoudre les calculs entre agent003 et agent004, pour que script, storyboard, QA et TTS partagent les memes donnees.
4. `agent003` : appliquer les regles du hook, du tournant, des exemples, de l'enonce et des evenements posterieurs.
5. `agent004` : rendre la frise progressive et un exemple type par beat de l'acte 1.
6. `agent005` : bloquer les violations de phase, de source, de question et d'exemple.

### P2 - Regression complete et qualite visuelle

- Lancer un run Riemann propre en mode histoire, depuis agent001; ne pas reutiliser un `research.json` ou un `outline.json` ancien.
- Verifier l'ordre des beats dans `outline.json`, `script.json` et `storyboard.json`, puis regarder le MP4 agent010 entier.
- Rejouer les tests des anciennes histoires et au moins un sujet d'un autre domaine pour verifier que le contrat generalise.
- Apres validation editoriale, reprendre les priorites visuelles existantes : variation de plans, camera et rythme. Les changements doivent etre juges sur des frames reelles et sur la comprehension, pas uniquement sur le score interne.

## Criteres d'acceptation

Un run histoire passe seulement si :

- les etapes necessaires sont sourcees, ordonnees et phasees; au moins deux origines et exactement un tournant sont identifies;
- aucun evenement `after` ne precede l'explication de l'enonce, et aucun evenement n'est duplique sans raison;
- le hook pose la question avant toute reponse, puis l'acte 1 s'arrete au tournant;
- chaque beat d'origine et du tournant possede un exemple honnete et comprehensible; tout calcul est resolu par le registre;
- les valeurs dites, affichees et verifiees par QA sont identiques;
- la frise peut representer jusqu'a 12 evenements sans texte illisible ni perte d'evenements;
- le vrai rendu agent010 montre les scenes attendues, sans ecran repete, avec sous-titres et audio synchronises;
- les modes non-histoire et les anciennes histoires restent fonctionnels.

Ne pas fixer des KPI de retention (pourcentages de spectateurs) sans donnees d'audience fiables. Pour l'instant, suivre les invariants ci-dessus, les revisions QA, les abandons de runs et une revue humaine scene par scene.

## Registre de risque et decisions

- **Evenements contemporains** : "annonce", "verification formelle", "preuve acceptee" et "statut du probleme" ne sont pas synonymes. Employer le terme le plus fort uniquement si les sources fiables le confirment.
- **Comptage des scenes** : 12 dates ne signifient pas 12 scenes d'acte 1. Seules les phases `origin` et `turning_point` alimentent l'acte 1; les scenes `after` viennent apres l'explication.
- **Exemples historiques** : ne pas attribuer retrospectivement une demonstration moderne a un mathematicien ancien. L'exemple illustre le resultat; la narration distingue le calcul pedagogique du calcul historiquement effectue.
- **`mpmath`** : pas une dependance decidee. Faire l'inventaire des fonctions et tester la precision avant de l'introduire.
- **"bug 11" de la simulation** : le signalement ne fournit pas de reproduction ou d'attendu precis. Le convertir en ticket testable avant de le mettre dans le code ou de le declarer corrige.
- **Portee** : le mode histoire est generique aux domaines. Riemann est un cas de regression, pas un ensemble de dates ou de fonctions encodees dans les prompts.

## Hors priorite

Jusqu'a ce que P0-P2 passent, ne pas lancer comme chantier principal : reactivation de Manim, nouveau renderer Blender, generation video IA, accumulation d'assets ou ajout d'effets de camera. Ils ne corrigent pas l'ordre causal observe et risquent d'augmenter le cout sans rendre l'histoire plus juste.

Les capacites deja disponibles restent reutilisables : recherche web, verifications de citations pour les faits, composants types, pieces calculees, Playwright, frise `TIMELINE`, controle visuel apres rendu, TTS, sous-titres et assemblage FFmpeg. Le travail de cette roadmap consiste a les relier par un contrat narratif fiable.

## Suite du 2026-12-15

### Fait

- `app/story_contract.py` : phases, ordre, chaque evenement raconte une fois, fin non devoilee ; controle a la sortie de agent001, agent002 et agent003 (une nouvelle demande avec la raison, puis arret si le contrat reste casse).
- Citations de la chronologie verifiees comme celles des faits (`web_research.verify_timeline`).
- `script.json` porte enfin `format`, `timeline` et `beats` : ils etaient ajoutes apres l'ecriture du fichier, donc agent004 ne dessinait jamais la frise.
- 12 dates au plus, en deux frises (avant / apres) de 8 dates au plus : la pagination de `TIMELINE` n'est plus un prealable.

- Calculs : `app/compute_catalog.py`, 13 exemples pour quatre domaines, resolus par agent002 avant le script, sans `mpmath`.
- Style : `app/channel_profiles.py`, regles communes et profil par domaine, avec ou sans mode Histoire (sans les images reelles, qui attendent les pilotes).

### Decision modifiee : calculer avant le script

Les calculs du registre sont resolus entre agent002 et agent003, pas apres agent003. Le script est ecrit avec les vrais resultats ; aucun marqueur `{{compute:...}}` n'existe, donc aucun ne peut atteindre la voix.

### Photos Wikimedia Commons dans les histoires

La simulation ne les utilisait pas. Cible : le portrait ou l'objet d'epoque accompagne l'evenement, l'exemple calcule reste l'element principal.

1. Apres agent001, chercher une photo pour chaque personne ou objet de la chronologie et la mettre en attente de validation humaine (regle inchangee : une personne valide la premiere fois).
2. agent004 ne recoit que les photos deja validees ; sans photo, pas de silhouette.
3. Le credit suit le circuit existant (agent007).

Prealable deja decide : valider les trois pilotes d'illustration avant de toucher agent004 / agent005.

### Style : regles communes, puis un profil par chaine

Valable avec ou sans mode Histoire. Les couleurs existent deja (`CHANNEL_THEMES` dans agent010) ; il manque un profil editorial par domaine, lu par agent002, agent003 et agent004 au lieu de regles dispersees dans les prompts.

Regles communes : chaque scene finit sur la question de la suivante ; un exemple avec de vraies valeurs ; dire aussi ce que le sujet ne dit pas ; pas de debut de scene vide ; pas d'image figee plus de 3 s ; textes lisibles sur telephone.

| Chaine | Exemple type d'une scene | Image reelle | A eviter |
|---|---|---|---|
| Maths | calcul pas a pas, grille, courbe | portrait, manuscrit | formule seule a l'ecran |
| Physique | experience et mesure, simulation | instrument, lieu de l'experience | analogie sans grandeur mesuree |
| Electronique | montage qui fonctionne, valeurs aux bornes | composant reel, puis schema, puis 3D | composant dessine de facon generique |
| Economie | cas chiffre, serie datee et sourcee | document ou lieu d'epoque | chiffre sans date ni source |
| Allemand | phrase fausse puis corrigee, en situation | scene de la vie courante | recit historique ; garder les cinq actes |

### Objets 3D : sculta (ex-forma)

`wrong-nebula/forma` s'appelle maintenant `wrong-nebula/sculta`. Essai du 2026-12-15 (version 0.4.7, WASM, isolee) : un boitier a 16 broches rendu en 0,3 s, sans GPU ni Blender, export GLB. Rendu simple, style schema, sans texture ni ombre.

- Utile pour les objets que KiCad n'a pas (instruments, mecanismes, coupes). Pour les composants, `app/render/kicad3d.py` reste meilleur.
- Integration la moins couteuse : exporter la forme, la faire rendre en vues tournantes par le moteur de `kicad3d.py`, garder l'image dans `app/assets/`.
- Licence GPL-3.0 : l'appeler comme programme separe, ne pas copier son code dans Breeze. Projet cree le 2026-12-02 : figer la version.
- Hors du chemin principal tant que P0-P2 ne sont pas passes.
