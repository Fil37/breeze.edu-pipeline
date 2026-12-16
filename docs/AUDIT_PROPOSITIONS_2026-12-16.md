# Audit et propositions d’amélioration — L_breeze

**Date :** 16 décembre 2026
**Périmètre :** revue statique du dépôt et de son fonctionnement décrit dans le code. Aucun fichier applicatif modifié, aucun test ni scan dynamique lancé pendant cette revue. Le complément UX est une revue statique des gabarits et flux; aucun contrôle visuel en navigateur n’a été réalisé.

## Synthèse

L_breeze a déjà de bonnes barrières de publication : une personne approuve le résultat, puis le système vérifie que la vidéo et ses métadonnées n’ont pas changé depuis cette approbation. La recherche Web conserve aussi des éléments de provenance et peut vérifier les citations. Le point faible est que la vérification des faits par citation est activée comme une compétence optionnelle.

## Priorités

### P1 — Rendre la vérification des faits incontournable ou visible

Dans [`agent001_conceptresearcher.py`](../app/agent/agent001_conceptresearcher.py#L355), `stamp_sources` appelle `verify_facts` uniquement si `quote_check` est active. Sinon, le code compte tous les faits comme conservés. Une source ouverte et présente dans le dossier ne prouve pas automatiquement chaque fait qui lui est attribué.

**Mise en œuvre proposée :**

1. Décider si la vérification par citation est obligatoire pour les vidéos factuelles. Si oui, en faire une étape de qualité bloquante, indépendante d’une activation manuelle de compétence.
2. Sinon, enregistrer explicitement `fact_check_status=not_run` et afficher ce statut dans la supervision et l’aperçu de publication.
3. Ajouter à la revue humaine une liste de faits non vérifiés, avec leur citation et leur source, avant l’approbation finale.
4. Ajouter des cas de régression pour une citation absente, une citation qui ne contient pas le chiffre annoncé et une source inaccessible.

La vérification des sources est déjà distincte dans [`web_research.py`](../app/web_research.py#L677), ce qui fournit une bonne base pour séparer « source consultée » de « fait étayé ».

### P2 — Reproduire les rendus et réduire les mises à jour surprises

`requirements.txt` contient plusieurs dépendances installées avec des versions ouvertes et aucun workflow GitHub n’a été trouvé. Une résolution différente des paquets peut modifier le rendu, la voix ou le comportement d’upload sans changement de code.

**Mise en œuvre proposée :** générer un lockfile avec versions et empreintes, puis un workflow CI qui exécute la suite existante et rend une courte vidéo de référence. Archiver les versions FFmpeg, navigateur, polices et moteurs de synthèse vocale avec le rendu.

### P2 — Contrôler le résultat final, pas seulement les étapes

Ajouter une vérification d’artefact après rendu : présence et synchronisation des sous-titres, lisibilité sur écran mobile, niveau audio, durée, fichiers manquants et aperçu de scènes. Conserver un contrôle humain avant publication.

## L_breeze — audit complémentaire de l’interface

**Niveau de preuve :** dashboard rendu dans Chromium à 1440 px; pipeline, cartes d’approbation et parcours mobile non exercés intégralement.

- **P1 — Faire apparaître l’état de vérification factuelle avant approbation.** La page de chaîne affiche le pipeline et les éléments de publication; intégrer un badge « non exécutée / partielle / vérifiée » à la carte QA et à l’écran d’approbation, avec le lien vers les faits et citations concernés. Une vidéo peut ainsi rester clairement non vérifiée même quand son run est réussi ([pipeline et publication](../app/web/templates/breeze_page.html#L15)).
- **P1 — Donner une revue de publication complète.** Rassembler vidéo finale, version verticale, sous-titres, score QA, crédits et coût du run avant la demande de publication. Les informations existent dans des sections séparées; l’objectif est de réduire l’allers-retours entre pipeline et fichier téléchargé ([fiche chaîne](../app/web/templates/breeze_page.html#L181)).
- **P2 — Rendre l’aperçu vertical exploitable sur mobile.** Vérifier les sous-titres dans la zone sûre, avec aperçu portrait et contrôle de taille/contraste avant l’approbation TikTok. Distinguer estimation initiale et coût réellement enregistré dans l’historique.


**Références :** [WCAG 2.2, messages de statut](https://www.w3.org/WAI/WCAG22/Understanding/status-messages.html), [USWDS, visualisations de données](https://designsystem.digital.gov/components/data-visualizations/).

## Points forts à préserver

- Approbation humaine de la publication et empreintes des éléments approuvés : [`agent008_platformpublisher.py`](../app/agent/agent008_platformpublisher.py#L214).
- Vérification de sources et possibilité de mettre en quarantaine les faits non étayés : [`web_research.py`](../app/web_research.py#L646).
- Protection locale du tableau de bord déjà présente, à conserver dans les évolutions d’interface.

## Sources de référence

- [NIST SSDF 1.1](https://csrc.nist.gov/Pubs/sp/800/218/Final) — intégrer la sécurité et la reproductibilité au cycle de développement.
- [OWASP ASVS 5.0](https://asvs.owasp.org/downloads/) — exigences vérifiables pour les contrôles d’application.
- [Conditions YouTube](https://in.youtube.com/t/terms) et [politique de propriété intellectuelle TikTok](https://t.tiktok.com/legal/page/global/copyright-policy/en) — à consulter lors de l’évolution des flux de publication et de gestion des droits. Ces documents ne remplacent pas une analyse juridique propre à l’usage du projet.

## Vérification visuelle et retours — 16 décembre 2026

- Capture Chromium : [dashboard](evidence/l_breeze-dashboard-1440px.png). Le visuel des miniatures et étapes QA est fort; les pastilles sont nombreuses.
- **Ambiguïté sémantique :** « Videos ready 4 / 4 » apparaît avec un ✓ vert alors que « Channels in trouble 4 » est affiché. Les chiffres mesurent des choses différentes (fichier vidéo produit vs santé du canal), mais « ready » peut faire croire que la publication est validée. Renommer en « fichiers vidéo produits » et séparer l’état de validation du canal. Le calcul du résumé est dans [`page.py`](../app/web/page.py#L187).
- Agent Reach n’a pas remonté de vidéo d’usage vérifiable de cette application; les résultats « Breeze » trouvés étaient d’autres produits.

