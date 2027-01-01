"""breeze web UI: one plain Flask app, read-only. Run: python app/web/app.py (http://127.0.0.1:5000)

Pages: the dashboard (/), one page per channel (/channel/<channel_id>), the standup (/standup).
The last video of a channel plays from /video/<channel_id> (only a channel of routes.json, only its
video.mp4). The look is the studio kit's (~/ProjetPerso/studio-kit, v1.0): app/static/css/breeze_master.css
and its fonts beside it; English, or French by the "lang" cookie (/lang/fr); the system's theme, or
the "theme" cookie (/theme/light, /theme/dark); a Content-Security-Policy with a nonce per request, no
inline style. A channel is told by its logo (/logo/<channel_id>: its "watermark_by_channel" file in
settings.json), never by a colour: the kit keeps colours for states.
The standup is the kit's supervision (app/run_supervision.py on the socle app/supervision.py): what the runs
cost (app/costs.py's history), each agent's health over time, the open incidents and the recent errors. The
only thing this interface changes, by POSTs checked against the "csrf" cookie: an incident closed ("Resolved" / "Ignore",
which does not change the agent's health), an approval decided (a publication goes up only then, by agent008's
handler), skill activations proposed, and a run started.
Runs from the site (2026-11-21): a channel's page starts the orchestrator for that channel (an optional topic, or an
episode id; publication and analytics run unless « skip » is ticked), in the background, one run at a time (none while a
real run is going: the socle's busy_runs, or a run this site started still alive); its output goes to
app/instance/web_runs/<name>.log, read at /runs/<name>/log as plain text, the secrets of .env removed."""

import glob
import json
import os
import re
import subprocess
import time
import secrets
import sys
import threading
from datetime import datetime
from functools import partial
from urllib.parse import quote, unquote, urlencode

import jinja2
from flask import Flask, abort, g, redirect, render_template, request, send_file, send_from_directory, url_for

BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))   # the project, above app/web/
# Replace app/web/ (the script's folder) with the project root on the import path:
# otherwise `import app` would find this file instead of the app/ package.
sys.path = [BASE_DIR] + [p for p in sys.path if os.path.abspath(p or ".") != os.path.dirname(os.path.abspath(__file__))]

from app.web import page
from app import run_supervision
from app import prepared
from app import run_progress
from app import library
from app import voice_mend
from app.agent import db_connect

FONTS_DIR = os.path.join(BASE_DIR, "app", "assets", "fonts")
FONT_FILES = {"inter-latin-400-normal.woff2", "inter-latin-600-normal.woff2", "inter-latin-800-normal.woff2",
              "fira-code-latin-400-normal.woff2", "fira-code-latin-600-normal.woff2"}

app = Flask(__name__, template_folder="templates", static_folder=os.path.join(BASE_DIR, "app", "static"))
# the channel card lives in app/static/card/ (the ss_pro layout): app/static is a template folder too
app.jinja_loader = jinja2.ChoiceLoader([app.jinja_loader, jinja2.FileSystemLoader(os.path.join(BASE_DIR, "app", "static"))])
# breeze_(math) -> breeze_%28math%29 in links.
app.jinja_env.filters["quote"] = lambda text: quote(text, safe="")


def clock(value):
    """65.4 -> "1:05"; None -> "—"."""
    if not isinstance(value, (int, float)):
        return "—"
    return f"{int(value) // 60}:{int(value) % 60:02d}"


app.jinja_env.filters["clock"] = clock


def local(value, form):
    """An ISO time (UTC) in this computer's time; what cannot be read is shown as it is."""
    try:
        return datetime.fromisoformat(value).astimezone().strftime(form)
    except (TypeError, ValueError):
        return value or "—"


app.jinja_env.filters["local_time"] = lambda value: local(value, "%H:%M")
app.jinja_env.filters["local_day"] = lambda value: local(value, "%Y-%m-%d")


# The kit's colours by state: breeze's agent statuses -> the kit's badge and step classes.
BADGES = {"healthy": "healthy", "not_healthy": "warning", "critical": "critical", "revision_needed": "partial",
          "not_run": "pending", "skipped": "skipped", "prepared": "pending"}
STEPS = {"healthy": "succeeded", "not_healthy": "partial", "critical": "failed", "revision_needed": "partial",
         "not_run": "not_run", "skipped": "skipped"}
app.jinja_env.filters["badge"] = lambda status: BADGES.get(status, "plain")
app.jinja_env.filters["step"] = lambda status: STEPS.get(status, "not_run")

# The interface in French (cookie "lang"): the English of the pages -> French. What the channels produce
# (names, topics, titles, QA notes) is French already.
FRENCH = {
    # FACT_CHECK_VISIBLE (audit 2026-12-16)
    "fact-check not run": "vérification des faits non exécutée",
    "The facts below were not checked against their citation; a reviewer should confirm them.":
        "Les faits ci-dessous n'ont pas été vérifiés contre leur citation ; à confirmer en relecture.",
    "facts checked against their citation": "faits vérifiés contre leur citation",
    "source": "source",
    "fact(s) dropped: quote not found in the cited page": "fait(s) écarté(s) : citation introuvable dans la page citée",
    "Studio look": "Aspect studio", "Console look": "Aspect console", "Videos ready": "Vidéos prêtes", "Open": "Ouvrir",
    "Video files produced": "Fichiers vidéo produits",
    "Channels in trouble": "Chaînes en difficulté", "Open the worst": "Ouvrir la pire", "Active channels": "Chaînes actives",
    "active channels": "chaînes actives", "warning, to revise or critical": "en avertissement, à revoir ou critiques",
    "declared in routes.json": "déclarées dans routes.json", "Everything else": "Tout le reste",
    # ERROR_PAGE (2026-12-06)
    "Page not found": "Page introuvable", "Action not available here": "Action impossible ici",
    "This address does not exist, or what it pointed to has been deleted.":
        "Cette adresse n'existe pas, ou ce qu'elle désignait a été supprimé.",
    "This address only answers a form sent from the application.":
        "Cette adresse ne répond qu'à un formulaire envoyé depuis l'application.",
    "Something went wrong": "Une erreur est survenue",
    "The page could not be displayed. Try again in a moment.": "La page n'a pas pu s'afficher. Réessayez dans un instant.",
    "Back to home": "Retour à l'accueil",
    "Dashboard": "Tableau de bord", "Standup": "Point du jour", "Theme": "Thème", "Light": "Clair", "Dark": "Sombre",
    "Follow the system": "Suivre le système", "read-only": "lecture seule", "channels": "chaînes",
    "videos ready": "vidéos prêtes", "active": "actives", "failed": "en échec", "agents": "agents",
    "The channels, their latest video and the state of each agent at the last run.":
        "Les chaînes, leur dernière vidéo et l'état de chaque agent au dernier passage.",
    "No video yet": "Pas encore de vidéo", "theme": "thème", "No topic yet": "Pas encore de sujet",
    "Accuracy": "Exactitude", "Simplicity": "Simplicité", "Clarity": "Clarté", "Last run": "Dernier passage",
    "Next run": "Prochain passage", "Scenes": "Scènes", "never": "jamais", "disabled": "désactivée",
    "Open channel": "Ouvrir la chaîne", "Open": "Ouvrir", "audience": "public", "Platforms": "Plateformes",
    "channel disabled": "chaîne désactivée", "Latest video": "Dernière vidéo", "Untitled": "Sans titre",
    "Words to listen to": "Mots à écouter", "Perhaps said wrong": "Peut-être mal dits",
    "German words said alone": "Mots allemands dits seuls", "Names, never checked by someone": "Noms propres, jamais vérifiés",
    "heard": "entendu", "Pronunciation not checked": "Prononciation non contrôlée",
    "Rendered": "Rendue le", "voice": "voix", "render": "rendu", "Video outline": "Plan de la vidéo",
    "layout conflict(s) measured at render time": "conflit(s) de mise en page mesuré(s) au rendu",
    "No render manifest.": "Pas de manifeste de rendu.", "YouTube chapters": "Chapitres YouTube",
    "No video yet for this channel. Start a run with": "Pas encore de vidéo pour cette chaîne. Lancez un passage avec",
    "Quality check": "Contrôle qualité", "Verdict": "Verdict", "passed": "validé", "corrected": "corrigé(s)",
    "blocking": "bloquant(s)", "scene": "scène", "No issue found.": "Aucun problème relevé.",
    "Last 10 runs": "Les 10 derniers passages", "Run": "Passage", "Status": "État", "Topic": "Sujet",
    "QA revisions": "Révisions QA", "Duration": "Durée", "No run yet.": "Aucun passage pour l'instant.",
    "Channel": "Chaîne", "Statistics": "Statistiques", "Views and share watched of each video, read on YouTube.":
        "Les vues et la part regardée de chaque vidéo, lues sur YouTube.",
    "Refresh": "Actualiser", "Reading YouTube… this page refreshes by itself.":
        "Lecture de YouTube en cours… la page se recharge toute seule.",
    "Views": "Vues", "Videos": "Vidéos", "Share watched": "Part regardée", "Read": "Lu le", "Visibility": "Visibilité",
    "on YouTube": "sur YouTube", "average, each video weighted by its views": "moyenne, chaque vidéo comptant selon ses vues",
    "Last reading": "Dernière lecture", "By channel": "Par chaîne", "By video": "Par vidéo", "not read yet": "pas encore lu",
    "The last reading was incomplete:": "La dernière lecture est incomplète :",
    "The reading failed:": "La lecture a échoué :",
    "dry_run is on in settings.json: YouTube is not read": "dry_run est activé dans settings.json : YouTube n'est pas lu",
    "Fewer than 100 views in all: too few to conclude anything about a subject or a channel.":
        "Moins de 100 vues en tout : trop peu pour conclure sur un sujet ou une chaîne.",
    "A dash means nobody watched the video, or YouTube gives no figure yet. The figures YouTube gives may be a day or two late.":
        "Un tiret : personne n'a regardé la vidéo, ou YouTube ne donne pas encore de chiffre. Les chiffres de YouTube peuvent avoir un ou deux jours de retard.",
    "public": "publique", "unlisted": "non répertoriée", "private": "privée", "gone": "introuvable",
    "No video published on YouTube yet.": "Aucune vidéo publiée sur YouTube pour l'instant.",
    "of them public": "publiques", "Removed from YouTube, not counted:": "Supprimées de YouTube, non comptées :",
    "Published videos": "Vidéos publiées", "Published": "Publiée le", "Platform": "Plateforme", "Link": "Lien",
    "Nothing published yet (uploads are private).": "Rien de publié pour l'instant (les envois sont privés).",
    "QA rejections": "Rejets du QA", "Scores (acc./simp./clarity)": "Notes (exact./simpl./clarté)",
    "Sent back to": "Renvoyé à", "Reason": "Raison", "No rejection.": "Aucun rejet.", "Topics": "Sujets",
    "Video": "Vidéo", "Quality": "Qualité", "Runs": "Passages", "Last run of each agent, channel by channel.":
        "Le dernier passage de chaque agent, chaîne par chaîne.",
    "What each agent did, channel by channel.": "Ce que chaque agent a fait, chaîne par chaîne.",
    "No run yet. Start one with": "Aucun passage pour l'instant. Lancez-en un avec", "warnings": "avertissements",
    "agents in all": "agents en tout", "finished cleanly": "terminés proprement", "to look at": "à regarder",
    "healthy": "sain", "warning": "avertissement", "critical": "échec", "revision": "révision", "not run": "pas lancé",
    "skipped": "sauté", "this interface starts runs, closes incidents and decides approvals; it publishes nothing without your approval.": "cette interface lance des runs, ferme des incidents et décide des validations ; elle ne publie rien sans votre accord.",
    "Runs in progress": "Runs en cours", "Nothing running.": "Rien en cours.", "Pending approvals": "Validations en attente",
    "Propose skill activations": "Proposer les activations", "Action": "Action", "Target": "Cible", "Parameters": "Paramètres",
    "A publication is first asked here, then approved on the standup, public or private: only then is the video uploaded.":
        "Une publication se demande ici, puis se valide sur le point du jour, en public ou en privé : la vidéo ne part qu'à ce moment-là.",
    "It is right": "C'est bon", "say it like...": "à dire comme...", "Say it like this": "Dis-le comme ça",
    "How to write it for the voice": "Comment l'écrire pour la voix", "Said again and corrected:": "Redits et corrigés :",
    "Words to listen to before publishing:": "Mots à écouter avant de publier :",
    "Text published with the video": "Texte publié avec la vidéo", "Links and accounts in this text, to check:": "Liens et comptes dans ce texte, à vérifier :",
    "Noted: this word is said right.": "Noté : ce mot est bien dit.",
    "Noted: the next voice-over says it this way.": "Noté : la prochaine voix le dira ainsi.",
    "Write it with letters only, as it sounds.": "Écris-le seulement avec des lettres, comme il se prononce.",
    "Kept videos and series": "Vidéos gardées et séries", "Part": "Partie", "Watch": "Regarder", "vertical": "verticale",
    "Each finished part is kept here until you publish it: the next video no longer erases it. With a date, YouTube makes the video public by itself, even when this computer is off.":
        "Chaque partie terminée reste ici jusqu'à ce que tu la publies : la vidéo suivante ne l'efface plus. Avec une date, YouTube rend la vidéo publique tout seul, même si ce PC est éteint.",
    "No video kept yet: the parts of a series arrive here once finished.": "Aucune vidéo gardée pour l'instant : les parties d'une série arrivent ici une fois finies.",
    "Schedule the whole series": "Programmer toute la série", "First part on": "Première partie le", "then one every (days)": "puis une tous les (jours)",
    "parts without a date yet": "partie(s) sans date", "Schedule": "Programmer", "Other videos": "Autres vidéos",
    "kept": "gardée", "waiting": "à valider", "scheduled": "programmée", "sending": "envoi en cours", "failed": "échec",
    "replaced by a newer take": "remplacée par une version plus récente", "words to listen to:": "mots à écouter :",
    "TikTok takes no date from here: send it on the day.": "TikTok n'accepte pas de date depuis ici : à envoyer le jour même.",
    "On its way: reload the page in a minute to see the result.": "C'est parti : recharge la page dans une minute pour voir le résultat.",
    "The date is too near or already past: at least 15 minutes from now.": "La date est trop proche ou déjà passée : au moins 15 minutes à partir de maintenant.",
    "The date is more than a year away.": "La date est à plus d'un an.", "Choose a date and an hour.": "Choisis une date et une heure.",
    "No part of this series is waiting for a date.": "Aucune partie de cette série n'attend de date.",
    "another cut for Shorts": "version raccourcie pour Shorts", "Short": "Short",
    "A Short goes up besides the usual video, which stays online.": "Un Short s'ajoute à la vidéo normale, qui reste en ligne.",
    "Publish as public": "Publier en public", "Send as private": "Envoyer en privé",
    "The video is online, visibility:": "La vidéo est en ligne, visibilité :", "See it": "La voir",
    "The publication was not completed:": "La publication n'est pas complète :",
    "Public: anyone sees it at once, and your subscribers may be notified. Private: only you, to check it first.":
        "Public : tout le monde la voit aussitôt, et tes abonnés peuvent être prévenus. Privé : toi seulement, pour la vérifier d'abord.",
    "Decision": "Décision", "Approve": "Approuver", "Reject": "Refuser", "No pending approval.": "Aucune validation en attente.",
    "Skills": "Skills", "Skill": "Skill", "proposed": "proposée", "validated": "validée", "active": "active", "retired": "retirée",
    "Quality checks": "Contrôles qualité", "Check": "Contrôle", "Outcome": "Résultat", "Count": "Nombre", "pass": "réussi",
    "kept_despite": "gardé malgré", "No check recorded yet.": "Aucun contrôle enregistré pour l'instant.",
    "Backups and disk": "Sauvegardes et disque", "No backup yet.": "Aucune sauvegarde pour l'instant.", "instance": "instance",
    "backups": "sauvegardes", "free": "libre", "Approvals": "Validations", "waiting for you": "en attente de vous",
    "running": "en cours", "Start a run": "Lancer un run", "Topic (optional)": "Sujet (facultatif)",
    "Skip publication and analytics": "Sans publication ni analytique",
    "Visual quality": "Qualité visuelle", "layout conflicts": "chevauchements", "still scenes": "scènes figées",
    "Story": "Histoire", "story": "histoire", "Research": "Recherche", "live on the web": "en direct sur le web",
    "from the AI memory only": "depuis la mémoire de l'IA seulement", "pages read at": "pages lues à",
    "sources opened and answering": "sources ouvertes et accessibles",
    "This research was not checked against the web: its facts and sources come from the language model.":
        "Cette recherche n'a pas été vérifiée sur le web : ses faits et ses sources viennent du modèle de langage.",
    "the history leading to the subject first, then its explanation (a longer video, 3 to 5 min)":
        "d'abord la chronologie jusqu'au sujet, puis son explication (vidéo plus longue, 3 à 5 min)", "Start": "Lancer", "Log": "Journal",
    "Runs started from the site": "Runs lancés depuis le site", "The run started: it takes 10 to 15 minutes.":
        "Le run est lancé : il prend 10 à 15 minutes.", "No run can start now:": "Impossible de lancer un run maintenant :",
    "empty: the channel chooses (its programme for German)": "vide : la chaîne choisit (son programme pour l'allemand)",
    "about $0.06 with the free voice, $0.60 with ElevenLabs": "environ 0,06 $ avec la voix gratuite, 0,60 $ avec ElevenLabs",
    "succeeded": "terminé", "failed": "échoué", "a run is in progress": "un run est en cours",
    "a run started from the site is in progress": "un run lancé depuis le site est en cours",
    "Cost of the last run": "Coût du dernier run", "AI": "IA", "voice": "voix", "Costs by day": "Coûts par jour", "writing": "écriture", "Neon credits": "crédits Neon", "films": "films",
    "Neon credits left, from the runs recorded here:": "Crédits Neon restants, d'après les runs enregistrés ici :",
    "The exact balance is on the Billing page of Neon.": "Le solde exact est sur la page Billing de Neon.",
    "Day": "Jour", "Runs": "Passages", "Calls": "Appels", "Tokens": "Jetons", "Total": "Total",
    "Agent health": "Santé des agents", "Incidents": "Incidents", "Resolved": "Résolu", "Ignore": "Ignorer",
    "No open incident.": "Aucun incident ouvert.", "Recent errors": "Erreurs récentes", "No error.": "Aucune erreur.",
    "unknown": "inconnu", "degraded": "dégradé", "disabled": "désactivé", "Agents": "Agents", "Cost today": "Coût du jour",
    "open": "ouverts", "since the start": "depuis le début", "No cost recorded yet.": "Aucun coût enregistré pour l'instant.",
    "Closing an incident does not change the agent's health: it heals at its next good run.":
        "Fermer un incident ne change pas la santé de l'agent : il guérit à son prochain run réussi.",
    "Channels at the last run": "Les chaînes au dernier passage",
    "Cancel the run": "Annuler le run", "cancelled": "annulé", "Stopping the run…": "Arrêt du run en cours…",
    "The run could not be stopped:": "Le run n'a pas pu être arrêté :", "about": "environ", "left": "restant",
    "elapsed": "écoulé", "longer than usual": "plus long que d'habitude", "revision": "révision",
    "no history yet for an estimate": "pas encore d'historique pour estimer", "In progress": "En cours",
    "research": "recherche", "simplification": "simplification", "script": "script", "storyboard": "storyboard",
    "quality check": "contrôle qualité", "rendering": "rendu", "metadata": "métadonnées", "publication": "publication",
    "Step": "Étape", "Elapsed": "Écoulé", "Left": "Restant", "Ends around": "Fin vers", "Spent so far": "Dépensé",
    "Prepare": "Préparer", "stops before the voice: you see the plan and the pictures first": "s'arrête avant la voix : tu vois d'abord le plan et les images",
    "Start directly": "Lancer directement", "about": "environ", "Waits for your yes": "Attend ton accord", "Not covered by these parts": "Pas traité par ces parties", "Add this part": "Ajouter cette partie", "its drawing has to be made first": "son dessin est à créer d'abord", "Left empty, this comes next:": "Case vide, voici la suite :", "part": "partie", "No voice paid yet.": "Aucune voix payée pour l'instant.",
    "Approve and make the video": "Valider et lancer", "Send my remarks": "Envoyer mes remarques", "The parts of this subject": "Les parties de ce sujet", "this video": "cette vidéo",
    "Still said wrong by the check": "Ce que le contrôle trouve encore à redire", "Your remark on this scene (optional)": "Ta remarque sur cette scène (facultatif)",
    "Your remark on the whole video (optional)": "Ta remarque sur toute la vidéo (facultatif)", "scene": "scène", "characters of voice": "caractères de voix", "spent so far": "dépensé jusqu'ici",
    "Remarks change the scenes, not the parts: to cut the subject another way, prepare it again with a more precise topic.": "Les remarques changent les scènes, pas le découpage : pour découper autrement, prépare de nouveau avec un sujet plus précis.",
    "Nothing prepared is waiting: prepare the video again.": "Rien de préparé n'attend : prépare de nouveau la vidéo.", "prepared, waits for your yes": "préparée, attend ton accord", "The last try did not get to its end, the version before is back:": "Le dernier essai n'est pas allé au bout, la version d'avant est revenue :",
    "Approved, but the video could not be finished:": "Validée, mais la vidéo n'a pas pu être terminée :", "Write a remark first.": "Écris d'abord une remarque.",
    "prepared": "préparation", "approved": "validée", "remarks": "remarques", "of models": "d'IA",
    "starting": "démarrage", "on channel": "sur la chaîne", "no run in progress": "aucun run en cours",
    "the run's process is gone": "le processus du run n'existe plus",
    "the run does not lead its process group": "le run a été lancé depuis un terminal : Ctrl-C l'arrête",
}


def translate(text):
    return FRENCH.get(text, text) if g.get("lang") == "fr" else text


app.jinja_env.filters["status"] = lambda status: translate(page.STATUS_LABELS.get(status, status or "—"))


CSRF_COOKIE = "csrf"
LOCAL_HOSTS = {"localhost", "127.0.0.1", "[::1]"}
HOSTNAME = re.compile(r"[a-z0-9]([a-z0-9-]*[a-z0-9])?(\.[a-z0-9]([a-z0-9-]*[a-z0-9])?)+")


def trusted_hosts():
    """HOST_GUARD (2026-11-25, Secure Agents found HOST_NOT_CHECKED on port 5000): the site answers only to
    localhost, 127.0.0.1 and the exact names of TRUSTED_EXTRA_HOSTS (your Tailscale address, from the environment
    or the project's .env, never committed). Any other Host header is refused, so a web page opened on this PC
    cannot drive the site by DNS rebinding."""
    raw = os.environ.get("TRUSTED_EXTRA_HOSTS")
    env = os.path.join(BASE_DIR, ".env")
    if raw is None and os.path.isfile(env):
        with open(env, encoding="utf-8") as f:
            for line in f:
                if line.strip().startswith("TRUSTED_EXTRA_HOSTS="):
                    raw = line.split("=", 1)[1].strip().strip('"').strip("'")
    extra = {h.strip().lower().rstrip(".") for h in (raw or "").split(",") if h.strip()}
    return LOCAL_HOSTS | {h for h in extra if HOSTNAME.fullmatch(h)}


TRUSTED_HOSTS = trusted_hosts()


def host_name(host):
    """'name:port' -> 'name'; '[::1]:5000' -> '[::1]'."""
    host = (host or "").lower()
    if host.startswith("["):
        return host.split("]", 1)[0] + "]"
    return host.rsplit(":", 1)[0] if host.count(":") == 1 else host


@app.before_request
def prepare():
    if host_name(request.host) not in TRUSTED_HOSTS:
        abort(400)
    g.lang = request.cookies.get("lang") if request.cookies.get("lang") in ("en", "fr") else "en"
    g.csp_nonce = secrets.token_urlsafe(16)
    token = request.cookies.get(CSRF_COOKIE, "")
    g.csrf_new = len(token) < 32
    g.csrf = secrets.token_urlsafe(32) if g.csrf_new else token


def check_csrf():
    """A form that changes something carries the browser's token (double submit): else 400."""
    sent, kept = request.form.get("csrf", ""), request.cookies.get(CSRF_COOKIE, "")
    if not kept or not secrets.compare_digest(sent, kept):
        abort(400)


def channel_logo(channel_id):
    """The channel's logo file (settings.json "watermark_by_channel", a PNG of the project), or None."""
    if channel_id not in {r["channel_id"] for r in page.routes()}:
        return None
    try:
        with open(os.path.join(BASE_DIR, "app", "schemas", "settings.json"), encoding="utf-8") as f:
            path = (json.load(f).get("watermark_by_channel") or {}).get(channel_id)
    except (OSError, ValueError):
        return None
    full = os.path.realpath(os.path.join(BASE_DIR, str(path or "")))
    inside = full.startswith(os.path.join(os.path.realpath(BASE_DIR), "app", "assets") + os.sep)
    return full if path and inside and full.endswith(".png") and os.path.isfile(full) else None


# ERROR_PAGE (2026-12-06, UI audit): an unknown address showed the server's bare "Not Found" page (English,
# unstyled, no way back). 404 / 405 / 500 now answer with the app's own page; the status code is kept.
def error_page(exc):
    code = getattr(exc, "code", None) or 500
    if request.path.startswith("/static/"):
        return exc
    allowed = getattr(exc, "valid_methods", None) if code == 405 else None
    headers = {"Allow": ", ".join(sorted(allowed))} if allowed else {}
    return render_template("breeze_error.html", code=code, path=request.path), code, headers


for _code in (404, 405, 500):
    app.register_error_handler(_code, error_page)

@app.context_processor
def inject():
    theme = request.cookies.get("theme")
    return {"lang": g.lang, "theme": theme if theme in ("light", "dark") else "auto",
                "look": request.cookies.get("look") if request.cookies.get("look") in ("studio", "console") else "console", "_": translate,
            "csp_nonce": g.csp_nonce, "csrf": g.csrf, "has_logo": lambda channel_id: channel_logo(channel_id) is not None}


@app.after_request
def security(response):
    """The kit's policy: nothing inline without the request's nonce; videos and fonts from here only."""
    nonce = g.get("csp_nonce", "")
    response.headers["Content-Security-Policy"] = (f"default-src 'self'; img-src 'self' data:; media-src 'self'; "
                                                   f"style-src 'self' 'nonce-{nonce}'; script-src 'self' 'nonce-{nonce}'; "
                                                   "frame-ancestors 'none'; object-src 'none'; base-uri 'none'")
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"                 # HEADER_FRAME: no clickjacking from another site
    response.headers["Referrer-Policy"] = "same-origin"
    if g.get("csrf_new"):
        response.set_cookie(CSRF_COOKIE, g.csrf, httponly=True, samesite="Strict", max_age=86400)
    return response


def back(default):
    """Back to the page asked for (a path of this site only), else `default`."""
    target = request.args.get("next") or default
    return redirect(target if target.startswith("/") and not target.startswith("//") else default)


@app.route("/lang/<code>")
def set_language(code):
    response = back(url_for("dashboard"))
    if code in ("en", "fr"):
        response.set_cookie("lang", code, max_age=365 * 86400, samesite="Lax")
    return response


@app.route("/theme/<code>")
def set_theme(code):
    response = back(url_for("dashboard"))
    if code in ("studio", "console"):          # CONSOLE_LOOK (Studio Kit 1.2): the look rides on the theme route
        response.set_cookie("look", code, max_age=365 * 86400, samesite="Lax")
    elif code in ("light", "dark"):
        response.set_cookie("theme", code, max_age=365 * 86400, samesite="Lax")
    else:
        response.delete_cookie("theme")
    return response


@app.route("/")
def dashboard():
    cards = page.dashboard()
    return render_template("breeze.html", channels=cards, headline=page.home_headline(cards), active="dashboard")


@app.route("/channel/<path:channel_id>")
def channel(channel_id):
    data = page.channel_page(unquote(channel_id))
    if data is None:
        abort(404)
    runs = [r for r in web_runs() if r["channel"] == data["route"]["channel_id"]][:5]
    from app import tiktok
    settings = page.load_json(os.path.join(page.SCHEMAS_DIR, "settings.json")) or {}
    accounts = {a["channel_id"]: a for a in tiktok.accounts(settings)}
    live = run_live(data["route"]["channel_id"])
    waiting = prepared.view(data["route"]["channel_id"], os.path.join(app.config.get("INSTANCE_DIR") or page.INSTANCE_DIR, data["route"]["channel_id"]))
    history = page.load_json(os.path.join(app.config.get("INSTANCE_DIR") or page.INSTANCE_DIR, "costs_history.json"))
    return render_template("breeze_page.html", active="channel", web_runs=runs, busy=busy_reason(), waiting=waiting, to_come=parts_to_come(data["route"], settings), prepare_cost=prepared.usual_cost(history),
                           live=live, live_text=live and live_text(live),
                           run_why=translate(request.args.get("why")) if request.args.get("why") in CANCEL_REASONS else None,
                           run_message=request.args.get("run"), publish_message=request.args.get("publish"),
                           word_message={"text": translate(WORD_MESSAGES[request.args["word"]]), "error": request.args["word"] == "refused"}
                           if request.args.get("word") in WORD_MESSAGES else None,
                           tiktok_account=accounts.get(data["route"]["channel_id"]), kept=kept_videos(data["route"]["channel_id"]), offered=offered(data["route"]),
                           parts_message=translate(PARTS_MESSAGES[request.args["parts"]]) if request.args.get("parts") in PARTS_MESSAGES else None, **data)


PARTS_MESSAGES = {"sending": "On its way: reload the page in a minute to see the result.",
                  "past": "The date is too near or already past: at least 15 minutes from now.",
                  "far": "The date is more than a year away.", "date": "Choose a date and an hour.",
                  "nothing": "No part of this series is waiting for a date."}


def kept_videos(channel_id):
    """The kept videos for the page: [{"subject", "items", "next", "ready"}], a series a group, the others in the last one."""
    groups = {}
    for item in library.items(channel_id, supervision()):
        for platform in library.PLATFORMS:
            if item[platform].get("at"):
                item[platform]["when"] = datetime.fromisoformat(item[platform]["at"]).astimezone().strftime("%d/%m/%Y %H:%M")
        groups.setdefault(item["subject"] if item["part"] else None, []).append(item)
    return [{"subject": subject, "items": found, "next": library.next_date(found if subject else []),
             "ready": len(library.ready(found)) if subject else 0} for subject, found in groups.items()]


def offered(route):
    """Where a kept video of this channel may go: its platforms, and YouTube Shorts beside YouTube."""
    mine = route.get("publish_platforms") or []
    return [p for p in library.PLATFORMS if p in mine or (p == "shorts" and "youtube" in mine)]


@app.route("/channel/<path:channel_id>/parts", methods=["POST"])
def parts_publish(channel_id):
    """PARTS (2026-12-22): a kept video sent private, public or at a date; or a whole series, a part every N days. The user's
    click is the approval, one a video, decided by the socle as on the standup. The uploads run behind the page. CSRF-checked."""
    check_csrf()
    channel_id = unquote(channel_id)
    route = page.find_route(page.routes(), channel_id)
    if route is None:
        abort(404)
    back = lambda why: redirect(url_for("channel", channel_id=channel_id, parts=why) + "#parts")
    how, platform = request.form.get("how"), request.form.get("platform", "youtube")
    if how not in ("private", "public", "date", "series") or platform not in offered(route) \
            or (platform == "tiktok" and how == "date") or (platform != "youtube" and how == "series"):
        abort(400)
    at = None
    if how in ("date", "series"):
        at = library.local_date(request.form.get("at"))
        why = library.date_problem(at) if at else "date"
        if why:
            return back(why)
    store = supervision()
    kept = library.items(channel_id, store)
    if how == "series":
        every = request.form.get("every", 2, type=int)
        if not 1 <= (every or 0) <= 30:
            abort(400)
        chosen = library.ready([i for i in kept if i["part"] and i["subject"] == request.form.get("subject")])
        jobs = [(i["key"], date) for i, date in zip(chosen, library.dates(at, len(chosen), every))]
        if jobs and library.date_problem(jobs[-1][1]):
            return back("far")
    else:
        jobs = [(i["key"], at) for i in kept if i["key"] == request.form.get("key") and i[platform]["state"] in ("kept", "waiting", "failed")]
    if not jobs:
        return back("nothing")
    handler = dict(app.config.get("HANDLERS", APPROVAL_HANDLERS))["publish_video"]

    def send():
        for key, date in jobs:                # one after the other: part 1 first; one that fails does not stop the next
            try:
                library.publish(channel_id, key, platform, how, store, handler, date)
            except Exception as exc:          # noqa: BLE001 - back to pending, or already decided: said in the log
                print(f"--- parts: {channel_id} {key}: {type(exc).__name__}: {str(exc)[:200]}", file=sys.stderr, flush=True)
    if app.config.get("PARTS_NOW"):           # the tests
        send()
    else:
        threading.Thread(target=send, daemon=True).start()
        time.sleep(0.3)                       # the first one is claimed when the page comes back
    return back("sending")


@app.route("/publish/<path:channel_id>/<platform>", methods=["POST"])
def publish_request(channel_id, platform):
    """PUBLISH_BUTTON (2026-11-26, the user did not find how to publish on TikTok): asks agent008 for this channel's
    publication on one platform. Nothing is uploaded here: agent008 asks for the user's approval (standup), or says
    why it cannot (no cookies, disabled platform, no video...). CSRF-checked; only the route's own platforms."""
    check_csrf()
    from app.agent import agent008_platformpublisher as a008
    channel_id = unquote(channel_id)
    route = page.find_route(page.routes(), channel_id)
    if route is None or platform not in (route.get("publish_platforms") or []) or platform not in a008.VIDEO_FILE:
        abort(404)
    folder = os.path.join(page.INSTANCE_DIR, channel_id)
    video_file = os.path.join(folder, a008.VIDEO_FILE[platform])
    metadata = page.load_json(os.path.join(folder, "metadata.json"))
    if not metadata:
        message = "no metadata.json: run the chain first"
    else:
        settings = page.load_json(os.path.join(page.SCHEMAS_DIR, "settings.json")) or {}
        status, error = a008.publish_one(channel_id, platform, settings, video_file, metadata, {})
        message = error or "done"
    return redirect(url_for("channel", channel_id=channel_id, publish=f"{platform}: {message}") + "#publish")


# ---- runs started from the site
RUNS_DIR = os.path.join(BASE_DIR, "app", "instance", "web_runs")
ORCHESTRATOR = os.path.join(BASE_DIR, "app", "agent", "agent000_breeze.py")
TOPIC_MAX = 200
RUN_NAME = re.compile(r"^\d{8}T\d{6}_[a-z0-9_-]{1,40}$")
RUNNING = {}            # name -> Popen, for the runs this process started (their exit code)


def start_process(argv, log_path):
    """The orchestrator in the background, its output in log_path; returns the Popen. No shell: argv as is."""
    log = open(log_path, "w", encoding="utf-8")
    return subprocess.Popen(argv, cwd=BASE_DIR, stdout=log, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                            start_new_session=True)


def pid_alive(pid):
    from app.supervision import pid_alive as alive      # never os.kill(pid, 0): it kills on Windows
    return alive(pid)


def log_says_critical(run):
    """The orchestrator's last line of the channel, « breeze_(physics)  critical  001:healthy … », in the run's log."""
    try:
        with open(os.path.join(app.config.get("RUNS_DIR") or RUNS_DIR, f"{run.get('name')}.log"), encoding="utf-8", errors="replace") as f:
            return any(re.match(rf"\s*{re.escape(str(run.get('channel')))}\s+critical\s+001:", line) for line in f.readlines()[-12:])
    except OSError:
        return False


def web_runs():
    """The runs started from the site, newest first: {name, channel, topic, skip, started_at, state, code}."""
    runs_dir = app.config.get("RUNS_DIR") or RUNS_DIR
    out = []
    for meta in sorted(glob.glob(os.path.join(runs_dir, "*.json")), reverse=True)[:50]:
        try:
            with open(meta, encoding="utf-8") as f:
                run = json.load(f)
        except (OSError, ValueError):
            continue
        proc = RUNNING.get(run.get("name"))
        code = proc.poll() if proc else None
        alive = code is None if proc else pid_alive(run.get("pid"))
        ended_badly = code is None and not alive and log_says_critical(run)        # started before the site was restarted: its exit code is lost
        state = "running" if alive else ("succeeded" if code in (0, None) and not ended_badly else "failed")
        if run.get("cancelled_at") and not alive:     # stopped by its Cancel button (exit 130, or not ours: None)
            state = "cancelled"
        run.update(state=state, code=code)
        out.append(run)
    return out


def busy_reason():
    """Why no run can start now, or None: a real run going (the socle's busy_runs on breeze.db), or one this site
    started still alive."""
    from app.supervision import busy_runs
    going = busy_runs(app.config.get("SUPERVISION_DB") or run_supervision.DB_PATH)
    if going:
        return f"{translate('a run is in progress')} ({going[0]})"
    alive = [r for r in web_runs() if r["state"] == "running"]
    if alive:
        return f"{translate('a run started from the site is in progress')} ({alive[0]['channel']})"
    live = next((c for c in (r["channel_id"] for r in page.routes()) if run_live(c)), None)   # its progress file
    return f"{translate('a run is in progress')} ({live})" if live else None


CANCEL_REASONS = {"no run in progress", "the run's process is gone", "the run does not lead its process group"}
AGENT_STEPS = {"agent001": "research", "agent002": "simplification", "agent003": "script", "agent004": "storyboard",
               "agent005": "quality check", "agent010": "rendering", "agent007": "metadata", "agent008": "publication"}


def run_live(channel_id):
    """The channel's run in progress (app/run_progress.py): the agent at work, the time elapsed and left; None
    when none runs."""
    progress = run_progress.read_progress(app.config.get("INSTANCE_DIR") or page.INSTANCE_DIR, channel_id, alive=pid_alive)
    if not progress or progress.get("state") != "running":
        return None
    db = os.path.join(app.config.get("INSTANCE_DIR") or page.INSTANCE_DIR, "breeze.db")
    guess = run_progress.estimate(progress, run_progress.usual_times(db, channel_id))
    current = progress.get("current")
    elapsed = round(time.time() - float(progress.get("started_at") or time.time()))
    return {"channel": channel_id, "step": translate(AGENT_STEPS.get(current, "starting")), "agent": current,
            "elapsed": elapsed, "left": guess and guess["left"], "over": bool(guess and guess["over"]),
            "revision": progress.get("revision", 0), "estimated": guess is not None, **live_block(channel_id, progress, guess, db, elapsed)}


def duration_text(seconds):
    return f"{round(seconds)} s" if seconds < 60 else f"{round(seconds / 60)} min"


def live_block(channel_id, progress, guess, db, elapsed):
    """What the block of a run shows (partials/run_block.html): its share done, its steps, its times, its cost."""
    usual = run_progress.usual_times(db, channel_id)
    steps = [{"name": translate(AGENT_STEPS[s["agent"]]), "state": s["state"], "spent": duration_text(s["spent"]) if s["spent"] and s["state"] != "next" else None,
              "usual": duration_text(s["usual"]) if s["usual"] else None} for s in run_progress.steps(progress, usual)]
    left = guess["left"] if guess else None
    if left is None:
        left_text = translate("no history yet for an estimate")
    else:
        left_text = translate("longer than usual") if guess["over"] and not left else f"{translate('about')} {duration_text(left)}"
    costs_file = os.path.join(app.config.get("INSTANCE_DIR") or page.INSTANCE_DIR, channel_id, "costs.json")
    cost = None
    if os.path.isfile(costs_file) and os.path.getmtime(costs_file) >= float(progress.get("started_at") or 0):       # else the run before's
        total = ((page.load_json(costs_file) or {}).get("total") or {}).get("cost")
        cost = f"{total:.2f} $".replace(".", ",") if isinstance(total, (int, float)) else None
    return {"steps": steps, "position": next((i for i, s in enumerate(steps, 1) if s["state"] == "now"), min(len(steps), 1 + sum(s["state"] == "done" for s in steps))),
            "percent": run_progress.percent(progress, usual), "elapsed_text": duration_text(elapsed), "left_text": left_text, "cost": cost,
            "ends": time.strftime("%H:%M", time.localtime(time.time() + left)) if left else None,
            "topic": next((r.get("topic") for r in web_runs() if r.get("pid") == progress.get("pid") and r["state"] == "running"), None)}


def live_text(live):
    """« storyboard · révision 1 · 6 min écoulé · environ 4 min restant »: what the page shows, and refreshes."""
    minutes = lambda s: f"{max(1, round(s / 60))} min"          # noqa: E731
    parts = [live["step"]] + ([f"{translate('revision')} {live['revision']}"] if live["revision"] else [])
    parts.append(f"{minutes(live['elapsed'])} {translate('elapsed')}")
    if not live["estimated"]:
        parts.append(translate("no history yet for an estimate"))
    elif live["over"] and not live["left"]:
        parts.append(translate("longer than usual"))
    else:
        parts.append(f"{translate('about')} {minutes(live['left'])} {translate('left')}"
                     + (f" ({translate('longer than usual')})" if live["over"] else ""))
    return " · ".join(parts)


@app.route("/runs/progress/<path:channel_id>")
def run_progress_view(channel_id):
    """The run in progress as JSON for the page's script ({running: false} when none)."""
    if channel_id not in {r["channel_id"] for r in page.routes()}:
        abort(404)
    live = run_live(channel_id)
    body = {"running": bool(live), **({"text": live_text(live), "html": render_template("partials/run_block.html", live=live)} if live else {})}
    return app.response_class(json.dumps(body, ensure_ascii=False), mimetype="application/json",
                              headers={"Cache-Control": "no-store"})


@app.route("/runs/cancel", methods=["POST"])
def run_cancel():
    """Cancel: SIGTERM to the channel's run in progress (its process group), whoever started it (the site, the
    timer, a terminal leads its group only when not interactive). A site run gets « cancelled » in its record."""
    check_csrf()
    channel_id = request.form.get("channel", "")
    if channel_id not in {r["channel_id"] for r in page.routes()}:
        abort(404)
    instance = app.config.get("INSTANCE_DIR") or page.INSTANCE_DIR
    progress = run_progress.read_progress(instance, channel_id, alive=pid_alive)
    done, reason = (app.config.get("CANCELLER") or partial(run_progress.cancel, folder=instance, connect=db_connect))(progress)
    target = url_for("channel", channel_id=channel_id)
    if not done:
        return redirect(target + "?" + urlencode({"run": "not-cancelled", "why": reason}) + "#run")
    runs_dir = app.config.get("RUNS_DIR") or RUNS_DIR
    for run in web_runs():
        if run.get("pid") == progress.get("pid") and run["state"] == "running":
            meta = os.path.join(runs_dir, run["name"] + ".json")
            with open(meta, encoding="utf-8") as f:
                kept = json.load(f)
            kept["cancelled_at"] = time.strftime("%Y-%m-%d %H:%M:%S")
            with open(meta, "w", encoding="utf-8") as f:
                json.dump(kept, f, ensure_ascii=False)
    return redirect(target + "?run=cancelling#run")


@app.route("/runs/start", methods=["POST"])
def run_start():
    check_csrf()
    channel_id = request.form.get("channel", "")
    if channel_id not in {r["channel_id"] for r in page.routes()}:
        abort(404)
    topic = " ".join(request.form.get("topic", "").split())[:TOPIC_MAX]
    target = url_for("channel", channel_id=channel_id)
    if busy_reason():
        return redirect(target + "?run=busy#run")
    stage, folder = request.form.get("stage", ""), os.path.join(app.config.get("INSTANCE_DIR") or page.INSTANCE_DIR, channel_id)
    if stage not in ("", "prepare", "approved", "remarks"):
        abort(400)
    if stage in ("approved", "remarks") and not prepared.read(channel_id, folder):
        return redirect(target + "?run=nothing-prepared#run")
    remarks = {k[7:]: v for k, v in request.form.items() if k.startswith("remark_") and v.strip()} if stage == "remarks" else {}
    if stage == "remarks":
        try:
            remarks = prepared.remarks_of(json.dumps(remarks))
        except ValueError:
            return redirect(target + "?run=no-remark#prepared")
    argv = [sys.executable, ORCHESTRATOR, "--channel", channel_id]
    if stage in ("prepare", "approved"):
        argv.append("--" + stage)
    settings, route = page.load_json(os.path.join(page.SCHEMAS_DIR, "settings.json")) or {}, page.find_route(page.routes(), channel_id)
    coming = "" if topic or request.form.get("story") == "1" else next((p["question"] for p in parts_to_come(route, settings)), "")       # read before it starts: what an empty subject means
    if remarks:
        argv.append("--remarks=" + json.dumps(remarks, ensure_ascii=False))
    if stage in ("approved", "remarks"):
        topic = (prepared.view(channel_id, folder) or {}).get("title", "")       # for the list of runs only: it is written already
    if topic and stage not in ("approved", "remarks"):
        argv.append(f"--topic={topic}")                  # "=": a topic starting with "-" stays a topic
    skip = request.form.get("skip") == "1"
    if skip:
        argv.append("--skip-agents=agent008,agent009")
    story = request.form.get("story") == "1"            # "Histoire": the chronology up to the subject, then it
    if story:
        argv.append("--story")
    runs_dir = app.config.get("RUNS_DIR") or RUNS_DIR
    os.makedirs(runs_dir, exist_ok=True)
    name = time.strftime("%Y%m%dT%H%M%S") + "_" + re.sub(r"[^a-z0-9]+", "-", channel_id.lower()).strip("-")[:40]
    proc = (app.config.get("LAUNCHER") or start_process)(argv, os.path.join(runs_dir, name + ".log"))
    RUNNING[name] = proc
    with open(os.path.join(runs_dir, name + ".json"), "w", encoding="utf-8") as f:
        json.dump({"name": name, "channel": channel_id, "topic": topic or coming, "skip": skip, "story": story, "stage": stage, "pid": getattr(proc, "pid", None),
                   "started_at": time.strftime("%Y-%m-%d %H:%M:%S")}, f, ensure_ascii=False)
    return redirect(target + "?run=started#run")


@app.route("/runs/<name>/log")
def run_log(name):
    """A run's output, its last 400 lines, as plain text (never HTML), the secrets of .env removed."""
    runs_dir = app.config.get("RUNS_DIR") or RUNS_DIR
    path = os.path.join(runs_dir, name + ".log")
    if not RUN_NAME.match(name) or not os.path.isfile(path):
        abort(404)
    with open(path, encoding="utf-8", errors="replace") as f:
        text = "".join(f.readlines()[-400:])
    for secret in run_supervision.env_secrets():
        text = text.replace(secret, "***")
    return text, 200, {"Content-Type": "text/plain; charset=utf-8", "Cache-Control": "no-store"}


def supervision():
    return run_supervision.store(app.config.get("SUPERVISION_DB") or run_supervision.DB_PATH)


@app.route("/standup")
def standup():
    from app import supervision as socle
    agents = [a for a in page.AGENT_ORDER]
    store = supervision()
    data = store.dashboard(agents)
    backup_dir = app.config.get("BACKUP_DIR") or run_supervision.BACKUP_DIR
    data["backups"] = socle.backups(backup_dir, "breeze")
    data["disk"] = socle.disk_usage({"instance": os.path.dirname(store.db_path), "backups": backup_dir})
    for row in data["agents"]:
        row["name"] = page.AGENT_NAMES.get(row["id"], row["id"])
    for incident in data["incidents"]:
        incident["name"] = page.AGENT_NAMES.get(incident["agent"], incident["agent"])
    from app import tiktok
    settings = page.load_json(os.path.join(page.SCHEMAS_DIR, "settings.json")) or {}
    tiktok_accounts = tiktok.accounts(settings) if "tiktok" in (settings.get("enabled_platforms") or []) else []
    from app import youtube_auth
    youtube_tokens = youtube_auth.last_states()          # the last start's check (never a token, no network here)
    return render_template("breeze_standup.html", active="standup", supervision=data, costs=page.costs(),
                           tiktok_accounts=tiktok_accounts, youtube_tokens=youtube_tokens,
                           doubtful=doubtful_words(), texts=publication_texts(data.get("approvals")), decided=publication_outcome(request.args.get("decided", 0, type=int)), **page.standup())


def publish_handler(target, parameters):
    """The project's handler for "publish_video" (agent008): what an approval applies. Nothing else is applied."""
    from app.agent import agent008_platformpublisher
    return agent008_platformpublisher.publish_approved(target, parameters)


APPROVAL_HANDLERS = {"publish_video": publish_handler}


@app.route("/approvals/<int:approval_id>", methods=["POST"])
def approval_decide(approval_id):
    """Approve (the handler applies it) or reject a pending approval; CSRF-checked. An action with no handler stays
    pending: nothing is applied blindly. PRIVACY_CHOSEN (2026-12-22): a video is approved "approve_public" or
    "approve_private"; a plain "approve" stays private. The outcome is shown on the standup."""
    check_csrf()
    decision = request.form.get("decision")
    if decision not in ("approve", "approve_public", "approve_private", "reject"):
        abort(400)
    handlers = dict(app.config.get("HANDLERS", APPROVAL_HANDLERS))
    publish = handlers.get("publish_video")
    if publish:
        privacy = "public" if decision == "approve_public" else "private"
        handlers["publish_video"] = lambda target, parameters: publish(target, {**parameters, "privacy": privacy})
    try:
        supervision().decide(approval_id, decision != "reject", handlers)
    except KeyError:
        # already decided (a second click while the first one uploads): back to the list, nothing applied twice
        with supervision().connect() as c:
            row = c.execute("SELECT status FROM approvals WHERE approval_id=?", (approval_id,)).fetchone()
        if row is None or row["status"] == "pending":
            abort(404)
    return redirect(url_for("standup", decided=approval_id) + "#approvals")


@app.route("/channel/<path:channel_id>/word", methods=["POST"])
def pronunciation_word(channel_id):
    """The user's word on how a word is said (VOICE_CORRECTED, 2026-12-22, app/voice_mend.py): what was heard is right, or how
    to write it for the voice; every later voice-over follows it."""
    check_csrf()
    if channel_id not in {r["channel_id"] for r in page.routes()}:
        abort(404)
    decision, word = request.form.get("decision"), request.form.get("word")
    if decision == "right":
        why = voice_mend.set_word(word, sounds=request.form.get("sounds"), path=app.config.get("PRONUNCIATIONS"))
    elif decision == "say":
        why = voice_mend.set_word(word, say=request.form.get("say"), path=app.config.get("PRONUNCIATIONS"))
    else:
        abort(400)
    return redirect(url_for("channel", channel_id=channel_id, word="refused" if why else decision) + "#pronunciation")


def publication_texts(approvals):
    """{approval: {title, text, links}}: the words that go out with each video waiting, whole, read in the kept copy whose
    sha256 the approval holds. Its addresses and @accounts are listed apart, for the user to check."""
    from app import library, tiktok
    from app.agent import agent008_platformpublisher
    from app.untrusted import outside_links
    out = {}
    for a in approvals or []:
        if a["action"] != "publish_video":
            continue
        channel_id, platform, key = library.split(a["target"])
        folder = library.folder(channel_id, key) if key else os.path.join(page.INSTANCE_DIR, channel_id)
        metadata = page.load_json(agent008_platformpublisher.outgoing(folder, platform)[1]) if folder else None
        if not metadata:
            continue
        title = str(metadata.get("title") or "")
        text = tiktok.post_text(metadata) if platform == "tiktok" else str(metadata.get("description") or "")
        tags = [] if platform == "tiktok" else [str(t) for t in metadata.get("tags") or []]
        out[a["approval_id"]] = {"title": title, "text": text, "tags": tags, "links": outside_links("\n".join([title, text, *tags]))}
    return out


def doubtful_words():
    """{channel: the words its last video perhaps says wrong}, those the user already settled left out."""
    known = voice_mend.load(app.config.get("PRONUNCIATIONS"))
    settled = set(known.get("names") or {}) | set(known.get("say") or {})
    out = {}
    for route in page.routes():
        manifest = page.load_json(os.path.join(page.INSTANCE_DIR, route["channel_id"], "render_manifest.json")) or {}
        words = [w["word"] for w in (manifest.get("pronunciation") or {}).get("to_listen") or [] if w["word"].lower() not in settled]
        if words:
            out[route["channel_id"]] = sorted(set(words))[:8]
    return out


WORD_MESSAGES = {"right": "Noted: this word is said right.", "say": "Noted: the next voice-over says it this way.",
                 "refused": "Write it with letters only, as it sounds."}


def publication_outcome(approval_id):
    """What an approved publication gave, for the standup: {applied, privacy, asked, url, reason}, or None."""
    with supervision().connect() as c:
        row = c.execute("SELECT action, status, outcome FROM approvals WHERE approval_id=?", (approval_id,)).fetchone()
    if row is None or row["action"] != "publish_video" or row["status"] != "approved" or not row["outcome"]:
        return None
    outcome = json.loads(row["outcome"])
    url = str(outcome.get("url") or "")
    return {"applied": outcome.get("applied"), "privacy": outcome.get("privacy"),
            "url": url if url.startswith("https://") else None, "reason": outcome.get("error") or outcome.get("reason")}


STATS = {"running": False, "error": None}      # the reading asked from the Statistics page
STATS_LOCK = threading.Lock()


def refresh_stats():
    """agent009's reading, in the background: about ten seconds. Its result, or why it failed, is kept for the page."""
    error = None
    try:
        settings = page.load_json(os.path.join(page.SCHEMAS_DIR, "settings.json")) or {}
        if settings.get("dry_run", True):
            error = "dry_run is on in settings.json: YouTube is not read"
        else:
            from app.agent import agent009_analyticsreader
            agent009_analyticsreader.refresh(settings, page.routes())
    except Exception as exc:  # noqa: BLE001 - shown on the page, whatever it is
        error = f"{type(exc).__name__}: {str(exc)[:200]}"
        for secret in run_supervision.env_secrets():
            error = error.replace(secret, "***")
    finally:
        with STATS_LOCK:
            STATS.update(running=False, error=error)


@app.route("/stats")
def stats():
    with STATS_LOCK:
        state = dict(STATS)
    return render_template("breeze_stats.html", active="stats", state=state, **page.stats())


@app.route("/stats/refresh", methods=["POST"])
def stats_refresh():
    check_csrf()
    with STATS_LOCK:
        start = not STATS["running"]              # clicked twice: one reading
        if start:
            STATS.update(running=True, error=None)
    if start:
        threading.Thread(target=app.config.get("STATS_READER") or refresh_stats, daemon=True).start()
    return redirect(url_for("stats"))


@app.route("/skills/propose", methods=["POST"])
def propose_skills():
    """One approval "activate_skill" per skill not active yet."""
    check_csrf()
    supervision().propose_skill_activations()
    return redirect(url_for("standup") + "#approvals")


@app.route("/incidents/<int:incident_id>/close", methods=["POST"])
def incident_close(incident_id):
    """Resolved or ignored, from the standup. The agent's health is not touched: it heals at its next good run."""
    check_csrf()
    try:
        supervision().close_incident(incident_id, request.form.get("status", ""), request.form.get("resolution", ""))
    except (KeyError, ValueError):
        abort(404)
    return redirect(url_for("standup") + "#incidents")


@app.route("/video/<path:channel_id>")
def video(channel_id):
    channel_id, vertical = unquote(channel_id), request.args.get("format") == "vertical"
    if request.args.get("kept"):
        kept = library.folder(channel_id, request.args["kept"]) if page.find_route(page.routes(), channel_id) else None
        path = kept and os.path.join(kept, "short.mp4" if request.args.get("format") == "short" else "video_vertical.mp4" if vertical else "video.mp4")
        path = path if path and os.path.isfile(path) else None
    else:
        path = page.video_path(channel_id, vertical=vertical)
    if path is None:
        abort(404)
    return send_file(path, mimetype="video/mp4", conditional=True)     # range requests: the player can seek


def parts_to_come(route, settings):
    """The parts an empty subject would take, in order; a page is never lost for them."""
    from app import series
    try:
        return series.to_come(route["channel_id"], route.get("domain"), settings)
    except Exception as exc:      # noqa: BLE001 (said in the log, the page goes on without it)
        app.logger.warning("the parts to come of %s: %s", route["channel_id"], exc)
        return []


@app.route("/series/add", methods=["POST"])
def part_add():
    """« Add this part »: what the cutting left out becomes the last part of the series; nothing is started. CSRF-checked."""
    from app import series
    check_csrf()
    channel_id = request.form.get("channel", "")
    if page.find_route(page.routes(), channel_id) is None:
        abort(404)
    target = url_for("channel", channel_id=channel_id)
    if busy_reason():                                          # the run reads and writes these files
        return redirect(target + "?run=busy#run")
    added = series.add_part(channel_id, request.form.get("subject", ""), request.form.get("question", ""))
    if added:
        prepared.remark_marks(channel_id, lambda: series.recount(channel_id), os.path.join(app.config.get("INSTANCE_DIR") or page.INSTANCE_DIR, channel_id))
    return redirect(target + "#prepared")


@app.route("/prepared/<name>/<path:channel_id>")
def prepared_picture(name, channel_id):
    """One picture of the video that waits for the user's yes."""
    channel_id = unquote(channel_id)
    path = os.path.join(app.config.get("INSTANCE_DIR") or page.INSTANCE_DIR, channel_id, "look", name)
    if not prepared.PICTURE.match(name) or not page.find_route(page.routes(), channel_id) or not os.path.isfile(path):
        abort(404)
    return send_file(path, mimetype="image/jpeg", max_age=0)


@app.route("/logo/<path:channel_id>")
def logo(channel_id):
    path = channel_logo(unquote(channel_id))
    if path is None:
        abort(404)
    return send_file(path, mimetype="image/png", max_age=86400)


@app.route("/fonts/<name>")
def font(name):
    if name not in FONT_FILES or not os.path.isfile(os.path.join(FONTS_DIR, name)):
        abort(404)
    return send_from_directory(FONTS_DIR, name, mimetype="font/woff2", max_age=86400)


if __name__ == "__main__":
    # FLASK_DEBUG (2026-11-25): never debug=True, its console runs Python code and port 5000 goes through Tailscale.
    app.run(host="127.0.0.1", port=5000, debug=False)
