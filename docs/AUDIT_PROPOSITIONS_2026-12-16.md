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

## Complément — expérience de l’interface (revue statique)

Cette passe porte sur les gabarits et flux décrits dans le code, sans navigation visuelle du tableau de bord. Ce sont des améliorations proposées, pas des défauts confirmés en exécution.

- **Rendre la revue de publication directement exploitable.** Sur la fiche de chaîne, présenter dans un même aperçu la vidéo finale, les sous-titres, les contrôles QA et les faits encore non vérifiés; depuis chaque échec ou refus, fournir un lien vers l’étape à corriger. Les formulaires demandent une approbation séparée et le tableau suit déjà les étapes, mais l’état « vérification non exécutée » mérite un badge visible avant validation ([fiche de chaîne](../app/web/templates/breeze_page.html#L15), [revue QA](../app/web/templates/breeze_page.html#L181)).
- **Clarifier le coût avant lancement.** Le formulaire affiche une estimation et des options Story/publication; distinguer estimation, coût du dernier run et éventuels coûts supplémentaires, avec l’effet de chaque option expliqué au même endroit ([formulaire de lancement](../app/web/templates/breeze_page.html#L15)).
- **Soigner l’aperçu mobile.** Conserver une prévisualisation verticale avec sous-titres et zone de sécurité avant l’approbation TikTok, plutôt que de devoir la vérifier après téléchargement ([aperçu de publication](../app/web/templates/breeze_page.html#L181)).

## Points forts à préserver

- Approbation humaine de la publication et empreintes des éléments approuvés : [`agent008_platformpublisher.py`](../app/agent/agent008_platformpublisher.py#L214).
- Vérification de sources et possibilité de mettre en quarantaine les faits non étayés : [`web_research.py`](../app/web_research.py#L646).
- Protection locale du tableau de bord déjà présente, à conserver dans les évolutions d’interface.

## Sources de référence

- [NIST SSDF 1.1](https://csrc.nist.gov/Pubs/sp/800/218/Final) — intégrer la sécurité et la reproductibilité au cycle de développement.
- [OWASP ASVS 5.0](https://asvs.owasp.org/downloads/) — exigences vérifiables pour les contrôles d’application.
- [Conditions YouTube](https://in.youtube.com/t/terms) et [politique de propriété intellectuelle TikTok](https://t.tiktok.com/legal/page/global/copyright-policy/en) — à consulter lors de l’évolution des flux de publication et de gestion des droits. Ces documents ne remplacent pas une analyse juridique propre à l’usage du projet.
