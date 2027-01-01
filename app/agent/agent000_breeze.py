"""
INPUT:  app/schemas/settings.json, routes.json, words.json, reports.json
OUTPUT: app/schemas/reports.json (one entry per channel per run), app/instance/breeze.db, app/instance/breeze.json
NOTES:  The orchestrator. Calls agent009 once (global), then for each enabled channel agents 001 -> 005,
        agent010 (the HTML renderer: the render step), 007 and 008: nine agents per channel. Never retries
        anything except the agent005 QA revision loop. (agent006, the Manim renderer, is retired: see
        app/archive/manim/README.md; settings.render_engine_by_channel is no longer read.)
        Never calls an agent outside 001-010. The only writer of reports.json, breeze.db and breeze.json.
        Provenance (app/provenance.py): each channel's run gets its own run id
        ("2026-10-30T16-19-05-electronics"), passed to the agents in the LBREEZE_RUN_ID environment
        variable, and a fresh app/instance/<channel>/manifest.json (run_id, channel, topic, started_at)
        that each agent fills in as it writes its files. Observation only: nothing is moved.
        Render gate (skill visual_gate of agent005, once approved; 2026-12-07, the user after the transistor video: score 45, 8 conflicts, delivered): after
        agent010, what the rendered page still shows wrong (app/render/quality.py render_problems: conflicts
        measured on the real boxes, still scenes) sends the storyboard back to agent004 as blocking issues,
        then agent005 and agent010 again, within the same max_revisions; still wrong after them: agent010 is
        critical "visual gate" and nothing is delivered (no metadata, no publication request).
        QA revisions: after a reject, the agents redone (agent004, or agent003 + agent004) get the
        QA's feedback ({rejection_notes, blocking_issues, revision}) as JSON in the
        LBREEZE_QA_FEEDBACK environment variable, set for that redo only. A reject to agent004 whose
        notes or blocking issues say the renderer cannot show it ("pas représentable", "aucun
        composant", "cannot draw"...: RENDERER_LIMIT) stops the channel at once, agent005
        critical "Renderer limitation: <reason>": redoing agent004 cannot fix it.
        So does a reject to agent004 whose "unsupported" list (what the components cannot show) is
        not empty for the UNSUPPORTED_ROUNDS-th time in the run; every such list is appended to
        app/instance/missing_components.json (the components to build next).
        Command line (all optional; without them, every enabled channel and every agent run as before):
          --channel "breeze_(electronics)"   only this channel (run even if routes.json disables it)
          --skip-agents agent008,agent009    never call these agents; they are logged
                                             "<agent>: skipped (--skip-agents)" and get the status
                                             "skipped" in reports.json, breeze.db and breeze.json (not
                                             left out: a missing agent would look like a crash).
          --topic "Les saisons et l'inclinaison terrestre à 23,5°"   impose agent001's topic (needs
                                             --channel): set in LBREEZE_TOPIC for agent001's call only,
                                             then cleared. Without it, agent001's LLM chooses freely.
          --story                            story mode (the site's "Histoire" button): LBREEZE_STORY=1 for
                                             agent001's call only; the video tells the chronology up to the
                                             subject, then explains it (3 to 5 minutes).
HEALTH: a critical agent stops its channel; every later agent is recorded as "not_run".
        A critical agent009 does not stop anything (analytics are advisory).
"""

import argparse
import json
import os
import re
import sys
import time
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))  # `app/agent/run` support

import app.agent as helpers
from app import costs
from app import prepared, run_supervision
from app.pieces import choice, placed
from app.agent import skill_active
from app.pieces.show import drawn_channel
from app.render import look
from app.render.quality import render_problems
from app.agent import (INSTANCE_DIR, REPORTS_PATH, ROWS_PATH, SCHEMAS_DIR, db_connect,
                       load_json, log_status, save_json, utc_now)
from app.agent import agent001_conceptresearcher, agent002_curriculumsimplifier, agent003_scriptwriter
from app.agent import agent004_visualbriefgenerator, agent005_educationqa
from app.agent import agent007_metadatagenerator, agent008_platformpublisher, agent009_analyticsreader
from app.agent import agent010_html_renderer
from app import provenance
from app import run_progress
import signal

AGENTS = {                                   # in pipeline order: the renderer after the QA
    "agent001": agent001_conceptresearcher.run,
    "agent002": agent002_curriculumsimplifier.run,
    "agent003": agent003_scriptwriter.run,
    "agent004": agent004_visualbriefgenerator.run,
    "agent005": agent005_educationqa.run,
    "agent010": agent010_html_renderer.run,
    "agent007": agent007_metadatagenerator.run,
    "agent008": agent008_platformpublisher.run,
    "agent009": agent009_analyticsreader.run,
}
RENDERER = "agent010"
CONTENT_STEPS = ["agent001", "agent002", "agent003", "agent004"]
TOPIC_ENV = agent001_conceptresearcher.TOPIC_ENV   # "LBREEZE_TOPIC": --topic, for agent001 only
STORY_ENV = agent001_conceptresearcher.STORY_ENV   # "LBREEZE_STORY": --story, for agent001 only
QA_FEEDBACK_ENV = "LBREEZE_QA_FEEDBACK"      # the QA's feedback for the agents redone after a reject
FEEDBACK_TARGETS = ("agent003", "agent004")
# A QA reject agent004 cannot fix: what the QA blocks on is beyond the renderer's components (a closed
# orbit, the Earth and the Sun...). Matched in the rejection notes and the blocking issues, French or
# English. Not "unsupported" alone: the QA lists it even when it passes (the narration then carries it).
RENDERER_LIMIT = re.compile(
    r"(?:pas|non|not)\s+(?:directement\s+|directly\s+)?(?:représentables?|réalisables?|rendables?|dessinables?|representable)"
    r"|(?:non|pas)\s+disponibles?|not\s+available"
    r"|ne\s+peu(?:t|vent)\s+pas\s+(?:être\s+)?(?:dessin|montr|rend|représent|produi|trac)"
    r"|cannot\s+(?:be\s+)?(?:draw|render|represent|show)"
    r"|aucun\s+composant|pas\s+de\s+composant|missing\s+component|no\s+component"
    r"|limit(?:e|ation)\s+du\s+renderer|renderer\s+limitation", re.IGNORECASE)
def call_agent(name, channel_id, settings, routes, run_id, timings):
    """Run one agent, never letting its exception crash the cycle, and record its status."""
    start = time.perf_counter()
    costs.working_on(channel_id)
    try:
        result = AGENTS[name](channel_id, settings, routes)
    except Exception as exc:
        result = {"status": "critical", "output_path": None, "error": f"crashed: {exc!r}"}
    timings.append({"agent": name, "status": result["status"],
                    "duration_sec": round(time.perf_counter() - start, 3), "error": result.get("error")})
    log_status(run_id, name, result["status"], result.get("error"), channel=channel_id)
    return result


REVISION_COST = 0.3          # dollars, a revision's usual cost, before one was measured in this run


def renderer_limitation(qa):
    """Why a reject to agent004 cannot be fixed by redoing agent004 (see RENDERER_LIMIT), or None.
    Not a limitation (the chalk trial of 2026-12-07, stopped without a video): a text that names a component which
    exists as the fix (« il faudrait PRIME_GRID »: agent004 can draw it), and « les scènes ne dessinent pas ce que le
    plan annonce », which says what the storyboard misses, not what the renderer cannot do (that pattern is gone)."""
    if qa.get("reject_to") != "agent004":
        return None
    from app.models.visual_brief_schema import ComponentType
    known = re.compile(r"\b(?:" + "|".join(sorted((re.escape(t.value) for t in ComponentType), key=len, reverse=True)) + r")\b")
    texts = [i.get("text", "") for i in qa.get("issues", []) if isinstance(i, dict) and i.get("severity") == "blocking"]
    reason = next((str(t) for t in texts + [qa.get("rejection_notes") or ""]
                   if RENDERER_LIMIT.search(str(t)) and not known.search(str(t))), None)
    if reason is None:
        return None
    unsupported = [str(u) for u in qa.get("unsupported") or []]
    return reason.strip()[:300] + (f" (unsupported: {'; '.join(unsupported)[:300]})" if unsupported else "")


UNSUPPORTED_ROUNDS = 2      # a reject to agent004 listing what cannot be drawn this many times: no more redos


def remember_missing(run_id, channel_id, revision, items):
    """Append what the QA found the components cannot show to app/instance/missing_components.json: the
    list of components to build next (read by the user, and by agent011 once it exists)."""
    path = os.path.join(INSTANCE_DIR, "missing_components.json")
    log = load_json(path) or []
    topic = (load_json(os.path.join(INSTANCE_DIR, channel_id, "manifest.json")) or {}).get("topic")
    log.append({"run_id": run_id, "channel": channel_id, "topic": topic, "revision": revision, "at": utc_now(),
                "unsupported": [str(u)[:400] for u in items]})
    save_json(path, log)


def qa_feedback(qa, revision):
    """What agent004 (and agent003) get after a QA reject: the notes, and the issues still blocking
    (qa.json "severity", see agent005). Issues in the older plain-text form have no severity: none."""
    return {"rejection_notes": qa.get("rejection_notes", ""),
            "blocking_issues": [i for i in qa.get("issues", []) if isinstance(i, dict) and i.get("severity") == "blocking"],
            "revision": revision}


def overall_status(statuses):
    """Worst status among the channel's agents (001-005, the renderer agent010, 007, 008);
    agent009 is advisory and left out, and "skipped" (--skip-agents) counts as no problem."""
    values = [s for name, s in statuses.items() if name != "agent009"]
    if "critical" in values:
        return "critical"
    if "not_healthy" in values or "revision_needed" in values:
        return "not_healthy"
    return "healthy"


def channel_errors(timings, statuses, analytics_error=None):
    """{agent: its errors this channel run, "; "-joined, or None}. agent009 runs once for all channels, before them:
    its error is the global call's (the incidents of 2026-12-07 said "failed, no message" for a YouTube Analytics 403,
    looked for among the channel's own calls)."""
    errors = {name: "; ".join(t["error"] for t in timings if t["agent"] == name and t["error"]) or None
              for name in statuses}
    if "agent009" in errors and not errors["agent009"]:
        errors["agent009"] = analytics_error
    return errors


def run_channel(route, settings, routes, run_id, analytics_status, skip=frozenset(), topic=None, story=False,
                analytics_error=None, stage=None, remarks=None):
    """One channel's run, its progress written for the site (app/run_progress.py: the agent at work, the time
    left). Cancelled (SIGTERM from the site's Cancel, or Ctrl-C): its progress and its row in `runs` say
    'cancelled' (no per-agent report: a cut run would skew the usual times the site estimates from), then the
    cancellation goes on up to main."""
    progress = run_progress.Progress(INSTANCE_DIR, route["channel_id"], run_id, frozenset(skip) | {"approved": {*CONTENT_STEPS, "agent005"}, "remarks": {"agent001", "agent002", RENDERER, "agent007", "agent008"},
                                                                                              "prepare": {RENDERER, "agent007", "agent008"}}.get(stage, set()))
    progress.data["stage"] = stage                # a run ended by force is closed by the site (run_progress.close_ended)
    progress.save()
    started_at, start = utc_now(), time.perf_counter()
    try:
        result = _run_channel(route, settings, routes, run_id, analytics_status, skip, topic, story, analytics_error,
                              progress, stage, remarks)
    except (run_progress.RunCancelled, KeyboardInterrupt):
        progress.finish("cancelled")
        try:
            with db_connect() as conn:
                conn.execute("INSERT OR REPLACE INTO runs VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                             (run_id, route["channel_id"], started_at, utc_now(), round(time.perf_counter() - start, 3),
                              "cancelled", None, progress.data.get("revision", 0)))
            log_status(run_id, progress.data.get("current") or "agent000", "cancelled", "cancelled by the user",
                       channel=route["channel_id"])
        except Exception as exc:      # noqa: BLE001 (stopping matters more than the record)
            print(f"WARNING cancelled run not recorded: {exc}", file=sys.stderr)
        raise
    finally:                                      # whatever stopped it, what the user had been shown is not lost
        if stage in ("remarks", "prepare") and not prepared.read(route["channel_id"], folder=os.path.join(INSTANCE_DIR, route["channel_id"])):
            prepared.restore(route["channel_id"], "the run stopped before its end" if progress.data.get("state") == "cancelled" else _last_error(run_id, route["channel_id"]), costs.models_spent(), folder=os.path.join(INSTANCE_DIR, route["channel_id"]))
        elif stage == "approved" and not prepared.read(route["channel_id"], folder=os.path.join(INSTANCE_DIR, route["channel_id"])):
            prepared.stopped(route["channel_id"], "the run stopped before its end", folder=os.path.join(INSTANCE_DIR, route["channel_id"]))
    progress.finish("finished")
    return result


def _last_error(run_id, channel_id):
    try:
        with db_connect() as conn:
            row = conn.execute("SELECT agent, error FROM reports WHERE run_id = ? AND channel = ? AND error IS NOT NULL ORDER BY (status = 'critical') DESC, id DESC LIMIT 1", (run_id, channel_id)).fetchone()
        return f"{row[0]}: {row[1]}" if row else "the run stopped before its end"
    except Exception:      # noqa: BLE001 (the reason only)
        return "the run stopped before its end"


def _run_channel(route, settings, routes, run_id, analytics_status, skip, topic, story, analytics_error, progress, stage=None, remarks=None):
    channel_id = route["channel_id"]
    started_at, start = utc_now(), time.perf_counter()
    timings = []
    # Provenance: this channel's run id, for every agent below (they read LBREEZE_RUN_ID).
    provenance_run_id = provenance.generate_run_id(channel_id)
    provenance.new_manifest(provenance_run_id, channel_id, topic=None, orchestrator_run_id=run_id)
    os.environ[provenance.RUN_ID_ENV] = provenance_run_id
    delivery_steps = [RENDERER, "agent007", "agent008"]
    before_voice = stage in ("prepare", "remarks")            # app/prepared.py: this run shows what it made, then stops
    done_before = {"approved": {*CONTENT_STEPS, "agent005"}, "remarks": {"agent001", "agent002"}}.get(stage, set())
    skip = frozenset(skip) | done_before
    if stage == "prepare" and prepared.read(channel_id, folder=os.path.join(INSTANCE_DIR, channel_id)):
        prepared.again(channel_id, folder=os.path.join(INSTANCE_DIR, channel_id))                              # kept aside: a new try that failed erased a video ready to be approved (Maxwell 2/4, 2026-12-28)
    if stage != "approved" and stage != "remarks":
        prepared.clear(channel_id, folder=os.path.join(INSTANCE_DIR, channel_id))                              # what waited is about to be written over
    if stage == "remarks":                                       # the user looks at it right after: one correction by itself, not three (1.66 $ on Maxwell, 2026-12-28)
        settings = {**settings, "max_revisions": min(1, settings.get("max_revisions", 3))}
    statuses = {name: "not_run" for name in AGENTS}          # nine agents per channel, in pipeline order
    statuses.update({name: "skipped" for name in skip if name in statuses})   # skipped even if never reached
    statuses["agent009"] = analytics_status
    for name, status in statuses.items():  # every agent has a status, even if never reached
        log_status(run_id, name, status, channel=channel_id)

    def step(name):
        if name in skip:                           # --skip-agents: not called, recorded as skipped
            statuses[name] = "skipped"
            print(f"  {name}: skipped (--skip-agents)")
            log_status(run_id, name, "skipped", channel=channel_id)
            return True
        if name == "agent001" and topic:           # --topic: in LBREEZE_TOPIC for this call only
            os.environ[TOPIC_ENV] = topic
            print(f"  agent001: imposed topic {topic!r} (--topic)")
        if name == "agent001" and story:           # --story: the chronology up to the subject, then the explanation
            os.environ[STORY_ENV] = "1"
            print("  agent001: story mode (--story)")
        progress.start(name, revisions)
        try:
            statuses[name] = call_agent(name, channel_id, settings, routes, run_id, timings)["status"]
        finally:
            progress.end(name)
            if name == "agent001" and topic:
                os.environ.pop(TOPIC_ENV, None)
            if name == "agent001":
                os.environ.pop(STORY_ENV, None)
        if name == "agent001" and statuses[name] != "critical":     # the topic is known now
            provenance.set_topic(channel_id, load_json(os.path.join(INSTANCE_DIR, channel_id, "research.json")).get("concept"))
        return statuses[name] != "critical"

    refused, paid = {}, []                             # {scene: times sent back}; what was paid when each revision began

    def sent_back(issues):
        """How often the most refused of these scenes was sent back, this time included: the dearest model is for a scene refused twice
        (app/agent chosen_model), not for the video's second revision (1.45 $ of drawings on 2026-12-23)."""
        for scene_id in {str(i.get("scene_id")) for i in issues}:
            refused[scene_id] = refused.get(scene_id, 0) + 1
        return max((refused[str(i.get("scene_id"))] for i in issues), default=1)

    def too_dear(agent):
        """Whether one more revision would go over "neon_ceiling_per_video" (every model counted, not the voice): the run then stops there, said,
        with no voice paid. A revision is taken to cost what the dearest one so far did."""
        ceiling, spent = settings.get("neon_ceiling_per_video", 2), costs.models_spent()
        rounds = [b - a for a, b in zip(paid, paid[1:] + [spent])]
        if spent + max(rounds + [REVISION_COST]) <= ceiling:
            paid.append(spent)
            return False
        if before_voice:                               # nothing is thrown away: the user sees it as it is (1.54 $ lost, and « failed » on the page, 2026-12-30)
            return True
        error = f"spending ceiling: {spent:.2f} $ paid to the models, one more revision could go over {ceiling} $: stopped, no voice paid"
        statuses[agent] = "critical"
        timings.append({"agent": agent, "status": "critical", "duration_sec": 0, "error": error})
        log_status(run_id, agent, "critical", error, channel_id)
        print(f"  {channel_id}: not delivered, {error}")
        return True

    def looked():
        """What a model that sees finds wrong on the pictures, before the voice is paid (app/render/look.py); None when it could not look: the run stops there (2026-12-23, Neon's daily limit reached: a film with a fan over the processor went on to its voice)."""
        if RENDERER in skip or not settings.get("look_gate", True) or not skill_active("visual_gate"):
            if RENDERER not in skip:                  # never in silence: a trial went on to its render without it (2026-12-23)
                why = "the pictures were not looked at: switched off (settings.json look_gate, or the skill visual_gate is not active)"
                log_status(run_id, "agent005", statuses["agent005"], why, channel_id)
                print(f"  {channel_id}: {why}")
            return []
        folder = os.path.join(INSTANCE_DIR, channel_id, "look")
        progress.start("agent005", revisions)
        try:
            report = look.check(channel_id, folder)
            found = report["problems"]
            if report.get("model") and report["model"] != look.MODEL:      # said: another model than the usual one let these pictures through
                log_status(run_id, "agent005", statuses["agent005"], f"the pictures were looked at by the backup {report['model']} ({report.get('not_by')})", channel_id)
                print(f"  {channel_id}: the pictures were looked at by the backup {report['model']} ({report.get('not_by')})")
        except Exception as exc:                      # noqa: BLE001 - said in the report, never taken for « all right »
            why = f"the pictures were NOT looked at, stopped, no voice paid: {type(exc).__name__}: {str(exc)[:300]}"
            if stage == "prepare":                    # the text and the drawings are paid for: shown, and said not looked at
                prepared.old_pictures(folder)
                return [{"scene_id": "?", "text": f"les images n'ont pas pu être contrôlées : regarde-les bien ({type(exc).__name__})", "kind": "unlooked", "to": "agent004"}]
            timings.append({"agent": "agent005", "status": "critical", "duration_sec": 0, "error": why})
            log_status(run_id, "agent005", "critical", why, channel_id)
            statuses["agent005"] = "critical"
            print(f"  {channel_id}: not delivered, {why}")
            return None
        finally:
            costs.settle(channel_id, "agent005")
            progress.end("agent005")
        if not drawn_channel(channel_id):              # a story tells more than it draws: only what is false sends it back
            found = [f for f in found if f["kind"] in look.ALWAYS]
        for f in found:                               # drawn again and still wrong: the drawing cannot do it, the words or the piece change
            if f["scene_id"] in redrawn:
                f["to"] = "agent003"
        redrawn.update(f["scene_id"] for f in found)
        return found

    def show_it(problems=()):
        """Stops here, nothing paid for the voice: what was made waits for the user on the channel's page."""
        kept = prepared.mark(channel_id, run_id, costs.models_spent(), problems, folder=os.path.join(INSTANCE_DIR, channel_id))
        statuses.update({name: "skipped" for name in delivery_steps})
        if problems:
            statuses["agent005"] = "not_healthy"
        log_status(run_id, "agent005", statuses["agent005"], "prepared: waits for the user, no voice paid" + (f"; still said wrong: {'; '.join(problems)[:500]}" if problems else ""), channel_id)
        print(f"  {channel_id}: prepared, waits for your yes on the channel's page ({kept['spent']:.2f} $ of models so far, no voice paid)")

    def seen_problems(found):
        return [str(f["text"]) if f.get("kind") == "unlooked" else f"scene {f['scene_id']}: {f['text']}" for f in found or []]

    def show_rejected(why=()):
        """The review still refuses it and no other correction comes: the user judges, with what is still said wrong."""
        seen = looked()
        if seen is not None:
            qa = load_json(os.path.join(INSTANCE_DIR, channel_id, "qa.json")) or {}
            show_it([*why, *[str(i.get("text") if isinstance(i, dict) else i) for i in qa.get("issues") or []][:6], *seen_problems(seen)])

    def spent_it():
        return f"corrections arrêtées à {costs.models_spent():.2f} $ d'IA (limite {settings.get('neon_ceiling_per_video', 2)} $) : voici la vidéo telle qu'elle est"

    redrawn = set()                                   # the scenes already sent back for their picture
    revisions, redraws, missing_rounds = 0, 0, 0      # redraws: the revisions asked for by the pictures
    if stage == "remarks":
        scenes = [str(s.get("scene_id")) for s in (load_json(os.path.join(INSTANCE_DIR, channel_id, "script.json")) or {}).get("scenes") or []]
        asked = prepared.feedback(remarks, scenes)
        prepared.free_scenes(channel_id, {i["scene_id"] for i in asked["blocking_issues"]}, folder=os.path.join(INSTANCE_DIR, channel_id))
        prepared.again(channel_id, folder=os.path.join(INSTANCE_DIR, channel_id))
        os.environ[QA_FEEDBACK_ENV] = json.dumps(asked, ensure_ascii=False)
    if stage == "approved":
        prepared.accept(channel_id, folder=os.path.join(INSTANCE_DIR, channel_id))
    try:
        written = all(step(name) for name in CONTENT_STEPS)      # all() stops at the first critical
    finally:
        if stage == "remarks":
            os.environ.pop(QA_FEEDBACK_ENV, None)
    if stage in ("approved", "remarks"):
        provenance.set_topic(channel_id, (load_json(os.path.join(INSTANCE_DIR, channel_id, "research.json")) or {}).get("concept"))
    if written:
        wished = choice.wanted((load_json(os.path.join(INSTANCE_DIR, channel_id, "script.json")) or {}).get("scenes"))
        if wished:                                 # the pictures the writer did not find in the list: the next ones to build
            remember_missing(run_id, channel_id, 0, wished)
        approved = stage == "approved"               # the user's yes holds to the end: its text is never judged nor written again, only a layout defect of the page is
        while True:                                  # the render gate's loop: QA, render, check what the page shows
            qa_passed = False
            while True:
                if step("agent005"):
                    skip = skip - ({"agent004"} if approved else done_before)        # from here on, what the page's check sends back is done again
                    if statuses["agent005"] != "revision_needed":
                        qa_passed = True
                        break
                else:
                    break
                if before_voice and revisions - redraws >= settings.get("max_revisions", 3):      # the user judges, with what is still said wrong
                    show_rejected()
                    break
                if revisions - redraws >= settings.get("max_revisions", 3):
                    error = f"still rejected after {revisions} revisions"
                    statuses["agent005"] = "critical"
                    timings.append({"agent": "agent005", "status": "critical", "duration_sec": 0, "error": error})
                    log_status(run_id, "agent005", "critical", error, channel_id)
                    break
                qa = load_json(os.path.join(INSTANCE_DIR, channel_id, "qa.json"))
                limit = renderer_limitation(qa)
                if qa.get("unsupported"):       # what the components cannot show: kept to enrich them (missing_components)
                    missing_rounds += 1
                    remember_missing(run_id, channel_id, revisions, qa["unsupported"])
                    if not limit and missing_rounds >= UNSUPPORTED_ROUNDS and qa.get("reject_to") == "agent004":
                        limit = f"the QA lists what cannot be drawn {missing_rounds} times: {'; '.join(map(str, qa['unsupported']))[:300]}"
                if limit and before_voice:
                    show_rejected([f"ce que le dessin ne peut pas montrer : {limit}"[:400]])
                    break
                if limit:      # agent004 cannot draw it: redoing it would only be rejected again
                    error = f"Renderer limitation: {limit}"
                    statuses["agent005"] = "critical"
                    timings.append({"agent": "agent005", "status": "critical", "duration_sec": 0, "error": error})
                    log_status(run_id, "agent005", "critical", error, channel_id)
                    print(f"  {channel_id}: stopped, agent004 not redone: {error}")
                    break
                if too_dear("agent005"):
                    if before_voice:
                        show_rejected([spent_it()])
                    break
                revisions += 1
                reject_to = qa.get("reject_to") or "agent003"
                # A new script needs a new storyboard too; a visual fix only needs agent004.
                redo = ["agent003", "agent004"] if reject_to == "agent003" else ["agent004"]
                # The QA's feedback goes to the agents redone, in LBREEZE_QA_FEEDBACK, for this redo only
                # (agent004 never reads qa.json). Only for a reject_to qa.json names explicitly.
                feedback = qa_feedback(qa, revisions) if qa.get("reject_to") in FEEDBACK_TARGETS else None
                if feedback:
                    feedback["tries"] = sent_back(feedback["blocking_issues"])
                sent = (f"feedback transmis ({len(feedback['blocking_issues'])} blocking issues)" if feedback
                        else "no feedback (no explicit reject_to)")
                asked = "; ".join(f"scene {i.get('scene_id')}: {i.get('text')}" for i in (feedback or {}).get("blocking_issues") or [])[:900]
                print(f"  {channel_id}: revision {revisions} -> {' + '.join(redo)}: {sent}" + (f": {asked}" if asked else ""), flush=True)      # why, kept: qa.json is written over by the next round
                log_status(run_id, "agent005", "revision_needed",
                           f"revision {revisions} -> {reject_to}: {sent}: {asked or qa.get('rejection_notes', '')}", channel_id)
                if feedback:
                    os.environ[QA_FEEDBACK_ENV] = json.dumps(feedback, ensure_ascii=False)
                try:
                    redone = all(step(name) for name in redo)
                finally:
                    os.environ.pop(QA_FEEDBACK_ENV, None)
                if not redone:
                    break
            if not qa_passed:
                break
            seen = [] if approved else looked()
            if seen is None:
                break
            if before_voice and (not seen or any(f.get("kind") == "unlooked" for f in seen) or redraws >= settings.get("max_revisions", 3)):
                show_it(seen_problems(seen))
                break
            if seen:
                told = "; ".join(f"scene {f['scene_id']}: {f['text']}" for f in seen)[:600]
                if redraws >= settings.get("max_revisions", 3):      # their own count: the words had used the only one (2026-12-23)
                    error = f"the pictures are still wrong after {redraws} revisions, no voice paid: {told}"
                    statuses["agent005"] = "critical"
                    timings.append({"agent": "agent005", "status": "critical", "duration_sec": 0, "error": error})
                    log_status(run_id, "agent005", "critical", error, channel_id)
                    print(f"  {channel_id}: not delivered, {error}")
                    break
                if too_dear("agent005"):
                    if before_voice:
                        show_it([spent_it(), *seen_problems(seen)])
                    break
                revisions, redraws = revisions + 1, redraws + 1
                # a piece whose steps follow the words: agent004 alone would draw the same again (three revisions paid for nothing, 2026-12-24)
                writer = any(f["to"] == "agent003" for f in seen) or placed.of_the_script(
                    (load_json(os.path.join(INSTANCE_DIR, channel_id, "script.json")) or {}).get("scenes") or [], {str(f["scene_id"]) for f in seen})
                feedback = {"rejection_notes": "Each scene was drawn and looked at with the words said over it: this is what the viewer sees wrong. Change only these scenes.",
                            "blocking_issues": [{"scene_id": f["scene_id"], "text": f"vu à l'image : {f['text']}", "kind": "factual", "severity": "blocking"} for f in seen],
                            "revision": revisions, "tries": sent_back(seen)}
                redo = ["agent003", "agent004"] if writer else ["agent004"]
                print(f"  {channel_id}: revision {revisions} -> {' + '.join(redo)} (pictures looked at): {told}")
                log_status(run_id, "agent005", "revision_needed", f"pictures looked at, revision {revisions}: {told}", channel_id)
                os.environ[QA_FEEDBACK_ENV] = json.dumps(feedback, ensure_ascii=False)
                try:
                    redone = all(step(name) for name in redo)
                finally:
                    os.environ.pop(QA_FEEDBACK_ENV, None)
                if not redone:
                    break
                continue
            if not step(RENDERER):
                break
            problems = render_problems(load_json(os.path.join(INSTANCE_DIR, channel_id, "render_manifest.json")))
            if not problems or not settings.get("visual_gate", True) or not skill_active("visual_gate"):
                all(step(name) for name in delivery_steps[1:])
                break
            drawn_here = [p for p in problems if p.startswith("scene plan:")]
            if drawn_here:              # the plan page is drawn by agent010 alone: agent004 cannot fix it, no revision
                error = f"visual gate: the plan page does not fit (an agent010 defect): {'; '.join(drawn_here)[:400]}"
                statuses[RENDERER] = "critical"
                timings.append({"agent": RENDERER, "status": "critical", "duration_sec": 0, "error": error})
                log_status(run_id, RENDERER, "critical", error, channel_id)
                print(f"  {channel_id}: not delivered, {error}")
                break
            if revisions >= settings.get("max_revisions", 3):
                error = f"visual gate: still {len(problems)} problems after {revisions} revisions: {'; '.join(problems)[:400]}"
                statuses[RENDERER] = "critical"
                timings.append({"agent": RENDERER, "status": "critical", "duration_sec": 0, "error": error})
                log_status(run_id, RENDERER, "critical", error, channel_id)
                print(f"  {channel_id}: not delivered, {error}")
                break
            if too_dear(RENDERER):
                break
            revisions += 1
            feedback = {"rejection_notes": "The rendered video still shows these problems: fix the layout of these scenes.",
                        "blocking_issues": [{"scene_id": (re.match(r"scene (\S+):", p) or [None, None])[1], "text": f"layout: {p}",
                                             "kind": "layout", "severity": "blocking"} for p in problems],
                        "revision": revisions}
            print(f"  {channel_id}: revision {revisions} -> agent004 (render gate): {len(problems)} problems on the rendered page")
            log_status(run_id, RENDERER, "revision_needed", f"render gate, revision {revisions}: {'; '.join(problems)[:400]}",
                       channel_id)
            os.environ[QA_FEEDBACK_ENV] = json.dumps(feedback, ensure_ascii=False)
            try:
                redone = step("agent004")
            finally:
                os.environ.pop(QA_FEEDBACK_ENV, None)
            if not redone:
                break

    duration = round(time.perf_counter() - start, 3)
    finished_at = utc_now()
    overall = overall_status(statuses)
    if before_voice and prepared.read(channel_id, folder=os.path.join(INSTANCE_DIR, channel_id)):
        overall = "prepared"                                    # not a video: « healthy » counted its subject as made, and the series went on to the next part (2026-12-28)

    reports = load_json(REPORTS_PATH) or []
    for entry in reports:
        if entry["run_id"] == run_id and entry["channel"] == channel_id:
            entry["duration_sec"] = duration
    save_json(REPORTS_PATH, reports)

    # Topic and video link of this run, for the dashboard.
    research = load_json(os.path.join(INSTANCE_DIR, channel_id, "research.json"))
    topic = research.get("concept") if statuses["agent001"] in ("healthy", "not_healthy") or stage in ("approved", "remarks") else None
    if stage == "approved" and statuses["agent008"] in ("healthy", "not_healthy", "skipped") and statuses[RENDERER] in ("healthy", "not_healthy"):
        prepared.clear(channel_id, folder=os.path.join(INSTANCE_DIR, channel_id))                              # delivered: nothing waits any more
    elif stage == "approved":
        why = next((f"{t['agent']}: {t['error']}" for t in reversed(timings) if t.get("status") == "critical" and t.get("error")), "")
        prepared.stopped(channel_id, why or f"{', '.join(n for n, s in statuses.items() if s == 'critical') or 'the run'} stopped", folder=os.path.join(INSTANCE_DIR, channel_id))
        print(f"  {channel_id}: approved, not finished: {why}", flush=True)
    run_rows = [r for r in load_json(ROWS_PATH) or [] if r["run_id"] == run_id and r["channel"] == channel_id]
    video_url = next((r["data"]["url"] for r in run_rows if r["stage"] == "publish" and r["data"].get("url")), None)

    with db_connect() as conn:
        conn.execute("INSERT INTO runs VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                     (run_id, channel_id, started_at, finished_at, duration, overall, topic, revisions))
        for name, status in statuses.items():  # one row per agent: final status, total time, all errors
            calls = [t for t in timings if t["agent"] == name]
            errors = "; ".join(t["error"] for t in calls if t["error"]) or None
            conn.execute("INSERT INTO reports (run_id, channel, agent, status, duration_sec, error, timestamp) "
                         "VALUES (?, ?, ?, ?, ?, ?, ?)",
                         (run_id, channel_id, name, status, round(sum(t["duration_sec"] for t in calls), 3),
                          errors, finished_at))
        save_rows_to_db(conn, run_rows)
        conn.execute("INSERT OR REPLACE INTO channels VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                     (channel_id, route["name"], route["domain"], route["schedule_cron"], 1,
                      run_id, finished_at, overall, topic, video_url))

    # Supervision (app/run_supervision.py, the studio kit's socle): incidents for the failures that are defects,
    # errors in events, each agent's health over time. Never stops the run: a failure here is only said.
    try:
        errors = channel_errors(timings, statuses, analytics_error)
        opened = run_supervision.supervise(run_supervision.store(supervision_db()), run_id, channel_id, statuses, errors,
                                           run_rows, revisions)
        if opened:
            print(f"  {channel_id}: {len(opened)} incident(s) opened (see /standup)")
    except Exception as exc:          # noqa: BLE001 (the video is made: supervision only reports)
        print(f"WARNING supervision not recorded for {channel_id}: {type(exc).__name__}: {exc}", file=sys.stderr)

    # What this run cost (app/costs.py): one line here, one row in app/instance/costs_history.json.
    ledger = costs.run_summary(channel_id)
    cost = None
    if ledger:
        total, currency = ledger["total"], ledger.get("currency", "USD")
        rendered = load_json(os.path.join(INSTANCE_DIR, channel_id, "render_manifest.json")) or {}
        cost = {"run_id": ledger["run_id"], "orchestrator_run_id": run_id, "channel": channel_id, "finished_at": finished_at,
                "topic": topic, "overall": overall, "video_sec": rendered.get("duration"), "currency": currency,
                "total": total, "by_agent": ledger["by_agent"], "unpriced": ledger.get("unpriced", [])}
        costs.remember(cost)
        print(f"  {channel_id}: cost {costs.money(total['cost'], currency)} (LLM {costs.money(total['llm_cost'], currency)}, "
              f"{total['llm_calls']} calls, {total['input_tokens'] + total['output_tokens']:,} tokens; voice "
              f"{costs.money(total['tts_cost'], currency)}, {total['tts_chars']:,} characters"
              + (f"; generated film {costs.money(total['media_cost'], currency)}, {total['media_credits']:g} credits"
                 if total.get("media_credits") else "") + ")"
              + (f"; not priced: {', '.join(ledger['unpriced'])}" if ledger.get("unpriced") else ""))

    state = load_json(os.path.join(INSTANCE_DIR, "breeze.json"))
    os.environ.pop(provenance.RUN_ID_ENV, None)    # the next channel gets its own run id
    state[channel_id] = {"last_run_id": run_id, "finished_at": finished_at, "overall": overall,
                         "agents": statuses, "revisions": revisions, "topic": topic, "video_url": video_url,
                         "cost": cost and {"currency": cost["currency"], **{k: cost["total"][k] for k in ("cost", "llm_cost", "tts_cost")}}}
    save_json(os.path.join(INSTANCE_DIR, "breeze.json"), state)
    return statuses, overall


def save_rows_to_db(conn, rows):
    for r in rows:
        conn.execute("INSERT INTO rows (run_id, channel, agent, stage, data, timestamp, status) "
                     "VALUES (?, ?, ?, ?, ?, ?, ?)",
                     (r["run_id"], r["channel"], r["agent"], r["stage"],
                      json.dumps(r["data"], ensure_ascii=False), r["timestamp"], r["status"]))


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description="breeze orchestrator: agent009, then agents 001-008 per channel "
                                                 "(the render step by agent010, the HTML renderer)")
    parser.add_argument("--channel", help='run only this channel, e.g. "breeze_(electronics)" (quote it)')
    parser.add_argument("--skip-agents", default="", metavar="AGENTS",
                        help="comma-separated agents not to call, e.g. agent008,agent009")
    parser.add_argument("--topic", help="impose agent001's topic (needs --channel); sets LBREEZE_TOPIC for agent001")
    parser.add_argument("--story", action="store_true",
                        help="story mode: the history leading to the subject, then its explanation (a longer video)")
    stage = parser.add_mutually_exclusive_group()
    stage.add_argument("--prepare", dest="stage", action="store_const", const="prepare", help="stop before the voice: the plan, the script and the pictures, to look at (app/prepared.py)")
    stage.add_argument("--approved", dest="stage", action="store_const", const="approved", help="the voice and the film of what was prepared, nothing written again")
    stage.add_argument("--remarks", type=prepared.remarks_of, help='what to change in what was prepared, {"scene": "text", "all": "text"}; stops before the voice again')
    args = parser.parse_args(argv)
    args.stage = "remarks" if args.remarks else args.stage
    if args.stage and not args.channel:
        parser.error("--prepare, --approved and --remarks need --channel")
    args.topic = (args.topic or "").strip() or None
    if args.topic and not args.channel:
        parser.error("--topic needs --channel: one topic suits one channel")
    args.skip = frozenset(name.strip() for name in args.skip_agents.split(",") if name.strip())
    args.skip |= {"prepare": {"agent009"}, "remarks": {"agent009"}}.get(args.stage, set())      # nothing is published: the figures are read when it is approved
    unknown = sorted(args.skip - set(AGENTS))
    if unknown:
        parser.error(f"--skip-agents: unknown agent(s) {unknown} (known: {', '.join(AGENTS)})")
    return args


MODULES = (agent001_conceptresearcher, agent002_curriculumsimplifier, agent003_scriptwriter, agent004_visualbriefgenerator,
           agent005_educationqa, agent010_html_renderer, agent007_metadatagenerator, agent008_platformpublisher,
           agent009_analyticsreader)


def supervision_db():
    """The supervision's base: breeze.db in THIS module's instance folder (which the orchestrator's tests point at a
    temporary folder; app.agent.DB_PATH is only swapped inside their db_connect, so following it let the tests of
    2026-11-21 write their fake runs and a 'critical' startup check into the real breeze.db)."""
    return os.path.join(INSTANCE_DIR, "breeze.db")


def own_instance():
    """OWN_FOLDER_ONLY (the harness lesson of 2026-11-26): the checks that reach outside (Google) or read the
    account files run for the real instance only, never for a test that points INSTANCE_DIR at a temporary folder."""
    real = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "instance")
    return os.path.realpath(INSTANCE_DIR) == os.path.realpath(real)


def access_watch(supervision, settings):
    """COOKIE_WATCH (TikTok) and TOKEN_WATCH (YouTube): an account to renew opens an incident."""
    from app import tiktok, youtube_auth
    for row in tiktok.check_accounts(supervision, settings):
        if row["state"] in tiktok.NEEDS_ACTION:
            print(f"  TikTok {row['label']}: {row['text']}")
    routes = load_json(os.path.join(SCHEMAS_DIR, "routes.json")) or []
    for channel, row in youtube_auth.check_tokens(supervision, settings, routes).items():
        if row["state"] in ("refused", "missing"):
            print(f"  YouTube {channel}: {row['detail']}")


def start_supervision(settings, run_id, args):
    """At the start of a run (the studio kit's socle, app/run_supervision.py): runs left 'running' by a dead process
    closed 'failed'; the startup checks (keys, tools: the only place that sets an agent 'critical'); the day's backup
    of breeze.db in ~/breeze_backups; the agents' skills and breeze's named checks registered; this run marked
    'running' (the test launcher refuses to start while it is). The TikTok accounts' cookies checked (app/tiktok.py). Returns (store, its run id), or (None, None): the
    supervision never stops a run."""
    try:
        supervision = run_supervision.store(supervision_db())
        interrupted = supervision.mark_interrupted_runs()
        states = run_supervision.startup_checks(supervision, settings)
        critical = [agent for agent, state in states.items() if state == "critical"]
        if own_instance():               # the real instance only: a test's copy never calls Google (OWN_FOLDER_ONLY)
            access_watch(supervision, settings)
        if critical or interrupted:
            print(f"  supervision: {len(interrupted)} interrupted run(s) closed; critical at start: {', '.join(critical) or 'none'}")
        backup = run_supervision.daily_backup(supervision)
        if backup.get("created"):
            print(f"  supervision: breeze.db backed up to {backup['path']}")
        run_supervision.register_skills_and_checks(supervision, MODULES)
        return supervision, supervision.new_run(f"breeze run {run_id}", {"breeze_run": run_id, "channel": args.channel,
                                                                         "skip": sorted(args.skip)})
    except Exception as exc:          # noqa: BLE001 (the videos are made: supervision only reports)
        print(f"WARNING supervision not started: {type(exc).__name__}: {exc}", file=sys.stderr)
        return None, None


def main(argv=None):
    args = parse_args(argv)
    settings = load_json(os.path.join(SCHEMAS_DIR, "settings.json"))
    routes = load_json(os.path.join(SCHEMAS_DIR, "routes.json")) or []
    words = load_json(os.path.join(SCHEMAS_DIR, "words.json"))
    load_json(REPORTS_PATH)  # fails loudly here if reports.json is corrupted, before any work
    if not settings or not routes or not words:
        sys.exit("settings.json, routes.json and words.json must exist in app/schemas/")
    if args.stage in ("approved", "remarks") and not prepared.read(args.channel, folder=os.path.join(INSTANCE_DIR, args.channel)):
        sys.exit(f"{args.channel}: nothing prepared is waiting (or its files changed since): prepare the video again")
    if args.channel and not any(route["channel_id"] == args.channel for route in routes):
        sys.exit(f"--channel: {args.channel!r} is not in routes.json (known: {', '.join(r['channel_id'] for r in routes)})")

    run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    helpers.RUN_ID = run_id
    # Cancel (the site): SIGTERM to this process' group stops the run cleanly (app/run_progress.py). Leading its own
    # group, it takes what it starts (Chromium, ffmpeg) with it; not from a terminal, where Ctrl-C does the same.
    if not sys.stdin.isatty():
        run_progress.lead_group()
    signal.signal(signal.SIGTERM, run_progress.on_sigterm)
    print(f"breeze run {run_id}  dry_run={settings.get('dry_run')}  provider={settings.get('llm_provider')}"
          + (f"  channel={args.channel}" if args.channel else "") + (f"  skip={','.join(sorted(args.skip))}" if args.skip else "") + (f"  topic={args.topic!r}" if args.topic else "") + ("  story" if args.story else ""))

    supervision, sup_run = start_supervision(settings, run_id, args)

    # 1. Analytics first, once, for every channel. Advisory: a critical result stops nothing.
    timings = []
    if "agent009" in args.skip:
        analytics = {"status": "skipped", "output_path": None, "error": None}
        timings.append({"agent": "agent009", "status": "skipped", "duration_sec": 0, "error": None})
        print("  agent009: skipped (--skip-agents)")
        log_status(run_id, "agent009", "skipped", channel="global")
    else:
        analytics = call_agent("agent009", "global", settings, routes, run_id, timings)
    with db_connect() as conn:
        conn.execute("INSERT INTO reports (run_id, channel, agent, status, duration_sec, error, timestamp) "
                     "VALUES (?, 'global', 'agent009', ?, ?, ?, ?)",
                     (run_id, analytics["status"], timings[0]["duration_sec"], analytics.get("error"), utc_now()))
        save_rows_to_db(conn, [r for r in load_json(ROWS_PATH) or []
                               if r["run_id"] == run_id and r["channel"] == "global"])
    print(f"  agent009 (global): {analytics['status']}")

    # 2. Each enabled channel, one after the other (or only the --channel one, enabled or not).
    overalls = []
    try:
        for route in routes:
            if args.channel and route["channel_id"] != args.channel:
                continue
            if not route.get("enabled") and not args.channel:
                continue
            statuses, overall = run_channel(route, settings, routes, run_id, analytics["status"], args.skip, args.topic,
                                           args.story, analytics.get("error"), args.stage, args.remarks)
            overalls.append(overall)
            line = " ".join(f"{name[-3:]}:{status}" for name, status in statuses.items())
            print(f"  {route['channel_id']:<22} {overall:<12} {line}")
    except (run_progress.RunCancelled, KeyboardInterrupt):
        signal.signal(signal.SIGTERM, signal.SIG_IGN)     # stopping: a second signal must not cut the record short
        print(f"breeze run {run_id}: cancelled by the user", flush=True)
        if supervision and sup_run:
            try:
                supervision.finish_run(sup_run, "cancelled", {"breeze_run": run_id, "channels": len(overalls)})
            except Exception as exc:  # noqa: BLE001
                print(f"WARNING supervision: run not closed: {exc}", file=sys.stderr)
        sys.exit(130)
    if supervision and sup_run:
        try:
            supervision.finish_run(sup_run, "failed" if "critical" in overalls else ("partial" if "not_healthy" in overalls else "succeeded"),
                                   {"breeze_run": run_id, "channels": len(overalls)})
        except Exception as exc:      # noqa: BLE001
            print(f"WARNING supervision: run not closed: {exc}", file=sys.stderr)
    if args.stage and "critical" in overalls:
        sys.exit(1)                                             # the site's list said « succeeded » for an approved video that had stopped


if __name__ == "__main__":
    main()
