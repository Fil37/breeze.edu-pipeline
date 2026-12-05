# Feuille de route vers l'excellence de Breeze

## 1. Position actuelle

Breeze dispose deja d'une architecture serieuse pour produire des videos pedagogiques:

- recherche de sujet, anti-repetition et recherche sourcee;
- generation de script, storyboard, QA scientifique et corrections;
- composantes animees typrees et controlees par Pydantic;
- rendu HTML/Playwright, voix, sous-titres, montage FFmpeg et adaptation verticale;
- supervision des incidents, provenance des runs, couts, publication avec approbation;
- dashboard, librairie d'assets, catalogue de pieces electroniques et tests ciblés.

Le niveau actuel est deja superieur a une simple generation de texte ou a une IA qui dessine librement. Le verrou suivant n'est pas l'ajout d'un nouveau moteur generatif principal. C'est l'augmentation de la **variete visuelle**, de la **continuite spatiale**, de l'**energie cinematographique** et de la **progression pédagogique**.

### Constats issus des instances locales

- La majorite des scenes utilise encore un layout `circuit`, y compris pour les sujets d'economie ou de physique.
- Les fichiers `render_manifest.json` signalent encore des chevauchements ou elements hors cadre.
- Les QA electroniques, physiques et economiques contiennent surtout des corrections factuelles de formule, de polarite ou de position.
- Plusieurs domaines reutilisent une grille tres similaire: titre, schéma principal, formule a droite, petites annotations.
- Les plans sont deja pedagogiquement solides, mais ils peuvent etre perçus comme trop statiques ou trop “techniques”.
- Le catalogue de pieces contient beaucoup de composants conceptuels documentés, mais peu sont integres a la veritable API de storyboard du renderer.

## 2. Objectif editorial

Chaque video doit suivre une progression qui maintient l'attention sans compromettre la rigueur:

1. **Accroche visuelle** : une contradiction, une surprise ou une situation familiere.
2. **Question claire** : une seule question sur l'ecran, en moins de 80 caracteres.
3. **Plan oral et visuel** : 2 ou 3 parties compréhensibles, annoncees sur le hook ou juste après.
4. **Construction progressive** : une nouvelle idée par scène, une seule idée principale.
5. **Preuve visible** : mesure, calcul, experience, graphique ou comparaison.
6. **Moment aha** : l’idée devient visible avant d'être répétée.
7. **Clôture active** : réponse explicite, synthese courte, application, aucune nouvelle question.

Un bon rythme n'est pas un maximum d'effets. C'est une alternance entre:

- stabilite pour comprendre;
- mouvement pour focaliser;
- gros plan pour verifier;
- comparaison pour relier;
- silence relatif pour faire tomber l’information;
- regain d’energie pour le aha.

## 3. Priorités globales

### P0 — obligatoire avant toute extension visuelle

Ces travaux rendent le pipeline plus fiable et mesurable.

1. **Zero chevauchement resolu avant rendu**
   - Les `layout_conflicts` ne doivent plus etre recurrences acceptables.
   - Ajouter une validation finale stricte sur les boîtes réelles du Playwright.
   - Distinguer les conflits bloquants des simples avertissements.
   - Bloquer ou corriger automatiquement tout objet hors cadre.

2. **Pipeline visuel versionné**
   - Ajouter une version du rendu à `manifest.json`.
   - Conserver une empreinte de chaque `storyboard.json`, `qa.json`, et configuration de theme.
   - Permettre la comparaison exacte entre deux generations du meme sujet.

3. **Tableau de bord de qualité visuelle**
   - Mesurer les conflits layout, la densité par scène, les scènes en surcharge, le nombre d’actions, la distance de mouvement, les changements de template et la duree des prises.
   - Stocker ces metriques dans `render_manifest.json`.
   - Afficher un score de qualité visuelle séparé du score pédagogique.

4. **Catalogue d’assets strictement typé**
   - Chaque objet possède un identifiant stable, une licence, une vue minimale, une taille, un style et une compatibilité.
   - L’LLM ne choisit que des identifiants existants.
   - Un composant inconnu devient une erreur ou une alerte explicite, jamais un fallback silencieux.

5. **Tests visuels automatisés sur desktop et vertical**
   - Ajouter un jeu de captures de référence pour 1920x1080 et 1080x1920.
   - Comparer les captures sur les scènes critiques sans bloquer sur les variations imperceptibles.
   - Vérifier les zones titre, instrument, formule et sous-titre.

### P1 — amélioration rapide de la qualité

6. **Templates narratifs supplementaires**
   - Remplacer `circuit` comme défaut universel par une selection réelle:
     - `hook_context` pour une scène de situation réelle;
     - `mechanism_closeup` pour un mécanisme ou un appareil;
     - `before_after` pour une comparaison;
     - `split_experiment` pour voir et mesurer;
     - `timeline` pour une evolution historique ou économique;
     - `formula_walkthrough` pour une preuve pas à pas;
     - `full_view_detail_view` pour une vue générale puis un gros plan;
     - `misconception_reveal` pour un avant/apres du raisonnement;
     - `synthesis` pour la clôture.

7. **Caméra virtuelle déterministe**
   - Ajouter des actions `camera_push`, `camera_pull`, `camera_pan`, `camera_track`, `camera_focus`, `camera_reset`.
   - Les mouvements suivent une boite cible, pas une coordonnée arbitraire.
   - Limiter toute caméra à une échelle lisible et stable sur le titre, les sous-titres et les instruments.

8. **Transitions explicites entre scènes**
   - `cut` pour une preuve rapide;
   - `fade` pour changer de niveau;
   - `wipe` pour comparer;
   - `push_left/right` pour faire avancer une séquence;
   - `zoom_through` pour passer du contexte au mecanisme;
   - `match_move` pour relier deux representations du même objet.

9. **Jeu d’animation par objet**
   - Apparition, mise en évidence, fonctionnement, mesure, retrait, transmission, comparaison et fermeture.
   - Chaque action doit avoir une duree minimale lisible et un mot cue précis dans la narration.
   - Eviter l’empilement de plus de deux mouvements simultanes dans une meme scène.

10. **Un seul cliché du mecanisme par plan**
   - Vue generale; ensuite agrandissement sur une partie; ensuite mesure ou action; ensuite retour.
   - Cette progression est plus efficace qu'une seule page surchargée.

11. **Hiérarchie typographique renforcée**
   - Un titre court, une phrase-clé courte, une formule détaillée seulement si nécessaire.
   - Maximum 1 formule principale par scène.
   - Maximum 1 tableau dense par scène.
   - Formules calculables, pas nombres isolés.

12. **Sons de design synchronises**
   - Sons faibles liés aux apparitions, mesures, basculements et aha.
   - Aucun bruit permanent pendant l'explication.
   - Courbes d'atténuation explicites pour ne pas masquer la voix.

### P2 — diversification des objets

13. **Oscilloscope**
   - Grille, 2 voies, déclenchement, curseurs Δt/ΔV.
   - Traces exactes de sinus, carre, triangle, exponentielle et signal mesure.
   - Source open: [Siglent](https://siglent.com/) n'est pas open; construire le composant graphiquement ou reutiliser des illustrations librement licenciées.
   - Mode open logiciel pour calculer les traces dans Python puis les dessiner dans le renderer.

14. **GBF/Fonction générateur**
   - Formes, frequence, amplitude, offset.
   - Relier directement l'amplitude et la frequence à l'oscilloscope.

15. **Ohmmètre normalise**
   - Renommer la capacité actuelle `OHMMETER` dans le type public.
   - Mode Ω, continuite, source interne, circuit hors tension.
   - Calcul exact de la mesure entre deux pins.
   - Représenter l'écart entre 1 kΩ seul, 1 kΩ en parallèle, et 1 kΩ en série.

16. **Alimentation, banc de mesure et multimètre**
   - CV/CC, tension, intensite limitee, polarite, beeper.
   - Ne pas mélanger l'instrument ohm et sa source propre avec la pile du circuit.

17. **Pièces Fritzing vérifiées**
   - Créer un catalogue autorisé avec résistance, condensateur, diode, LED, transistor, Arduino, relais, moteur, breadboard, potentiometre et photorésistance.
   - Conserver les licences CC BY-SA 3.0 et l'attribution.
   - Source open: [Fritzing Parts](https://github.com/fritzing/fritzing-parts).

18. **Pièces 3D exactes**
   - Integrer les composants STEP/WRL selectionnés de [KiCad packages3D](https://github.com/KiCad/kicad-packages3D).
   - Priorite: resistances, condensateurs, boitiers, LED, interrupteurs, broches, cartes, connecteurs.
   - Ne pas importer un modèle massif sans validation du volume et du port.

19. **RC/RL/RLC**
   - Courbe charge/decharge, τ, réponse, fréquence de coupure, phase et energie.
   - Calculs deterministes par Python, pas dessinantion approximative.

20. **Bode, FFT et spectre**
   - Deux modes: courbe 2D exacte ou representation visuelle simplifiée.
   - Identifier les pôles, zéros, asymptotes, harmoniques et coupure.

21. **Objets économiques contextuels**
   - Marché avec offre/demande, banque, entreprise, taxe, revenu, patrimoine, seuil, bascule monetaire.
   - Reutiliser les icons Lucide plus des assets `bank`, `cart`, `coins`, `scale`, `gauge`.

22. **Objets mathématiques manquants**
   - Polygone, plan complexe, champ vectoriel, matrice, réseau probabiliste, surface 3D, équation pas à pas.
   - Reutiliser la couche geometrie ouverte de WebGL/Canvas au lieu d’un nouveau moteur IA.

23. **Objets de physique manquants**
   - Champ électrique/magnetique, pression fluide, gaz, cycles thermodynamiques, optique, interférences, Doppler, atome/spectre.
   - Distinguer toujours le modèle exact du modèle approximatif.

### P3 — augmentation narrative contextuelle

24. **Plans réels locaux pour le hook**
   - Garder Pixabay/Pixabay et Wikimedia comme sources initiales.
   - Ajouter une provenance complète et un cache local par clip.
   - Vérifier les licences avant publication commerciale.
   - Pour chaque hook, chercher une situation réelle qui illustre directement l'erreur commune.

25. **Bibliothèque de contextes par domaine**
   - Électronique: atelier, laboratoire, breadboard, smartphone, chargeur, led, moteur.
   - Physique: mer, pendule, voiture, ressort, plan incline, lune, satellite, terre, orage.
   - Mathematiques: tableau, prix, course, partage, échelle, population, système.
   - Economie: banque, supermarché, salaire, entreprise, seuil fiscal, chantiers, monnaie.

26. **Personnages ou guides multiples**
   - Eviter de transformer tous les sujets en pièces abstraites.
   - Utiliser un petit personnage ou un expert constant pour guider, questionner et vérifier.
   - Le personnage doit être un guide explicatif, pas une tête parlante decorative.

27. **Narration plus incarnée**
   - Montrer ce que la voix annonce avant de le dire, au lieu d’apporter l’explication uniquement apres.
   - Utiliser des gestes visuels: placer, tirer, mesurer, comparer, surligner, annuler.
   - Synchroniser les mots-clefs et les actions avec les cue exactes du script.

28. **Hook testable**
   - Construire 3 accroches par sujet:
     - paradoxale;
     - quotidienne;
     - expérimentale.
   - Mesurer leur taux de conservation dans les tests internes.
   - Conserver seulement celle qui produit le meilleur comprehension/attention.

## 4. Architecture technique recommandée

### A. Garder le cœur déterministe

Ne pas faire écrire le dessin complet par le LLM. `agent003` écrit la narration, `agent004` choisit des objets existants et des actions, `agent005` vérifie, `agent010` rend.

Ajouter trois couches:

```text
agent004
  -> VisualIntent JSON typé
  -> catalog lookup
  -> assets disponibles

LayoutSolver
  -> positions, collisions, zones
  -> camera proposal

agent010
  -> scènes HTML/Canvas/Blender
  -> FFmpeg
```

### B. Ajouter un renderer spécialisé open source

Le renderer HTML reste utile pour:

- les composants rapides;
- les textes, formules, tableaux, graphes;
- les animations précises;
- les circuits et mesures;
- les tests offline.

Ajouter en option:

- **Manim Community** pour des séquences mathématiques ou physiques plus cinématographiques;
- **Three.js** pour des vues 3D légères dans le navigateur;
- **Blender headless** pour les objets 3D difficiles, les cutaways et les vues réalistes non génératives;
- **ComfyUI + Wan/VACE/LTX** uniquement pour quelques plans contextuels, jamais pour le contenu factuel critique.

### C. Artifacts reproductibles

Pour chaque scène, produire:

- une capture avant action;
- une capture après action;
- une animation frame par frame;
- un log des boîtes mesurées;
- une empreinte du template;
- une liste des assets utilisés;
- une licence/attribution pour chaque asset.

### D. Catalogue d’assets

Structure suggérée:

```text
app/assets/catalog/
  manifest.json
  electronics/
  physics/
  mathematics/
  economics/
  general/
  footage/
```

Chaque entrée doit contenir:

```json
{
  "id": "multimeter_bench",
  "kind": "instrument",
  "format": "svg",
  "license": "MIT",
  "source": "...",
  "ports": ["probes"],
  "states": ["voltage", "ohm", "continuity"],
  "supports_animation": ["measure", "beep", "set_value"],
  "attribution": "..."
}
```

## 5. Rédaction du script pour l’attention

### Règles à renforcer dans `agent003`

- Une scène répond à une question précise.
- Une scène ne contient qu’un seul verbe d’explication central.
- Le sujet apparaît dans les 5 premières secondes ou dans le premier acte visuel.
- L’exemple garde les mêmes valeurs sur toute la scène.
- Les termes techniques sont expliqués dès la première occurrence.
- Toute mesure est répétée par le son et visible à l’écran.
- Les annonces du plan doivent correspondre exactement aux scènes suivantes.
- Le dernier mot est une fermeture, pas une redemande.

### Rythme conseillé

- Hook: 8 à 15 secondes.
- Plan: 8 à 12 secondes.
- Une scène explicative: 12 à 22 secondes.
- Comparaison finale: 10 à 20 secondes.
- Total: rester dans la fourchette actuelle de 90 à 180 secondes.

Ne pas chercher artificiellement à rendre chaque scène de même duree. Une prise difficile peut durer plus longtemps si elle contient une mesure ou une demonstration; une transition peut être plus courte.

## 6. Amélioration de `agent004`

Créer une phase distincte:

```text
1. Propose un VisualIntent minimal.
2. Résout les IDs contre le catalogue.
3. Propose des actions temporelles.
4. Vérifie la cohérence narration/plan.
5. Vérifie les portées et positions.
6. Demande une correction ciblée si nécessaire.
```

Ajouter trois classes de storyboard:

- **Representational**: le schema exact;
- **Transformational**: changement visible d'un état;
- **Contextual**: situation réelle autour du concept.

Interdire au moteur de transformer une scène `Representational` en une analogie visuelle non prévue.

## 7. Amélioration de `agent005`

Ajouter des critères visuels:

- densité d’éléments;
- nombre de concepts simultanes;
- durée sans mouvement;
- taille minimale du texte;
- lisibilité du chiffre mesure;
- répétition de palette;
- progression du plan;
- différence entre scènes voisines;
- robustesse sur 1080p et vertical;
- qualité du moment aha.

Ajouter des niveaux:

- `blocking` pour une erreur scientifique ou de compréhension;
- `corrected` pour une amélioration automatique;
- `polish` pour une amélioration optionnelle;
- `keep_despite` pour un compromis accepté avec justification.

## 8. Amélioration de `agent010`

### Rendu

- Pré-calcule toutes les positions avant de dessiner les animations.
- Anime seulement les propriétés nécessaires.
- Utilise des courbes d’ease cohérentes.
- Ne bouge jamais une explication pendant qu’elle est lue sans nécessité.
- Anime le déplacement avec des trajectoires visibles, pas des sauts.
- Ajoute des strobe frames ou des marqueurs temporels lors des mesures.

### Dimensions

- Maintenir une différence nette entre horizontal et vertical.
- Ne pas simplement recopier le layout horizontal avec un crop.
- Adapter les instruments, tableaux et formules à chaque ratio.

### Performance

- Mise en cache des captures fixes.
- Pré-rendu des composants lourds en PNG/WebP.
- Recalculer uniquement les scènes modifiées.
- Rendre les scènes en parallèle si les ressources le permettent.
- Reprendre les scenes échouees sans refaire l’intégralité du run.

### Qualité vidéo

- Ajouter une règle de netteté minimale.
- Vérifier les sous-titres sur fond sombre et clair.
- Limiter les polices trop petites.
- Ajouter des transitions de noir ou de fondu.
- Vérifier l’audio au début et a la fin de chaque scène.

## 9. Bibliotheque open source recommandée

### Première priorité

- Fritzing Parts: composants électroniques exacts.
- KiCad packages3D: objets électroniques 3D.
- Lucide: UI, symboles, mesures et navigation.
- Fluent Emoji 3D: objets du quotidien déjà utilisé dans Breeze.
- Manim Community: graphes, démonstrations mathématiques, vecteurs.
- Three.js: vues 3D légères dans le navigateur.
- FFmpeg: rendu, concaténation, format, coupe, loudness.
- Playwright/Chromium: rendu frame, mesure, test et capture.
- FFprobe: duree, resolution, FPS, canaux audio.

### Deuxième priorité

- Blender: scènes scientifiques ou contextuelles à 3D exacte.
- Poly Haven: décors, textures, HDRI sous licences vérifiées.
- glTF-Sample-Assets: objets interchangeables.
- Wikimedia Commons: images réelles vérifiées fichier par fichier.
- NASA 3D Resources: espace, satellites, planètes, engins.
- Kenney: objets simples, interface et pièces de jeu.
- VACE/Wan/LTX: uniquement pour des plans contextuels optionnels.

### Trois principes open source

1. Ne pas intégrer une ressource sans enregistrer sa licence.
2. Préférer les ressources procédurales réutilisables aux images uniques.
3. Garder une version locale de chaque asset utilisée.

## 10. Utiliser l’IA payante uniquement comme accélérateur

Une API payante peut être utile pour:

- créer un plan contextuel rare;
- produire une image de reference une fois;
- proposer plusieurs directions artistiques;
- transformer une scène de référence en une courte transition.

Elle ne doit pas être utilisée pour:

- déterminer une valeur scientifique;
- dessiner un circuit exact;
- écrire la mesure d’un instrument;
- faire varier les lois, formules ou unités;
- produire une pièce manquante sans validation humaine;
- remplacer l’animation frame par frame déjà deterministe.

Provider ideal: plusieurs options via Runway ou Luma peuvent être testees, mais Breeze doit conserver une couche d’abstraction pour pouvoir remplacer le fournisseur.

## 11. Mesures de succès

### Attention

- 70% des spectateurs dépassent le hook.
- 50% arrivent à la preuve centrale.
- 30 à 40% atteignent le aha.
- Retention stable après les 15 premières secondes.
- Aucun pic de sortie lié à un long titre ou une surcharge visuelle.

### Compréhension

- L’audience peut expliquer l’idée en une phrase.
- L’audience reconnait la différence entre modèle idéal et réalité.
- L’audience peut identifier la formule active.
- L’audience peut identifier l’objet qui mesure.
- Les valeurs sont rappelées sans ambiguité.

### Qualité technique

- 0 conflit layout bloquant.
- 0 objet hors cadre.
- 0 scène sans action mesurable.
- 0 texte illisible sur horizontal ou vertical.
- 0 incohérence script/storyboard.
- 100% des assets critiques avec licence enregistrée.
- Reprise possible après interruption.

### Production

- Temps moyen de generation suivi par scene.
- Cout LLM suivi par agent.
- Cout TTS suivi par voix.
- Cout assets suivi si une API externe est utilisée.
- Nombre de révisions QA suivi.
- Nombre de reecriture agent003/agent004 suivi.

## 12. Plan d’implémentation propose

### Semaine 1: fiabilite visuelle

- Corriger tous les layouts qui restent en conflit.
- Ajouter des captures verticales de référence.
- Activer des erreurs bloquantes sur les éléments hors cadre.
- Mesurer la densité par scène.
- Introduire la phase `synthesis` pour les fins.

Livrables:

- tests layout améliorés;
- rapport visuel dans `render_manifest.json`;
- baseline de captures par domaine.

### Semaine 2: templates et camera

- Ajouter 4 templates: `hook_context`, `full_detail`, `comparison`, `misconception_reveal`.
- Ajouter push/pull/pan.
- Introduire les transitions structurées.
- Réduire les titres superposés.

Livrables:

- un nouveau `layout_template` validé;
- tests de camera;
- exemples par domaine.

### Semaine 3: instruments et pieces P1

- Normaliser `OHMMETER`.
- Ajouter `OSCILLOSCOPE`.
- Ajouter `FUNCTION_GENERATOR`.
- Ajouter `RC_RL_RLC`.
- Ajouter `BODE` ou `SIGNAL_SPECTRUM`.

Livrables:

- 5 pièces electroniques intégrées bout en bout;
- tests hors ligne;
- assets Fritzing vérifiés.

### Semaine 4: contexte et assets

- Enrichir le catalogue Fluent, Lucide et Fritzing.
- Ajouter des clips Pixabays sélectionnés par domaine.
- Faire une carte d’assets disponible à l’agent004.
- Interdire les objets absents du catalogue.

Livrables:

- catalogue complet avec licences;
- moins de fallback générique;
- hooks plus contextuels.

### Semaine 5: narration et aha

- Générer 3 hooks possibles puis choisir.
- Ajouter des actions `before`, `proof`, `aha` dans le storyboard.
- Ajouter une métadonnée de moment aha.
- Mesurer la place du aha dans la vidéo.

Livrables:

- meilleure accroche;
- moment aha vérifié;
- clôtures plus fortes.

### Semaine 6: métrologie

- Dashboard attention/compréhension.
- Export des metriques de qualité.
- Comparaison A/B des templates.
- Rapport de run détaillé.

Livrables:

- boucle d’amélioration mesurée;
- données pour choisir les assets et templates suivants.

## 13. Liste de repos open source à intégrer en priorité

| Domaine | Dépôt/source | Utilité | Priorité |
|---|---|---|---|
| Composants électroniques | https://github.com/fritzing/fritzing-parts | pièces exactes et breadboards | P0 |
| Composants 3D | https://github.com/KiCad/kicad-packages3D | STEP/WRL exacts | P0 |
| Empreintes PCB | https://github.com/KiCad/kicad-footprints | plans PCB | P1 |
| Icônes générales | https://github.com/lucide-icons/lucide | UI, mesures, objets | P0 |
| Emoji 3D | https://github.com/microsoft/fluentui-emoji | objets du quotidien | P0 |
| Rendu mathématique | https://github.com/ManimCommunity/manim | démonstrations et graphes | P1 |
| Browser 3D | https://github.com/mrdoob/three.js | 3D légère | P1 |
| Assets simples | https://github.com/KenneyNL/Assets | objets 2D/3D | P2 |
| Décors/textures | https://github.com/Poly-Haven | HDRI, textures, matériaux | P1 |
| Modèles 3D glTF | https://github.com/KhronosGroup/glTF-Sample-Assets | objets standards | P1 |
| Multi-modèle vidéo open | https://github.com/Wan-Video/Wan2.1 | plans contextuels optionnels | P3 |
| Video editing open | https://github.com/ali-vilab/VACE | remplacement, masque, outpainting | P3 |
| LTX open | https://github.com/Lightricks/LTX-2 | keyframes et plans longue durée | P3 |
| Montage | https://github.com/FFmpeg/FFmpeg | muxing, export, loudness | P0 |
| Browser | https://github.com/microsoft/playwright | captures, tests et rendu | P0 |

## 14. Ce qu’il faut éviter

- Ne pas laisser l’LLM inventer des composants absents.
- Ne pas remplacer les données scientifiques par une image générative.
- Ne pas ajouter un objectif “plus réaliste” sans amélioration pédagogique mesurable.
- Ne pas utiliser un asset sans licence vérifiée.
- Ne pas mélanger les sources de mesure:
  - instrument du circuit;
  - source interne du ohmmetre;
  - alimentation du circuit.
- Ne pas multiplier les objets pour créer l’impression de richesse.
- Ne pas ajouter une musique forte sous une explication dense.
- Ne pas afficher plus d’une idée graphique principale par scène.
- Ne pas confondre mouvement et animation: le mouvement doit avoir une raison explicative.

## 15. Décision recommandée

La meilleure trajectoire pour Breeze est hybride, mais déterministe au centre:

```text
Script exact
  -> Storyboard typé
  -> Catalogue d'assets
  -> Layout exact
  -> QA scientifique
  -> Renderer HTML/Blender/Manim
  -> Clips contextuels rares via une API optionnelle
  -> FFmpeg et sous-titres
  -> publication
```

Les investissements les plus rentables sont, dans cet ordre:

1. templates et caméra;
2. correction complète des layouts;
3. catalogue d’assets licenciés;
4. oscilloscope, ohmmètre, GBF et filtres;
5. captures automatisées verticales;
6. hooks contextuels plus cinématographiques;
7. rendu 3D exact pour objets rares;
8. API vidéo uniquement pour les plans contextuels optionnels.

Avec cette trajectoire, Claude ou un autre LLM reste un concepteur de narration et de mise en scène. Le logiciel, les objets et les lois scientifiques restent vérifiables, reproductibles et indépendants d’un GPU cloud.

## 16. Avancement

### 2026-12-05

- **Recherche en direct** (hors roadmap, demandé) : `app/web_research.py`. agent001 réécrit sa recherche à partir
  d'articles Wikipedia lus au moment du run, ouvre chaque URL citée, et trace tout dans `research.json`
  (`live_research`). Avant cette date, toutes les recherches (dont la vidéo Riemann) venaient de la mémoire du LLM.
- **Mode Histoire** (demandé) : `--story` / case « Histoire ». Chronologie sourcée jusqu'au sujet, puis
  explication ; vidéo de 3 à 5 minutes ; frise `TIMELINE` qui se remplit pendant l'acte 1.
- **P0.2 Pipeline versionné** : `manifest.json` porte le commit du code et le sha256 de chaque fichier écrit.
- **P0.3 Qualité visuelle** : `visual_quality` dans `render_manifest.json` (score /100) et sur la page de chaîne.
  Mesure des vidéos actuelles : maths 83, physique 79, économie 71, électronique 35 (7 chevauchements) ;
  toutes les scènes des 4 chaînes en `circuit`, une seule transition (`fade`).

Prochaines étapes conseillées, dans l'ordre : P1.6 (nouveaux templates, la pénalité « one_template » le montre),
P0.1 (chevauchements bloquants : l'électronique en a 7), P1.7 (caméra).

### 2026-12-05 (suite) : transistors et nouveaux composants

- **BJT** (NPN, et PNP via `"polarity": "pnp"`), modes bloqué / actif / saturé, placement « émetteur commun » (`layout_solver.place_bjt`) : cause des deux échecs « Les transistors » (le BJT n'existait pas).
- **10 symboles** tirés de schemdraw (MIT) et de l'Electrical Symbol Library (CC0) → `app/assets/schematic/symbols.json` : condensateur (polarisé ou non), bobine, Zener, photodiode, LDR, fusible, quartz, moteur, buzzer, haut-parleur, chacun avec un état animé. Dessinés en `<image>` (aucun innerHTML).
- **Seeed Studio** : 10 cartes et modules Grove en REAL_PART ; vidéo alors créditée et proposée sous CC BY-SA 4.0.
- **Instruments et signaux** (`app/signals.py`, calculs exacts en Python, la page ne fait que dessiner) :
  `FUNCTION_GENERATOR` (GBF : sinus, carré, triangle, dent de scie, continu), `OSCILLOSCOPE` (2 voies, 10 × 8 divisions,
  même calibre pour les deux voies, filtre RC du 1er ordre en régime établi, charge/décharge RC, curseurs période,
  amplitude, τ, déphasage, gain), `BODE_PLOT` (passe-bas, passe-haut ordre 1 ou 2, passe-bande ; asymptotes, fc à −3 dB,
  lecture d'un point), `TIMING_DIAGRAM` (horloges, bits, bascules D sur front montant, diviseur par 2, portes).
- **Circuits intégrés** : `NE555` (astable / monostable, f = 1,44 / ((R1 + 2 R2) C) écrite dessus), `D_FLIPFLOP`.
- Placement « banc de mesure » (`layout_solver.place_bench`) : GBF à gauche, le filtre au milieu, l'oscilloscope à droite.
- Test : `app/tests/test_signals.py`.
- `SPECTRUM` : les harmoniques d'un signal périodique (série de Fourier exacte, éventuellement après un filtre) et le
  signal reconstruit harmonique par harmonique.
- RLC série : réponse indicielle exacte sur l'oscilloscope (pseudo-période, Q, dépassement, régimes critique et
  apériodique), énergie ½ C U² ; `BODE_PLOT` calculé à partir de R, C (ou R, L, C : f0 et Q).
- `OHMMETER` : type public, lu comme le multimètre en Ω / continuité (mesure exacte entre deux broches, circuit hors
  tension, bip sous 30 Ω, déjà en place).
- **Pièces 3D KiCad** (`PART_3D`) : 15 modèles VRML de kicad-packages3D (résistance, LED, diode, condensateurs,
  TO-92, TO-220, DIP-8, DIP-14, bouton, quartz, buzzer, potentiomètre, bobine, barrette) pré-rendus par
  `app/render/kicad3d.py` (z-buffer numpy, ombrage lissé, reflets, ombre douce) en 12 vues ; la pièce peut tourner
  sur elle-même (`{"turn": true}`). Crédit KiCad CC BY-SA 4.0 dans la description. Test : `app/tests/test_kicad3d.py`.

### 2026-12-05 (suite) : les autres chaînes

- **Mises en page** (P1) : deux nouvelles pages. `myth_reveal` : « Idée reçue » (rouge, barrée) | « En réalité »
  (verte, révélée à sa première chose), proposée quand la narration corrige une croyance. `focus` : un seul visuel,
  grand, sous un projecteur, proposé à toute scène sans circuit (3 entités au plus) et imposé à une scène qui
  répète la mise en page de la précédente (les vidéos maths, physique, économie et allemand étaient tout en `circuit`).
- **Transitions** (P1.8) : `transition_in` choisie par scène (fondu au début, coupe après un zoom, balayage pour une
  comparaison, zoom à travers pour un focus, poussée sinon ; jamais deux fois la même de suite), rendue à l'entrée
  de la scène. Test : `app/tests/test_templates_transitions.py`.
- **Pièces calculées** (§21 à 23, et l'allemand) : `app/pieces/` calcule tout en Python et passe à la page des
  calques de formes simples, révélés un par un (`{"step": n}`), avec chemins qui se tracent, formes qui se
  déforment, gaz et ondes animés.
  - Économie : MARKET (équilibre, déplacement, taxe et son incidence, prix plafond/plancher, surplus), TAX_BRACKETS
    (taux marginal ≠ taux moyen), BREAK_EVEN, COMPOUND, EXCHANGE.
  - Physique : FIELD_LINES (charges, aimant, courants ; lignes intégrées), OPTICS (lentille convergente ou
    divergente, trois rayons, image ; réfraction de Snell, réflexion totale), GAS (PV = nRT), PV_CYCLE (travail =
    aire, transformations vérifiées), INTERFERENCE (i = λD/a), DOPPLER, ATOM_SPECTRUM (hydrogène, Rydberg).
  - Maths : POLYGON (côtés, angles, aire, Pythagore), COMPLEX_PLANE (produit = rotation, somme, conjugué, racines),
    MATRIX (déformation du plan, déterminant ; produit case par case), VECTOR_FIELD (nature de l'origine par trace
    et déterminant), SURFACE_3D (maillage, lignes de niveau, point critique).
  - Allemand : DECLENSION (tables de la grammaire, adjectifs), CONJUGATION (règles du présent, verbes forts et
    irréguliers, Perfekt), VOCAB_CARD (genre en couleur, pluriel).
  - Test : `app/tests/test_drawn_pieces.py` (chaque calcul vérifié à la main, chaque pièce rendue).
- Reste : bruitages discrets, personnage guide, trois accroches testées par sujet (§26 à 28).
